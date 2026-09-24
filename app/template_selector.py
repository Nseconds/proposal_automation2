from __future__ import annotations

from pathlib import Path

from .config import ROOT, TEMPLATE_MAP


def normalize(value: str) -> str:
    return " ".join((value or "").strip().lower().split())


def select_template(category: str, implementation_type: str) -> tuple[str, Path]:
    category_n = normalize(category)
    implementation_n = normalize(implementation_type)

    # Alias mappings for Phase 1 template selection
    if category_n == "lite":
        if implementation_n in {"locator", "space", "purchased", "standard", "standard locator", ""}:
            implementation_n = "locator"

    supported = {
        ("lite", "locator"): "lite_locator",
    }

    key = (category_n, implementation_n)
    if key not in supported:
        raise ValueError(
            f"No active template is configured for category='{category}' "
            f"and implementation_type='{implementation_type}'. "
            "Phase 1 currently supports category=lite and implementation_type=locator."
        )

    template_key = supported[key]
    path = ROOT / TEMPLATE_MAP[template_key]
    if not path.exists():
        raise FileNotFoundError(f"Template not found: {path}")

    return template_key, path
