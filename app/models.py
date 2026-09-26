from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, Field


class QuotationItem(BaseModel):
    product: str
    description: str = ""
    quantity: int = Field(default=1, ge=1)
    unit_price: float = Field(default=0.0, ge=0)
    optional: bool = False
    included: bool = True
    item_type: str = "product"
    image: Optional[str] = None


class RenewalInfo(BaseModel):
    amount: Optional[float] = None
    optional: bool = False


class CustomerInfo(BaseModel):
    name: str = ""
    region: str = ""
    contact_name: str = ""
    contact_number: str = ""
    contact_email: str = ""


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

    @property
    def reference_number(self) -> str:
        return self.reference_no

    @reference_number.setter
    def reference_number(self, value: str) -> None:
        self.reference_no = value

    @property
    def customer_name(self) -> str:
        return self.customer.name

    @customer_name.setter
    def customer_name(self, value: str) -> None:
        self.customer.name = value

    @property
    def contact_name(self) -> str:
        return self.customer.contact_name

    @contact_name.setter
    def contact_name(self, value: str) -> None:
        self.customer.contact_name = value



class CalculationResult(BaseModel):
    subtotal: float
    vat: float
    total: float
