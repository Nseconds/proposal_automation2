from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

from .config import PRODUCTS
from .models import CustomerInfo, ProposalData, QuotationItem, RenewalInfo
from .reference_number import make_reference_number


FIELD_ALIASES: dict[str, list[str]] = {
    "category": ["category", "cat", "*category*", "Category", "CATEGORY"],
    "customer_name": [
        "client name", "client", "customer name", "customer", "company name", "company",
        "Client Name", "Client name", "Customer Name", "Customer name"
    ],
    "region": ["region", "city", "location", "emirate", "Region"],
    "sales_person": [
        "sales person", "salesperson", "sales rep", "sales representative", "sales executive",
        "Sales Person", "Sales person", "Salesperson"
    ],
    "lead_source": ["lead source", "source", "Lead Source", "Source"],
    "implementation_type": [
        "implementation type", "implemantation type", "implementation", "implemantation",
        "impl type", "type", "Implementation Type", "Implemantation Type", "Implementation"
    ],
    "quantity": [
        "quantity", "qty", "no of vehicles", "number of vehicles", "vehicles",
        "Quantity", "Qty", "QTY"
    ],
    "hardware_price": [
        "hw", "hardware", "hardware price", "Hw", "HW", "Hardware", "Hardware price"
    ],
    "subscription_price": [
        "subs", "sw", "subscription", "subscription price", "annual subscription",
        "Subs", "SUBS", "Subs:", "Sw", "SW", "Subscription", "Subscription price"
    ],
    "renewal": [
        "renewal", "renewal fee", "renewal cost", "renewal price", "renewal pricing",
        "Renewal", "Renewal pricing", "Renewal Pricing"
    ],
    "contact_name": [
        "contact name", "contact person", "attn", "attention",
        "Contact Name", "Contact name"
    ],
    "contact_number": [
        "contact number", "contact phone", "contact mobile", "phone", "mobile", "number",
        "Contact Number", "Contact number"
    ],
    "contact_email": [
        "contact email", "email", "e-mail", "Contact Email", "Contact email"
    ],
    "note": ["note", "notes", "remarks", "Note"],
    "price": ["price", "prices", "Price", "PRICES"],
}


SEPARATORS_PATTERN = re.compile(r"[:=–—\-]")


def _normalize_label(text: str) -> str:
    cleaned = text.strip().strip("*").strip(":=-–—").strip()
    cleaned = re.sub(r"\s+", " ", cleaned).lower()
    return cleaned


def _is_quotation_heading(line: str) -> bool:
    cleaned = line.strip().strip("*").strip(":=-–—").strip().lower()
    return cleaned in {"quotation", "job", "proposal"}


def _find_field_split(line: str) -> tuple[str, str, str] | None:
    """Find key-value split in line.

    1. First checks if any supported separator (:, =, –, —, -) separates a recognized metadata label.
    2. Falls back to standard colon (:) split if present for product lines or other entries.
    """
    for match in SEPARATORS_PATTERN.finditer(line):
        sep_start = match.start()
        sep_end = match.end()
        candidate_left = line[:sep_start]
        recognized = _is_recognized_label(candidate_left)
        if recognized is not None:
            return candidate_left, line[sep_end:], match.group(0)

    if ":" in line:
        left, right = line.split(":", 1)
        return left, right, ":"

    return None


LABEL_TO_FIELD: dict[str, str] = {}
for field_name, aliases in FIELD_ALIASES.items():
    for alias in aliases:
        LABEL_TO_FIELD[_normalize_label(alias)] = field_name


ALL_PRODUCT_ALIASES: set[str] = set()
for prod_id, info in PRODUCTS.items():
    ALL_PRODUCT_ALIASES.add(_normalize_label(prod_id))
    for alias in info.get("aliases", []):
        ALL_PRODUCT_ALIASES.add(_normalize_label(alias))
for alias in FIELD_ALIASES.get("hardware_price", []) + FIELD_ALIASES.get("subscription_price", []):
    ALL_PRODUCT_ALIASES.add(_normalize_label(alias))


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def _is_recognized_label(left_text: str) -> str | None:
    return LABEL_TO_FIELD.get(_normalize_label(left_text))


def _is_product_line(left: str, right: str) -> bool:
    norm_left = _normalize_label(left)
    if norm_left in ALL_PRODUCT_ALIASES:
        return True
    if re.search(r"\b(?:line\s*\d+|note|notes|remark|remarks|comment|comments|instruction|instructions)\b", norm_left, re.I):
        return False
    if _find_number(right) is not None and norm_left not in LABEL_TO_FIELD:
        return True
    return False


def _find_number(text: str) -> float | None:
    mult_match = re.search(r"(\d+(?:\.\d+)?)\s*[x×*]\s*(\d+(?:\.\d+)?)", text, re.I)
    if mult_match:
        return float(mult_match.group(1)) * float(mult_match.group(2))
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
    cleaned = _normalize_label(raw_name)
    for product_id, info in PRODUCTS.items():
        aliases = [product_id] + info.get("aliases", [])
        for alias in aliases:
            if cleaned == _normalize_label(alias):
                return product_id, info.get("description", raw_name), info.get("item_type", "product")
    return cleaned.replace(" ", "_"), raw_name.strip(), "product"


def _clean_user_note(raw_note: str) -> str:
    if not raw_note:
        return ""
    cleaned = raw_note.strip()
    pattern = r"^(?:please\s+)?(?:mention|add|include|put)\s+(?:in|to|under)?\s*(?:the\s+)?notes?\s*[:,\-\s]*"
    cleaned = re.sub(pattern, "", cleaned, flags=re.I).strip()
    return cleaned


def _extract_price_and_quantity(value_text: str, default_qty: int) -> tuple[float | None, int]:
    # Check for annual rental expression like "( 37 x 12 = 444 AED per year)" or "37 x 12 = 444"
    rental_annual_match = re.search(r"=\s*(\d+(?:\.\d+)?)\s*(?:aed|dhs|per\s+year)?", value_text, re.I)
    if rental_annual_match and ("month" in value_text.lower() or "per year" in value_text.lower()):
        annual_price = float(rental_annual_match.group(1))
        qty = _find_quantity(value_text, default_qty)
        return annual_price, qty

    # Check for "37 x 12" or "37 * 12" without nos/qty units
    mult_12_match = re.search(r"(\d+(?:\.\d+)?)\s*[x×*]\s*12\b", value_text, re.I)
    if mult_12_match and not re.search(r"\b(?:nos?|qty|vehicles?|units?)\b", value_text, re.I):
        annual_price = float(mult_12_match.group(1)) * 12.0
        qty = default_qty
        return annual_price, qty

    parts = re.split(r"\s*[x×*]\s*", value_text, maxsplit=1)
    if len(parts) == 2:
        left, right = parts[0], parts[1]
        num_left = re.search(r"[-+]?\d+(?:\.\d+)?", left.replace(",", ""))
        num_right = re.search(r"[-+]?\d+(?:\.\d+)?", right.replace(",", ""))

        if num_left and num_right:
            val_left = float(num_left.group(0))
            val_right = float(num_right.group(0))

            left_has_qty = bool(re.search(r"\b(?:nos?|qty|vehicles?|units?)\b", left, re.I))
            right_has_qty = bool(re.search(r"\b(?:nos?|qty|vehicles?|units?)\b", right, re.I))

            left_has_curr = bool(re.search(r"\b(?:aed|dhs|dhms)\b", left, re.I))
            right_has_curr = bool(re.search(r"\b(?:aed|dhs|dhms)\b", right, re.I))

            if left_has_qty and not right_has_qty:
                return val_right, int(val_left)
            elif right_has_qty and not left_has_qty:
                return val_left, int(val_right)
            elif left_has_curr and not right_has_curr:
                return val_left, int(val_right)
            elif right_has_curr and not left_has_curr:
                return val_right, int(val_left)
            else:
                if val_right < val_left or right.strip().startswith("0"):
                    return val_left, int(val_right)
                else:
                    return val_right, int(val_left)

    num = _find_number(value_text)
    qty = _find_quantity(value_text, default_qty)
    return num, qty


def _parse_price_lines(lines: Iterable[str], default_quantity: int) -> list[QuotationItem]:
    items: list[QuotationItem] = []
    last_header = ""

    for raw in lines:
        line = _clean(raw)
        if not line:
            continue

        split_res = _find_field_split(line)
        if split_res is None:
            if not _find_number(line):
                last_header = line.strip("*").strip()
            continue

        left, right, _ = split_res
        name = _clean(left).strip("*")
        value_text = _clean(right)
        if not name or not value_text:
            continue

        # Skip metadata header lines that are not pricing items
        norm_left = _normalize_label(left)
        if norm_left in LABEL_TO_FIELD and norm_left not in ALL_PRODUCT_ALIASES:
            continue

        price, quantity = _extract_price_and_quantity(value_text, default_quantity)
        if price is None:
            continue

        optional = _is_optional(value_text)
        free_of_cost = bool(re.search(r"\b(?:free\s+of\s+cost|foc)\b|\bfree\b", value_text + " " + name + " " + last_header, re.I))
        product_id, description, item_type = _normalize_product(name)

        if last_header and last_header.lower() not in name.lower():
            description = f"{last_header}\n{description}"
            last_header = ""

        if product_id == "hardware":
            quantity = default_quantity
        elif product_id in {"subscription", "pricing", "rental_subscription"}:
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
                free_of_cost=free_of_cost,
                item_type=item_type,
            )
        )

    return items


def _parse_raw_blocks(text: str) -> tuple[dict[str, str], list[str]]:
    """Parse raw quotation text into structured field blocks and price section lines.

    Handles multi-line values, continuation lines, and field boundaries cleanly.
    Supports colon (:), hyphen (-), en-dash (–), em-dash (—), and equals (=) separators.
    """
    normalized_text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.strip() for line in normalized_text.splitlines()]

    field_blocks: dict[str, list[str]] = {}
    price_lines: list[str] = []

    current_field: str | None = None
    in_price_section = False

    for line in lines:
        if not line:
            continue

        if _is_quotation_heading(line):
            current_field = None
            in_price_section = False
            continue

        split_res = _find_field_split(line)
        if split_res is not None:
            left, right, _ = split_res
            recognized = _is_recognized_label(left)

            if recognized == "price":
                in_price_section = True
                current_field = None
                if right.strip():
                    price_lines.append(right.strip())
                continue

            if recognized in {"hardware_price", "subscription_price"} or _is_product_line(left, right):
                price_lines.append(line)
                current_field = None
                continue

            if recognized is not None:
                in_price_section = False
                current_field = recognized
                if recognized not in field_blocks:
                    field_blocks[recognized] = []
                if right.strip():
                    field_blocks[recognized].append(right.strip())
                continue

        # Line does not contain a recognized label or split
        if in_price_section:
            price_lines.append(line)
        elif current_field is not None:
            field_blocks[current_field].append(line)

    joined_fields: dict[str, str] = {}
    for k, v_lines in field_blocks.items():
        joined_val = " ".join(v_lines)
        joined_fields[k] = re.sub(r"\s+", " ", joined_val).strip()

    return joined_fields, price_lines


def _validate_field_boundaries(customer_name: str, contact_name: str, sales_person: str) -> None:
    for label in ["region", "sales person", "contact name", "contact number", "contact email", "implementation type", "quantity", "renewal"]:
        for sep in [":", " -", " –", " —", " ="]:
            if f"{label}{sep}" in customer_name.lower():
                raise ValueError(f"Field boundary violation: customer_name contains '{label}{sep}'")


def parse_quotation(text: str) -> ProposalData:
    if not text or not text.strip():
        raise ValueError("Quotation input is empty.")

    fields, price_lines = _parse_raw_blocks(text)

    raw_category = fields.get("category", "")
    category = raw_category.lower().strip() if raw_category else ""

    customer_name = fields.get("customer_name", "")
    region = fields.get("region", "")
    sales_person = fields.get("sales_person", "")
    lead_source = fields.get("lead_source", "")

    raw_impl = fields.get("implementation_type", "")
    if raw_impl:
        if raw_impl.lower().strip() in {"locator", "space", "purchased", "standard", "standard locator"}:
            implementation_type = "locator"
        elif "migration" in raw_impl.lower():
            implementation_type = raw_impl.strip()
        else:
            implementation_type = raw_impl.strip()
    else:
        implementation_type = ""

    quantity_text = fields.get("quantity", "")
    contact_name = fields.get("contact_name", "")
    contact_number = fields.get("contact_number", "")
    raw_contact_email = fields.get("contact_email", "")
    note = _clean_user_note(fields.get("note", ""))

    contact_email = ""
    if raw_contact_email:
        if "@" in raw_contact_email:
            contact_email = raw_contact_email
        else:
            if note:
                note = f"{note} {raw_contact_email}".strip()
            else:
                note = raw_contact_email.strip()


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
    items = _parse_price_lines(price_lines, quantity)

    # Extract renewal information
    renewal_amount: float | None = None
    renewal_optional = False

    renewal_str = fields.get("renewal", "")
    if renewal_str:
        num = _find_number(renewal_str)
        if num is not None:
            renewal_amount = num
            renewal_optional = _is_optional(renewal_str)

    if renewal_amount is None:
        for line in price_lines:
            if "renewal" in line.lower():
                num = _find_number(line)
                if num is not None:
                    renewal_amount = num
                    renewal_optional = _is_optional(line)
                    break

    # Debug logging for field isolation verification (Section 22)
    print(f"[PARSER DEBUG] CUSTOMER_NAME: {repr(customer_name)}")
    print(f"[PARSER DEBUG] CONTACT_NAME:  {repr(contact_name)}")
    print(f"[PARSER DEBUG] PREPARED_BY:   {repr(sales_person)}")

    _validate_field_boundaries(customer_name, contact_name, sales_person)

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


from .formatter import format_monthly_subscription


def _enrich_subscription_description(proposal: ProposalData) -> None:
    for item in proposal.items:
        if item.product == "subscription":
            monthly_str = format_monthly_subscription(item.unit_price)
            item.description = (
                "Annual Subscription – GPS Tracking Solution [LOCATOR Lite]\n"
                "* Access to Premium GPS Tracking Software [LOCATOR Lite]\n"
                "* User account access via Web, iOS, and Android applications for Administrators\n"
                "* Annual data connectivity charges for the Etisalat SIM card\n"
                "* Detailed Training at the Customer's premise\n"
                f"(AED {monthly_str}/month × 12 months)"
            )
