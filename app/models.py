from __future__ import annotations

import re
from typing import List, Optional
from pydantic import BaseModel, Field


class QuotationItem(BaseModel):
    product: str
    description: str = ""
    quantity: int = Field(default=1, ge=1)
    unit_price: float = Field(default=0.0, ge=0)
    optional: bool = False
    included: bool = True
    free_of_cost: bool = False
    item_type: str = "product"
    image: Optional[str] = None


class RenewalItem(BaseModel):
    product: str
    label: str
    amount: float
    optional: bool = False


class RenewalAmbiguity(BaseModel):
    raw_entry: str
    amount: float
    optional: bool = False
    candidate_products: List[str] = Field(default_factory=list)
    candidate_labels: List[str] = Field(default_factory=list)


class RenewalInfo(BaseModel):
    amount: Optional[float] = None
    optional: bool = False
    items: List[RenewalItem] = Field(default_factory=list)
    ambiguities: List[RenewalAmbiguity] = Field(default_factory=list)

    @property
    def has_multiple(self) -> bool:
        return len(self.items) > 1

    @property
    def is_ambiguous(self) -> bool:
        return len(self.ambiguities) > 0

    @property
    def total_amount(self) -> float:
        if self.items:
            return sum(item.amount for item in self.items if not item.optional)
        return self.amount or 0.0

    def __eq__(self, other: object) -> bool:
        if isinstance(other, (int, float)):
            return self.amount == float(other)
        if isinstance(other, RenewalInfo):
            if other.items:
                return self.amount == other.amount and self.optional == other.optional and self.items == other.items
            return self.amount == other.amount and self.optional == other.optional
        return super().__eq__(other)


from .formatter import normalize_company_name, normalize_person_name


class CustomerInfo(BaseModel):
    name: str = ""
    region: str = ""
    contact_name: str = ""
    contact_number: str = ""
    contact_email: str = ""

    @property
    def display_name(self) -> str:
        return normalize_company_name(self.name)

    @property
    def display_contact_name(self) -> str:
        return normalize_person_name(self.contact_name)


class ProposalData(BaseModel):
    category: str = ""
    implementation_type: str = ""
    customer: CustomerInfo = Field(default_factory=CustomerInfo)
    sales_person: str = ""
    lead_source: str = ""
    quantity: int = Field(default=1, ge=1)
    items: List[QuotationItem] = Field(default_factory=list)
    renewal: RenewalInfo = Field(default_factory=RenewalInfo)
    note: str = ""
    reference_no: str = ""
    proposal_date: str = ""
    renewal_ambiguities: List[RenewalAmbiguity] = Field(default_factory=list)

    @property
    def has_unresolved_renewal(self) -> bool:
        return len(self.renewal_ambiguities) > 0 or self.renewal.is_ambiguous

    @property
    def reference_number(self) -> str:
        return self.reference_no

    @reference_number.setter
    def reference_number(self, value: str) -> None:
        self.reference_no = value

    @property
    def user_note(self) -> str:
        return self.note

    @user_note.setter
    def user_note(self, value: str) -> None:
        self.note = value

    @property
    def customer_facing_notes(self) -> list[str]:
        from .note_filter import get_customer_facing_notes
        return get_customer_facing_notes(self.note)

    @property
    def customer_facing_note(self) -> str:
        notes = self.customer_facing_notes
        return "\n".join(notes) if notes else ""

    @property
    def customer_name(self) -> str:
        return self.customer.name

    @customer_name.setter
    def customer_name(self, value: str) -> None:
        self.customer.name = value

    @property
    def display_customer_name(self) -> str:
        return self.customer.display_name

    @property
    def contact_name(self) -> str:
        return self.customer.contact_name

    @contact_name.setter
    def contact_name(self, value: str) -> None:
        self.customer.contact_name = value

    @property
    def display_contact_name(self) -> str:
        return self.customer.display_contact_name

    @property
    def display_sales_person(self) -> str:
        return normalize_person_name(self.sales_person)

    @property
    def region(self) -> str:
        return self.customer.region

    @region.setter
    def region(self, value: str) -> None:
        self.customer.region = value

    @property
    def contact_number(self) -> str:
        return self.customer.contact_number

    @contact_number.setter
    def contact_number(self, value: str) -> None:
        self.customer.contact_number = value

    @property
    def contact_email(self) -> str:
        return self.customer.contact_email

    @contact_email.setter
    def contact_email(self, value: str) -> None:
        self.customer.contact_email = value

    @property
    def hardware_price(self) -> float | None:
        for item in self.items:
            if item.product == "hardware":
                return item.unit_price
        return None

    @property
    def subscription_price(self) -> float | None:
        for item in self.items:
            if item.product in {"subscription", "rental_subscription", "pricing"}:
                return item.unit_price
        return None

    @property
    def source(self) -> str:
        return self.lead_source

    @source.setter
    def source(self, value: str) -> None:
        self.lead_source = value

    @property
    def hardware(self) -> str:
        for item in self.items:
            if item.product and "fmc" in item.product.lower():
                return item.product.upper()
            if item.description and "fmc" in item.description.lower():
                match = re.search(r"\bFMC\s*\d+\b", item.description, re.I)
                if match:
                    return match.group(0).replace(" ", "").upper()
        return "FMC130"

    @property
    def monthly_rental(self) -> float:
        for item in self.items:
            if item.unit_price > 0:
                if item.unit_price > 100 and item.unit_price % 12 == 0:
                    return item.unit_price / 12.0
                return item.unit_price
        return 37.0

    @property
    def rental_months(self) -> int:
        return 12

    @property
    def annual_subscription(self) -> float:
        for item in self.items:
            if item.unit_price > 0:
                if item.unit_price < 100:
                    return item.unit_price * 12.0
                return item.unit_price
        return 444.0

    @property
    def renewal_annual(self) -> float:
        return self.renewal.amount if self.renewal.amount is not None else 444.0


class CalculationResult(BaseModel):
    subtotal: float
    vat: float
    total: float
