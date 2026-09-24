from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
TEMPLATES_DIR = ROOT / "templates"
GENERATED_DIR = ROOT / "generated"

GENERATED_DIR.mkdir(parents=True, exist_ok=True)


def load_json(filename: str) -> dict[str, Any]:
    path = CONFIG_DIR / filename
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


SETTINGS = load_json("settings.json")
TEMPLATE_MAP = load_json("templates.json")
PRODUCTS = load_json("products.json")

VAT_RATE = float(SETTINGS.get("vat_rate", 0.05))
REFERENCE_FIXED_SERIAL = str(SETTINGS.get("reference_fixed_serial", "48"))
REFERENCE_SEPARATOR = str(SETTINGS.get("reference_separator", "_"))
REFERENCE_DATE_SEPARATOR = str(SETTINGS.get("reference_date_separator", "/"))
