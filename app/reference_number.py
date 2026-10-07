from __future__ import annotations

from datetime import date
import re

from .config import REFERENCE_DATE_SEPARATOR, REFERENCE_FIXED_SERIAL, REFERENCE_SEPARATOR


def customer_code(customer_name: str) -> str:
    clean_name = re.sub(
        r"(?:[\s\-\.]*(?:L\.L\.C|S\.P\.C|F\.Z\.C|F\.Z\.E|P\.J\.S\.C)\.?)+$",
        "",
        customer_name,
        flags=re.I,
    )
    words = re.findall(r"[A-Za-z0-9]+", clean_name.upper())
    if not words:
        return "CUS"
    code = "".join(word[0] for word in words)
    return code[:12]


def make_reference_number(customer_name: str, when: date | None = None) -> str:
    when = when or date.today()
    code = customer_code(customer_name)
    day = f"{when.day:02d}"
    month = f"{when.month:02d}"
    year = f"{when.year:04d}"
    return f"{code}{REFERENCE_SEPARATOR}{REFERENCE_FIXED_SERIAL}{day}{REFERENCE_DATE_SEPARATOR}{month}{REFERENCE_DATE_SEPARATOR}{year}"
