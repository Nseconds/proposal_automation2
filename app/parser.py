from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

from .config import PRODUCTS
from .models import CustomerInfo, ProposalData, QuotationItem, RenewalInfo
from .reference_number import make_reference_number


FIELD_ALIASES = {
    "category": ["category", "cat", "*category*"],
    "customer_name": ["client name", "client", "customer name", "customer", "company name", "company"],
    "region": ["region", "city", "location", "emirate"],
    "sales_person": ["sales person", "salesperson", "sales rep", "sales representative", "sales executive"],
    "lead_source": ["lead source", "source"],
    "implementation_type": [
        "implementation type",
        "implemantation type",
        "implementation",
        "implemantation",
        "impl type",
        "type",
    ],
    "quantity": ["quantity", "qty", "no of vehicles", "number of vehicles", "vehicles"],
    "contact_name": ["contact name", "contact person", "attn", "attention"],
    "contact_number": ["contact number", "contact phone", "contact mobile", "phone", "mobile", "number"],
    "contact_email": ["contact email", "email", "e-mail"],
    "note": ["note", "notes", "remarks"],
}


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def _find_field_by_aliases(lines: list[str], aliases: list[str]) -> str:
    normalized_aliases = [a.lower().strip("*") for a in aliases]
    for line in lines:
        if ":" not in line:
            continue
        left, right = line.split(":", 1)
        cleaned_left = _clean(left).lower().strip("*").strip()
        if cleaned_left in normalized_aliases:
            return _clean(right)
    return ""


def _find_number(text: str) -> float | None:
    match = re.search(r"[-+]?\d+(?:\.\d+)?", text.replace(",", ""))
    return float(match.group(0)) if match else None


def _find_quantity(text: str, default: int) -> int:
    match = re.search(r"(?:x|×|\bqty\b|\bnos?\b)\s*:?\s*(\d+)", text, re.I)
    if match:
        return int(match.group(1))
    match_num = _find_number(text)
    if match_num is not None:
        return int(match_num)
    return default


def _is_optional(text: str) -> bool:
    return bool(re.search(r"\boptional\b", text, re.I))


def _normalize_product(raw_name: str) -> tuple[str, str, str]:
    cleaned = _clean(raw_name).lower().strip("*")
    for product_id, info in PRODUCTS.items():
        aliases = [product_id] + info.get("aliases", [])
        for alias in aliases:
            if cleaned == _clean(alias).lower().strip("*"):
                return product_id, info.get("description", raw_name), info.get("item_type", "product")
    return cleaned.replace(" ", "_"), raw_name.strip(), "product"


def _parse_price_lines(lines: Iterable[str], default_quantity: int) -> list[QuotationItem]:
    items: list[QuotationItem] = []

    for raw in lines:
        line = _clean(raw)
        if not line or ":" not in line:
            continue

        left, right = line.split(":", 1)
        name = _clean(left).strip("*")
        value_text = _clean(right)
        if not name or not value_text:
            continue

        # Skip metadata header lines that are not pricing items
        left_lower = name.lower()
        if any(
            alias in left_lower
            for field in [
                "category",
                "client name",
                "customer name",
                "region",
                "sales person",
                "salesperson",
                "source",
                "implementation",
                "implemantation",
                "quantity",
                "qty",
                "contact",
                "renewal",
                "note",
            ]
            for alias in (FIELD_ALIASES.get(field, [field]))
        ):
            continue

        price = _find_number(value_text)
        if price is None:
            continue

        optional = _is_optional(value_text)
        quantity = _find_quantity(value_text, default_quantity)
        product_id, description, item_type = _normalize_product(name)

        if product_id == "hardware":
            quantity = default_quantity
        elif product_id == "subscription":
            quantity = default_quantity
            item_type = "subscription"
        elif product_id == "special_discount":
            quantity = 1
            item_type = "discount"
        elif "x" not in value_text.lower() and "×" not in value_text:
            quantity = default_quantity

        items.append(
            QuotationItem(
                product=product_id,
                description=description,
                quantity=quantity,
                unit_price=price,
                optional=optional,
                included=not optional,
                item_type=item_type,
            )
        )

    return items


def parse_quotation(text: str) -> ProposalData:
    if not text or not text.strip():
        raise ValueError("Quotation input is empty.")

    lines = [_clean(line) for line in text.splitlines()]
    lines = [line for line in lines if line]

    category = _find_field_by_aliases(lines, FIELD_ALIASES["category"])
    customer_name = _find_field_by_aliases(lines, FIELD_ALIASES["customer_name"])
    region = _find_field_by_aliases(lines, FIELD_ALIASES["region"])
    sales_person = _find_field_by_aliases(lines, FIELD_ALIASES["sales_person"])
    lead_source = _find_field_by_aliases(lines, FIELD_ALIASES["lead_source"])
    implementation_type = _find_field_by_aliases(lines, FIELD_ALIASES["implementation_type"])
    quantity_text = _find_field_by_aliases(lines, FIELD_ALIASES["quantity"])
    contact_name = _find_field_by_aliases(lines, FIELD_ALIASES["contact_name"])
    contact_number = _find_field_by_aliases(lines, FIELD_ALIASES["contact_number"])
    contact_email = _find_field_by_aliases(lines, FIELD_ALIASES["contact_email"])
    note = _find_field_by_aliases(lines, FIELD_ALIASES["note"])

    if not category:
        raise ValueError("Missing category (e.g. Category: Lite).")
    if not customer_name:
        raise ValueError("Missing Client name (e.g. Client Name: TABAK).")
    if not implementation_type:
        raise ValueError("Missing Implementation Type (e.g. Implementation Type: Space).")

    quantity_value = _find_number(quantity_text)
    quantity = int(quantity_value) if quantity_value is not None else 1
    if quantity < 1:
        quantity = 1

    # Extract price items
    items = _parse_price_lines(lines, quantity)

    # Extract renewal information
    renewal_amount: float | None = None
    renewal_optional = False
    for line in lines:
        cleaned_l = line.lower()
        if "renewal" in cleaned_l:
            num = _find_number(line)
            if num is not None:
                renewal_amount = num
                renewal_optional = _is_optional(line)
                break

    proposal = ProposalData(
        category=category,
        implementation_type=implementation_type,
        customer=CustomerInfo(
            name=customer_name,
            region=region,
            contact_name=contact_name,
            contact_number=contact_number,
            contact_email=contact_email,
        ),
        sales_person=sales_person,
        lead_source=lead_source,
        quantity=quantity,
        items=items,
        renewal=RenewalInfo(amount=renewal_amount, optional=renewal_optional),
        note=note,
        reference_no=make_reference_number(customer_name),
    )

    _enrich_subscription_description(proposal)
    return proposal


def _enrich_subscription_description(proposal: ProposalData) -> None:
    for item in proposal.items:
        if item.product == "subscription":
            monthly = item.unit_price / 12
            item.description = (
                "Annual Subscription – GPS Tracking Solution [LOCATOR Lite]\n"
                "* Access to Premium GPS Tracking Software [LOCATOR Lite]\n"
                "* User account access via Web, iOS, and Android applications for Administrators\n"
                "* Annual data connectivity charges for the Etisalat SIM card\n"
                "* Detailed Training at the Customer's premise\n"
                f"(AED {monthly:.1f}/month × 12 months)"
            )
