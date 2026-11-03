from __future__ import annotations

from pathlib import Path
import re

from .config import ROOT, TEMPLATE_MAP


def normalize(value: str) -> str:
    """Normalize string by trimming, lowercasing, standardizing spacing around punctuation, and collapsing whitespace."""
    val = (value or "").strip().lower()
    val = re.sub(r"\s*([+\-])\s*", r" \1 ", val)
    return " ".join(val.split())


def select_template(category: str, implementation_type: str = "Locator") -> tuple[str, Path]:
    category_n = normalize(category)
    implementation_n = normalize(implementation_type)

    # Alias mappings for template selection
    locator_aliases = {
        "locator", "space", "purchased", "standard", "standard locator",
        "locator - migration", "locator migration", "migration",
        "locator ( existing )", "locator (existing)", "locator existing",
        "locator ( existing", "existing", "",
    }
    dashcam_impl_aliases = {
        "locator + dashcam", "locator + dash cam",
        "locator + dash - cam", "locator dash - cam",
        "locator dashcam", "locator dash cam",
        "dashcam", "dash cam", "dash - cam",
    }

    if category_n in {"lite", "locator lite"}:
        category_n = "lite"
        if implementation_n in locator_aliases:
            implementation_n = "locator"
        elif implementation_n in dashcam_impl_aliases:
            implementation_n = "locator + dashcam"
        elif implementation_n in {"locator rental", "rental"}:
            implementation_n = "rental"
    elif category_n in {"lite rental", "locator lite rental"}:
        category_n = "lite rental"
        if implementation_n in {"locator rental", "rental", "locator", "space", ""}:
            implementation_n = "rental"
    elif category_n in {"pro", "locator pro"}:
        category_n = "pro"
        if "rental" in implementation_n:
            implementation_n = "rental"
        elif implementation_n in dashcam_impl_aliases:
            implementation_n = "locator + dashcam"
        elif implementation_n in locator_aliases:
            implementation_n = "locator"
    elif category_n in {"pro ( rental )", "pro rental", "locator pro rental", "locator pro ( rental )"}:
        category_n = "pro"
        implementation_n = "rental"
    elif category_n in {"asateel"}:
        category_n = "asateel"
        if implementation_n in locator_aliases or implementation_n == "asateel":
            implementation_n = "asateel"
    elif category_n in {
        "locator pro + dashcam", "locator pro+dashcam", "pro + dashcam", "pro+dashcam",
        "locator pro dashcam", "pro dashcam", "locator dashcam", "dashcam",
        "locator pro + dash cam", "locator pro dash cam", "pro + dash cam", "pro dash cam",
        "locator dash cam", "dash cam", "locator_pro_dashcam",
    }:
        category_n = "locator_pro_dashcam"
        if implementation_n in locator_aliases or implementation_n in dashcam_impl_aliases or "locator" in implementation_n or not implementation_n:
            implementation_n = "locator"

    supported = {
        ("lite", "locator"): "LOCATOR Lite",
        ("lite", "locator + dashcam"): "LOCATOR Lite",
        ("lite", "rental"): "LOCATOR Lite Rental",
        ("lite rental", "rental"): "LOCATOR Lite Rental",
        ("pro", "locator"): "LOCATOR Pro",
        ("pro", "locator + dashcam"): "LOCATOR Pro + DASHCAM",
        ("pro", "rental"): "LOCATOR Pro Rental",
        ("pro rental", "rental"): "LOCATOR Pro Rental",
        ("asateel", "locator"): "ASATEEL",
        ("asateel", ""): "ASATEEL",
        ("asateel", "asateel"): "ASATEEL",
        ("locator_pro_dashcam", "locator"): "LOCATOR Pro + DASHCAM",
        ("locator_pro_dashcam", "locator + dashcam"): "LOCATOR Pro + DASHCAM",
        ("locator_pro_dashcam", "dashcam"): "LOCATOR Pro + DASHCAM",
        ("locator_pro_dashcam", ""): "LOCATOR Pro + DASHCAM",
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
