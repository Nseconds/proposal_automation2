from __future__ import annotations

import math


def format_money(val: float | int | str | None) -> str:
    """Formats numeric money amounts with thousands separator and exactly two decimal places.

    Examples:
        280 -> "280.00"
        560 -> "560.00"
        1140 -> "1,140.00"
        57 -> "57.00"
        1197 -> "1,197.00"
    """
    if val is None or val == "":
        return "0.00"
    try:
        num = float(val)
        return f"{num:,.2f}"
    except (ValueError, TypeError):
        return str(val)


def format_monthly_subscription(annual_price: float | int | str | None) -> str:
    """Calculates and formats the monthly subscription amount using two-decimal truncation.

    Truncates (floors) annual_price / 12 to 2 decimal places.

    Examples:
        290 -> 290 / 12 = 24.166666... -> "24.16"
        320 -> 320 / 12 = 26.666666... -> "26.66"
    """
    if annual_price is None or annual_price == "":
        return "0.00"
    try:
        num = float(annual_price)
        monthly_raw = num / 12.0
        truncated = math.floor(monthly_raw * 100.0) / 100.0
        return f"{truncated:.2f}"
    except (ValueError, TypeError):
        return "0.00"
