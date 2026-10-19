from __future__ import annotations

from pathlib import Path

from .config import ROOT, TEMPLATE_MAP


def normalize(value: str) -> str:
    return " ".join((value or "").strip().lower().split())


def select_template(category: str, implementation_type: str) -> tuple[str, Path]:
    category_n = normalize(category)
    implementation_n = normalize(implementation_type)

    # Alias mappings for template selection
    locator_aliases = {
        "locator", "space", "purchased", "standard", "standard locator",
        "locator - migration", "locator migration", "migration",
        "locator ( existing )", "locator (existing)", "locator existing",
        "locator ( existing", "existing", "",
    }
    if category_n in {"lite", "locator lite"}:
        category_n = "lite"
        if implementation_n in locator_aliases:
            implementation_n = "locator"
    elif category_n in {"lite rental", "locator lite rental"}:
        category_n = "lite rental"
        if implementation_n in {"locator rental", "rental", "locator", "space", ""}:
            implementation_n = "rental"
    elif category_n in {"pro", "locator pro"}:
        if "rental" in implementation_n:
            category_n = "pro"
            implementation_n = "rental"
        else:
            category_n = "pro"
            if implementation_n in locator_aliases:
                implementation_n = "locator"
    elif category_n in {"pro ( rental )", "pro rental", "locator pro rental", "locator pro ( rental )"}:
        category_n = "pro"
        implementation_n = "rental"
    elif category_n in {"asateel"}:
        category_n = "asateel"
        if implementation_n in locator_aliases or implementation_n == "asateel":
            implementation_n = "asateel"

    supported = {
        ("lite", "locator"): "LOCATOR Lite",
        ("lite", "rental"): "LOCATOR Lite Rental",
        ("lite rental", "rental"): "LOCATOR Lite Rental",
        ("pro", "locator"): "LOCATOR Pro",
        ("pro", "rental"): "LOCATOR Pro Rental",
        ("pro rental", "rental"): "LOCATOR Pro Rental",
        ("asateel", "locator"): "ASATEEL",
        ("asateel", ""): "ASATEEL",
        ("asateel", "asateel"): "ASATEEL",
    }

    key = (category_n, implementation_n)
    if key not in supported:
        raise ValueError(
            f"No active template is configured for category='{category}' "
            f"and implementation_type='{implementation_type}'."
        )

    template_key = supported[key]
    entry = TEMPLATE_MAP[template_key]
    docx_rel = entry["docx"] if isinstance(entry, dict) else entry
    path = ROOT / docx_rel
    if not path.exists():
        raise FileNotFoundError(f"Template not found: {path}")

    return template_key, path
