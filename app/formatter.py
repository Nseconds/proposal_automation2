from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
import re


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


LEGAL_SUFFIXES_MAP: dict[str, str] = {
    "llc": "LLC",
    "l.l.c": "L.L.C",
    "l.l.c.": "L.L.C.",
    "spc": "SPC",
    "s.p.c": "S.P.C",
    "s.p.c.": "S.P.C.",
    "pjsc": "PJSC",
    "p.j.s.c": "P.J.S.C",
    "p.j.s.c.": "P.J.S.C.",
    "pr.j.s.c": "Pr.J.S.C",
    "pr.j.s.c.": "Pr.J.S.C.",
    "fzc": "FZC",
    "f.z.c": "F.Z.C",
    "f.z.c.": "F.Z.C.",
    "fze": "FZE",
    "f.z.e": "F.Z.E",
    "f.z.e.": "F.Z.E.",
    "fz-llc": "FZ-LLC",
    "fzco": "FZCO",
    "ltd": "LTD",
    "ltd.": "LTD.",
    "l.t.d.": "L.T.D.",
    "inc": "INC",
    "inc.": "INC.",
    "corp": "CORP",
    "corp.": "CORP.",
    "co": "CO",
    "co.": "CO.",
    "wll": "WLL",
    "w.l.l": "W.L.L",
    "w.l.l.": "W.L.L.",
    "plc": "PLC",
    "plc.": "PLC.",
    "gmbh": "GMBH",
    "bv": "BV",
    "nv": "NV",
    "sa": "SA",
    "sarl": "SARL",
}

COMMON_ACRONYMS: dict[str, str] = {
    "bpo": "BPO",
    "grp": "GRP",
    "it": "IT",
    "gps": "GPS",
    "obu": "OBU",
    "fmc": "FMC",
    "noc": "NOC",
    "uae": "UAE",
    "usa": "USA",
    "uk": "UK",
    "ksa": "KSA",
    "gcc": "GCC",
    "iso": "ISO",
    "m/s": "M/S",
}


def _capitalize_personal_token(token: str) -> str:
    """Capitalize a single personal name component while preserving hyphens, periods, and apostrophes."""
    if not token:
        return token
    # Split by hyphen
    if "-" in token:
        return "-".join(_capitalize_personal_token(part) for part in token.split("-"))
    # Split by apostrophe
    if "'" in token:
        return "'".join(_capitalize_personal_token(part) for part in token.split("'"))
    # Split by period if internal/trailing period exists (e.g. 'mr.', 'dr.', 'j.k.', 'n.')
    if "." in token:
        parts = token.split(".")
        return ".".join(_capitalize_personal_token(p) for p in parts)
    return token[0].upper() + token[1:].lower()


def normalize_person_name(name: str | None) -> str:
    """Normalize personal names for display.
    
    Rules:
      1. Trim leading and trailing whitespace.
      2. Normalize repeated spaces.
      3. Capitalize first letter of each component.
      4. Preserve punctuation (hyphens, periods, apostrophes).
      5. Preserve titles (Mr., Ms., Dr., etc.) without adding unsupplied titles.
      6. Return empty string for None/empty input.

    Examples:
      'ajmal roshan'       -> 'Ajmal Roshan'
      'AJMAL ROSHAN'       -> 'Ajmal Roshan'
      'aJmAl rOsHaN'       -> 'Ajmal Roshan'
      'mr. test'           -> 'Mr. Test'
      'sergey savarotzko'  -> 'Sergey Savarotzko'
      'walid'              -> 'Walid'
      'umarmukthadh n'     -> 'Umarmukthadh N'
      'jean-pierre'        -> 'Jean-Pierre'
    """
    if not name:
        return ""
    cleaned = re.sub(r"\s+", " ", str(name).strip())
    if not cleaned:
        return ""
    tokens = cleaned.split(" ")
    return " ".join(_capitalize_personal_token(t) for t in tokens)


def _normalize_company_word(word: str) -> str:
    if not word:
        return word

    # Preserve standalone dashes/separators
    if word in {"-", "–", "—"}:
        return word

    # Strip surrounding punctuation like brackets or quotes or commas
    m = re.match(r"^([(\"'\s]*)(.*?)([)\",.'\s]*)$", word)
    if m:
        prefix, core, suffix = m.groups()
    else:
        prefix, core, suffix = "", word, ""

    core_lower = core.lower()

    # Match known legal suffixes
    if core_lower in LEGAL_SUFFIXES_MAP:
        return f"{prefix}{LEGAL_SUFFIXES_MAP[core_lower]}{suffix}"

    # Match known common acronyms
    if core_lower in COMMON_ACRONYMS:
        return f"{prefix}{COMMON_ACRONYMS[core_lower]}{suffix}"

    # Single character (e.g. G, R, P)
    if len(core) == 1 and core.isalpha():
        return f"{prefix}{core.upper()}{suffix}"

    # If hyphenated word like FZ-LLC, AL-MANSOOR, high-tech
    if "-" in core:
        subparts = [_normalize_company_word(p) for p in core.split("-")]
        return f"{prefix}{'-'.join(subparts)}{suffix}"

    # Conservative policy: preserve existing acronyms or registered uppercase names (length >= 2)
    if core.isupper() and len(core) >= 2:
        return f"{prefix}{core}{suffix}"

    # Otherwise, capitalize standard word: e.g. international -> International
    core_cap = core[0].upper() + core[1:].lower() if core else core
    return f"{prefix}{core_cap}{suffix}"


def normalize_company_name(name: str | None) -> str:
    """Normalize customer / company names for display.
    
    Applies a conservative company-name policy:
      1. Trims whitespace and collapses repeated spaces.
      2. Preserves registered legal suffixes (L.L.C, S.P.C, LLC, SPC, FZC, etc.).
      3. Preserves acronyms (BPO, GRP, IT, etc.) and single-letter abbreviations.
      4. Capitalizes standard lowercase/mixed words (e.g. 'international' -> 'International').
      5. Preserves existing uppercase trade names without destructive alterations.
      6. Returns empty string for None/empty input.

    Examples:
      'ALPHASTEEL G R P - L.L.C - S.P.C' -> 'ALPHASTEEL G R P - L.L.C - S.P.C'
      'Zee Stores international'          -> 'Zee Stores International'
      'Baden BPO'                         -> 'Baden BPO'
      'eastern international llc'         -> 'Eastern International LLC'
    """
    if not name:
        return ""
    cleaned = re.sub(r"\s+", " ", str(name).strip())
    if not cleaned:
        return ""
    tokens = cleaned.split(" ")
    return " ".join(_normalize_company_word(t) for t in tokens)


def normalize_name(name: str | None, is_company: bool = False) -> str:
    """Unified entrypoint to normalize either a person name or company name for display."""
    if is_company:
        return normalize_company_name(name)
    return normalize_person_name(name)

