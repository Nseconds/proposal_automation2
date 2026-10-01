from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP, InvalidOperation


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


def format_monthly_value(val: float | int | str | None) -> str:
    """Formats a monthly subscription numeric value for display according to precision rules:

    Rule 1: If value has <= 2 meaningful decimal places, preserve value (remove unnecessary trailing zeros).
    Rule 2: If value has > 2 meaningful decimal places, round to 1 decimal place.

    Examples:
        26           -> "26"
        26.0         -> "26"
        26.00        -> "26"
        26.6         -> "26.6"
        26.60        -> "26.6"
        26.64        -> "26.64"
        26.65        -> "26.65"
        26.666       -> "26.7"
        26.6666667   -> "26.7"
        26.123456    -> "26.1"
        30.25        -> "30.25"
        30.256       -> "30.3"
    """
    if val is None or val == "":
        return "0"
    try:
        if isinstance(val, float):
            d = Decimal(str(round(val, 8)))
        else:
            d = Decimal(str(val))
    except (ValueError, TypeError, InvalidOperation):
        return str(val)

    s = f"{d:f}"
    if "." in s:
        int_part, dec_part = s.split(".", 1)
        dec_part = dec_part.rstrip("0")
    else:
        int_part, dec_part = s, ""

    if len(dec_part) <= 2:
        return f"{int_part}.{dec_part}" if dec_part else int_part

    rounded = d.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    rs = f"{rounded:f}"
    if "." in rs:
        r_int, r_dec = rs.split(".", 1)
        r_dec = r_dec.rstrip("0")
        return f"{r_int}.{r_dec}" if r_dec else r_int
    return rs


def format_monthly_subscription(annual_price: float | int | str | None) -> str:
    """Calculates and formats the monthly subscription display string from annual_price.

    Calculates monthly = annual_price / 12.0 without changing financial calculations,
    then applies display precision rules via format_monthly_value.

    Examples:
        320 -> 320 / 12 = 26.666666... -> "26.7"
        319.68 -> 319.68 / 12 = 26.64 -> "26.64"
        363 -> 363 / 12 = 30.25 -> "30.25"
        290 -> 290 / 12 = 24.166666... -> "24.2"
    """
    if annual_price is None or annual_price == "":
        return "0"
    try:
        num = float(annual_price)
        monthly_raw = num / 12.0
        return format_monthly_value(monthly_raw)
    except (ValueError, TypeError):
        return "0"
