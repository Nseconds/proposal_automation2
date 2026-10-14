from __future__ import annotations

from datetime import date, datetime
import re
from pathlib import Path
from typing import Iterable

from .config import PRODUCTS
from .models import CustomerInfo, ProposalData, QuotationItem, RenewalInfo
from .reference_number import make_reference_number


FIELD_ALIASES: dict[str, list[str]] = {
    "category": [
        "category", "cat", "*category*", "Category", "CATEGORY",
        "catagory", "categoty", "cartegory", "categories",
    ],
    "customer_name": [
        "client name", "client", "customer name", "customer", "company name", "company",
        "Client Name", "Client name", "Customer Name", "Customer name",
        "clinet name", "clinet", "custmer name", "custmer", "compnay name",
    ],
    "region": [
        "region", "city", "location", "emirate", "Region", "regin", "reigon",
    ],
    "sales_person": [
        "sales person", "salesperson", "sales rep", "sales representative", "sales executive",
        "Sales Person", "Sales person", "Salesperson",
        "sales preson", "sales persion", "sales persn", "salesman",
    ],
    "lead_source": [
        "lead source", "source", "Lead Source", "Source",
        "lead resourse", "lead sourc", "lead-source", "leads source", "lead socurce",
    ],
    "implementation_type": [
        "implementation type", "implemantation type", "implementation", "implemantation",
        "impl type", "type", "Implementation Type", "Implemantation Type", "Implementation",
        "implimentation type", "implimantation type", "implimentation",
        "implemetation type", "implemetation",
    ],
    "quantity": [
        "quantity", "qty", "no of vehicles", "number of vehicles", "vehicles",
        "Quantity", "Qty", "QTY", "quntity", "quantitiy", "quatity",
    ],
    "hardware_price": [
        "hw", "hardware", "hardware price", "Hw", "HW", "Hardware", "Hardware price",
        "h/w", "hw price", "hardware cost", "device", "devices", "gps device", "tracking device",
        "gps tracking device", "device charge", "device price", "hardware charge",
    ],
    "subscription_price": [
        "subs", "sw", "subscription", "subscription price", "annual subscription",
        "Subs", "SUBS", "Subs:", "Sw", "SW", "Subscription", "Subscription price",
        "s/w", "sw price", "sub price", "subscription charge", "subscription charges",
        "annual subscription charge", "annual subscription charges", "software charge", "software charges",
    ],
    "renewal": [
        "renewal", "renewal fee", "renewal cost", "renewal price", "renewal pricing",
        "Renewal", "Renewal pricing", "Renewal Pricing", "renewel", "renewel pricing",
    ],
    "contact_name": [
        "contact name", "contact person", "attn", "attention",
        "Contact Name", "Contact name", "contact preson", "contct name",
    ],
    "name": [
        "name", "Name",
    ],
    "contact_number": [
        "contact number", "contact phone", "contact mobile", "phone", "mobile", "number",
        "Contact Number", "Contact number",
        "number:mobile", "number mobile", "mobile number", "phone number", "phone:mobile",
        "mobile:number", "contact no", "contact mob", "mob", "tel", "telephone",
        "number:mobile:", "phone:mobile:", "number: mobile:", "phone: mobile:",
    ],
    "contact_email": [
        "contact email", "email", "e-mail", "Contact Email", "Contact email", "mail", "contact e-mail",
    ],
    "note": [
        "note", "notes", "remarks", "Note", "remark", "comment", "comments",
    ],
    "price": [
        "price", "prices", "Price", "PRICES",
    ],
    "proposal_date": [
        "date", "proposal date", "quotation date", "quote date", "Date", "Proposal Date", "Quotation Date", "dated",
    ],
}


SEPARATORS_PATTERN = re.compile(r"[:=–—\-]")


def _normalize_label(text: str) -> str:
    cleaned = text.strip().strip("*").strip(":=-–—").strip()
    cleaned = re.sub(r"^\s*[\(\[]\s*[-–—+]\s*[\)\]]\s*", "", cleaned)
    cleaned = re.sub(r"\s*[\(\[]\s*[-–—+]\s*[\)\]]\s*$", "", cleaned)
    cleaned = re.sub(r"[:=–—\-]+", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).lower().strip()
    return cleaned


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
for asateel_alias in ["asateel", "asateel hardware", "asateel hardware price", "asateel fee", "asateel pricing", "asateel price"]:
    ALL_PRODUCT_ALIASES.add(_normalize_label(asateel_alias))


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def _is_recognized_label(left_text: str) -> str | None:
    return LABEL_TO_FIELD.get(_normalize_label(left_text))


def _is_quotation_heading(line: str) -> bool:
    cleaned = line.strip().strip("*").strip(":=-–—").strip().lower()
    return cleaned in {"quotation", "job", "proposal"}


def _find_field_split(line: str) -> tuple[str, str, str] | None:
    """Find key-value split in line.

    1. Checks if any supported separator (:, =, –, —, -) separates a recognized metadata label.
       Prefers longest recognized label match (e.g. 'Number:Mobile' over 'Number').
    2. Checks for whitespace separation (2+ spaces or tab after recognized label, or multi-word label).
    3. Falls back to standard colon (:) split if present for product lines or other entries.
    """
    clean_line = line.strip()
    if not clean_line:
        return None

    # 1. Punctuation separators
    best_candidate: tuple[str, str, str] | None = None
    for match in SEPARATORS_PATTERN.finditer(line):
        candidate_left = line[:match.start()]
        recognized = _is_recognized_label(candidate_left)
        is_prod = _normalize_label(candidate_left) in ALL_PRODUCT_ALIASES
        if recognized is not None or is_prod:
            if best_candidate is None or len(candidate_left.strip()) > len(best_candidate[0].strip()):
                best_candidate = (candidate_left, line[match.end():], match.group(0))

    if best_candidate is not None:
        return best_candidate

    # 2. Whitespace separation (no punctuation separator)
    # Check 2+ spaces or tab after any recognized label
    ws_match = re.match(r"^([A-Za-z0-9_*][A-Za-z0-9_*\s]{1,35}?)(?:\t|\s{2,})(\S.*)$", line)
    if ws_match:
        cand_left = ws_match.group(1)
        if _is_recognized_label(cand_left) is not None:
            return cand_left, ws_match.group(2), "  "

    # Multi-word recognized label followed by 1+ space
    for alias_norm in sorted(LABEL_TO_FIELD.keys(), key=len, reverse=True):
        if " " in alias_norm:
            pattern = rf"^({re.escape(alias_norm)})\s+(\S.*)$"
            m = re.match(pattern, line.strip(), re.I)
            if m:
                cand_len = len(m.group(1))
                return line[:cand_len], line[cand_len:].strip(), " "

    # Single-word quantity label followed by 1+ space and number / value (e.g. "Quantity 605", "Qty 10")
    qty_ws_match = re.match(r"^(quantity|qty|vehicles)\s+(\d+.*)$", line.strip(), re.I)
    if qty_ws_match:
        cand_len = len(qty_ws_match.group(1))
        return line[:cand_len], line[cand_len:].strip(), " "

    # 3. Product aliases followed by whitespace (or optional separator) and price/numeric expression
    for prod_alias in sorted(ALL_PRODUCT_ALIASES, key=len, reverse=True):
        pattern = rf"^({re.escape(prod_alias)})(?:\s*[:=–—\-]\s*|\s+)(\S.*)$"
        m = re.match(pattern, line.strip(), re.I)
        if m:
            val_text = m.group(2).strip()
            if _find_number(val_text) is not None or _is_standalone_price_line(val_text) or _is_optional(val_text):
                cand_len = len(m.group(1))
                left = line[:cand_len]
                sep_and_right = line[cand_len:]
                sep_match = re.match(r"^\s*([:=–—\-]?)\s*(.*)$", sep_and_right)
                sep = sep_match.group(1) if (sep_match and sep_match.group(1)) else " "
                right = sep_match.group(2) if sep_match else val_text
                return left, right, sep

    # 4. Fallback to standard colon split for product lines or unspecified keys
    if ":" in line:
        left, right = line.split(":", 1)
        return left, right, ":"

    return None


def _is_standalone_price_line(line: str) -> bool:
    cleaned = line.strip()
    if not cleaned:
        return False
    # Strip optional trailing /- or /= (common UAE quotation notation like "460/-")
    cleaned_num = re.sub(r"/\s*[-=]\s*$", "", cleaned).strip()
    # Matches expressions like "460+vat", "460 + vat", "460 + 5% vat", "460+VAT"
    if re.search(r"\b\d+(?:\.\d+)?\s*(?:\+|plus)?\s*(?:vat|5%)\b", cleaned_num, re.I):
        return True
    # Matches multiplication pricing like "37 x 12", "37 * 12"
    if re.search(r"^\d+(?:\.\d+)?\s*[x×*]\s*\d+(?:\.\d+)?(?:\s*(?:aed|dhs|dhms|per\s+month|per\s+year))?$", cleaned_num, re.I):
        return True
    # Matches currency expressions like "460 AED", "AED 460", "460 Dhs", "460 / month"
    if re.search(r"^(?:aed|dhs|dhms)\s*\d+(?:\.\d+)?", cleaned_num, re.I) or re.search(r"\d+(?:\.\d+)?\s*(?:aed|dhs|dhms|per\s+month|per\s+year)\b", cleaned_num, re.I):
        return True
    # Matches pure numbers like "460"
    if re.match(r"^[-+]?\d+(?:\.\d+)?$", cleaned_num):
        return True
    return False



def _parse_date_value(date_str: str) -> date | None:
    if not date_str:
        return None
    cleaned = date_str.strip()
    m = re.match(r"^(\d{1,2})[/\-\.](\d{1,2})[/\-\.](\d{4})$", cleaned)
    if m:
        try:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            pass
    for fmt in ("%d %B %Y", "%d %b %Y", "%B %d, %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            pass
    return None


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
    stripped_name = re.sub(r"^\s*[\(\[]\s*[-–—+]\s*[\)\]]\s*", "", raw_name)
    stripped_name = re.sub(r"\s*[\(\[]\s*[-–—+]\s*[\)\]]\s*$", "", stripped_name)
    cleaned = _normalize_label(stripped_name)

    is_explicit_negative = bool(re.search(r"[\(\[]\s*[-–—]\s*[\)\]]|^[-–—]\s+", raw_name))

    for product_id, info in PRODUCTS.items():
        aliases = [product_id] + info.get("aliases", [])
        for alias in aliases:
            if cleaned == _normalize_label(alias):
                desc = raw_name.strip()
                if info.get("item_type") == "discount":
                    if not desc.startswith("(-)"):
                        desc = f"(-) {desc.lstrip('-').strip()}"
                    else:
                        desc = re.sub(r"^[\(\[]\s*[-–—]\s*[\)\]]\s*", "(-) ", desc)
                    return product_id, desc, "discount"
                return product_id, info.get("description", raw_name), info.get("item_type", "product")

    if is_explicit_negative or "discount" in cleaned.split():
        desc = raw_name.strip()
        if not desc.startswith("(-)"):
            desc = f"(-) {desc.lstrip('-').strip()}"
        else:
            desc = re.sub(r"^[\(\[]\s*[-–—]\s*[\)\]]\s*", "(-) ", desc)
        return "special_discount", desc, "discount"

    if cleaned in {"asateel", "asateel hardware", "asateel hardware price", "asateel fee", "asateel pricing", "asateel price"}:
        return "asateel", "ASATEEL", "product"
    return cleaned.replace(" ", "_"), raw_name.strip(), "product"


def _clean_user_note(raw_note: str) -> str:
    if not raw_note:
        return ""
    cleaned = raw_note.strip()
    pattern = r"^(?:please\s+)?(?:mention|add|include|put)\s+(?:in|to|under)?\s*(?:the\s+)?notes?\s*[:,\-\s]*"
    cleaned = re.sub(pattern, "", cleaned, flags=re.I).strip()
    return cleaned


def _extract_price_and_quantity(value_text: str, default_qty: int) -> tuple[float | None, int]:
    # Strip VAT indicator from text before parsing numeric price so VAT is never double-added
    cleaned_text = re.sub(r"\+?\s*(?:plus\s+)?(?:5%?\s*)?vat\b", "", value_text, flags=re.I).strip()
    if not cleaned_text:
        cleaned_text = value_text

    # Check for annual rental expression like "( 37 x 12 = 444 AED per year)" or "37 x 12 = 444"
    rental_annual_match = re.search(r"=\s*(\d+(?:\.\d+)?)\s*(?:aed|dhs|per\s+year)?", cleaned_text, re.I)
    if rental_annual_match and ("month" in cleaned_text.lower() or "per year" in cleaned_text.lower()):
        annual_price = float(rental_annual_match.group(1))
        qty = _find_quantity(cleaned_text, default_qty)
        return annual_price, qty

    # Check for "37 x 12" or "37 * 12" without nos/qty units
    mult_12_match = re.search(r"(\d+(?:\.\d+)?)\s*[x×*]\s*12\b", cleaned_text, re.I)
    if mult_12_match and not re.search(r"\b(?:nos?|qty|vehicles?|units?)\b", cleaned_text, re.I):
        annual_price = float(mult_12_match.group(1)) * 12.0
        qty = default_qty
        return annual_price, qty

    parts = re.split(r"\s*[x×*]\s*", cleaned_text, maxsplit=1)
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

    num = _find_number(cleaned_text)
    qty = _find_quantity(cleaned_text, default_qty)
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
            # Check if this line is an ambiguous price item without a product label
            if _find_number(line) is not None:
                if "renewal" not in line.lower():
                    raise ValueError(
                        f"Ambiguous pricing item: '{line}'. Please identify the charge type "
                        f"(e.g. 'ASATEEL : {line}' or 'Hardware : {line}')."
                    )
            else:
                last_header = line.strip("*").strip()
            continue

        left, right, _ = split_res
        name = _clean(left).strip("*")
        value_text = _clean(right)

        # If left side is empty or just generic "price", it's an ambiguous pricing item
        if not name or _normalize_label(name) in {"price", "prices"}:
            if _find_number(value_text) is not None:
                raise ValueError(
                    f"Ambiguous pricing item: '{line}'. Please identify the charge type "
                    f"(e.g. 'ASATEEL : {value_text}' or 'Hardware : {value_text}')."
                )
            continue

        if not value_text:
            continue

        # Skip metadata header lines that are not pricing items
        norm_left = _normalize_label(left)
        if norm_left in LABEL_TO_FIELD and norm_left not in ALL_PRODUCT_ALIASES:
            continue

        price, quantity = _extract_price_and_quantity(value_text, default_quantity)
        if price is None:
            continue

        # Check for ambiguous unit-versus-one-time charge basis
        ambiguous_basis_pattern = r"\b(?:lump\s*sum|flat\s*fee|total\s*charge|one-time\s*total|per\s*job|for\s*all\s*vehicles?|fleet\s*total)\b"
        if re.search(ambiguous_basis_pattern, value_text + " " + name, re.I):
            if "x" not in value_text.lower() and "×" not in value_text and not re.search(r"\b(?:qty|nos?|units?)\b", value_text, re.I):
                raise ValueError(
                    f"Ambiguous unit-versus-one-time pricing charge basis: '{raw}'. "
                    "Please specify explicit quantity or charge basis (e.g. '... x 01 nos' or '... per vehicle')."
                )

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
        elif product_id == "special_discount" or item_type == "discount":
            item_type = "discount"
            if "x" not in value_text.lower() and "×" not in value_text and not re.search(r"\b(?:qty|nos?)\b", value_text, re.I):
                quantity = 1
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
        if current_field == "renewal" and (not field_blocks.get("renewal") or not "".join(field_blocks["renewal"]).strip()):
            field_blocks["renewal"].append(line)
            current_field = None
            continue

        if _is_standalone_price_line(line):
            impl_val = " ".join(field_blocks.get("implementation_type", [])).lower().strip()
            cat_val = " ".join(field_blocks.get("category", [])).lower().strip()
            is_asateel = (cat_val == "asateel") or (not cat_val and impl_val == "asateel")
            if current_field == "implementation_type" and is_asateel:
                price_lines.append(f"ASATEEL : {line}")
            else:
                price_lines.append(line)
            current_field = None
            continue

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
    impl_lower = raw_impl.lower().strip() if raw_impl else ""

    if impl_lower in {"locator", "space", "purchased", "standard", "standard locator"}:
        implementation_type = "locator"
    elif "migration" in impl_lower:
        implementation_type = raw_impl.strip()
    elif impl_lower in {"locator pro", "pro"}:
        implementation_type = "locator"
        if not category:
            category = "pro"
    elif impl_lower in {"locator pro rental", "pro rental", "pro ( rental )", "locator pro ( rental )"}:
        implementation_type = "rental"
        if not category:
            category = "pro rental"
    elif impl_lower in {"locator lite rental", "lite rental", "lite ( rental )", "locator lite ( rental )"}:
        implementation_type = "rental"
        if not category:
            category = "lite rental"
    elif impl_lower in {"locator lite", "lite"}:
        implementation_type = "locator"
        if not category:
            category = "lite"
    elif impl_lower == "asateel":
        implementation_type = "asateel"
        if not category:
            category = "asateel"
    else:
        implementation_type = raw_impl.strip() if raw_impl else ""

    # Category Detection & Inference:
    # If explicit category is absent, check if implementation type is an unambiguous category indicator.
    # Supported unambiguous indicators:
    # - "locator pro" / "pro" -> category "pro", implementation_type "locator"
    # - "locator pro rental" / "pro rental" -> category "pro rental", implementation_type "rental"
    # - "locator lite rental" / "lite rental" -> category "lite rental", implementation_type "rental"
    # - "locator lite" / "lite" -> category "lite", implementation_type "locator"
    # - "asateel" -> category "asateel", implementation_type "asateel"
    # Other implementation types (like "locator" or "rental" alone) are shared across categories and cannot infer category.
    if not category:
        if impl_lower in {"locator pro", "pro"}:
            category = "pro"
            implementation_type = "locator"
        elif impl_lower in {"locator pro rental", "pro rental", "pro ( rental )", "locator pro ( rental )"}:
            category = "pro rental"
            implementation_type = "rental"
        elif impl_lower in {"locator lite rental", "lite rental", "lite ( rental )", "locator lite ( rental )"}:
            category = "lite rental"
            implementation_type = "rental"
        elif impl_lower in {"locator lite", "lite"}:
            category = "lite"
            implementation_type = "locator"
        elif impl_lower == "asateel" or implementation_type.lower() == "asateel":
            category = "asateel"
            implementation_type = "asateel"

    quantity_text = fields.get("quantity", "")
    contact_name = fields.get("contact_name", "")
    raw_name = fields.get("name", "")

    # Map "Name" to contact_name only when unambiguous:
    # If customer_name is present and contact_name is not yet set, "Name" maps to contact_name.
    # If customer_name is missing, do NOT mistake "Name" for customer_name.
    if not contact_name and raw_name:
        contact_name = raw_name

    raw_contact_number = fields.get("contact_number", "")
    # Clean redundant mobile/phone/number label prefixes from phone numbers (e.g. "Number:Mobile: 971 55...", "Mobile: 971 52...")
    contact_number = re.sub(r"^(?:(?:mobile|phone|number|tel|cell)\s*[:=-]?\s*)+", "", raw_contact_number, flags=re.I).strip()

    raw_contact_email = fields.get("contact_email", "")
    note = _clean_user_note(fields.get("note", ""))

    contact_email = ""
    if raw_contact_email:
        if "@" in raw_contact_email:
            contact_email = raw_contact_email
        elif not re.match(r"^(?:n/?a|none|nil|null|blank|\[blank\]|\[none\]|-+|–+|—+|\s*)$", raw_contact_email.strip(), re.I):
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

    # Date handling
    proposal_date = fields.get("proposal_date", "")
    parsed_date = _parse_date_value(proposal_date)
    if parsed_date is not None:
        display_date = f"{parsed_date.day} {parsed_date.strftime('%B')} {parsed_date.year}"
    else:
        display_date = proposal_date.strip()

    # Debug logging for field isolation verification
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
        reference_no=make_reference_number(customer_name, when=parsed_date),
        proposal_date=display_date,
    )

    _enrich_subscription_description(proposal)
    return proposal


from .formatter import format_monthly_subscription


def _enrich_subscription_description(proposal: ProposalData) -> None:
    is_pro = "pro" in proposal.category.lower()
    product_label = "LOCATOR Pro" if is_pro else "LOCATOR Lite"
    user_access_desc = (
        "* User account access via Web, iOS, and Android applications for Administrators, "
        "and mobile application access (iOS and Android) for field staff\n"
        if is_pro
        else "* User account access via Web, iOS, and Android applications for Administrators\n"
    )
    for item in proposal.items:
        if item.product == "subscription":
            monthly_str = format_monthly_subscription(item.unit_price)
            item.description = (
                f"Annual Subscription – GPS Tracking Solution [{product_label}]\n"
                f"* Access to Premium GPS Tracking Software [{product_label}]\n"
                f"{user_access_desc}"
                "* Annual data connectivity charges for the Etisalat SIM card\n"
                "* Detailed Training at the Customer's premise\n"
                f"(AED {monthly_str}/month × 12 months)"
            )
