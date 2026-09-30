# 09 Template Selection

## 1. Template Resolution Rules

Template selection is managed by [`app/template_selector.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/template_selector.py).

```python
def select_template(category: str, implementation_type: str) -> tuple[str, Path]:
    category_n = normalize(category)
    implementation_n = normalize(implementation_type)

    if category_n == "lite":
        if implementation_n in {"locator", "space", "purchased", "standard", "standard locator", ""}:
            implementation_n = "locator"

    supported = {
        ("lite", "locator"): "LOCATOR Lite",
        ("lite", "rental"): "LOCATOR Lite Rental",
        ("pro", "locator"): "LOCATOR Pro",
        ("pro", "rental"): "LOCATOR Pro Rental",
        ("asateel", "locator"): "ASATEEL",
        ("asateel", ""): "ASATEEL",
        ("asateel", "asateel"): "ASATEEL",
    }
```

---

## 2. Active Templates Mapping Table

Template mappings are stored in [`config/templates.json`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/config/templates.json):

| Internal Key | Master DOCX Relative Path | Reference PDF Relative Path | Triggers | Supported Fields | Status |
| --- | --- | --- | --- | --- | --- |
| `LOCATOR Lite` | `templates/masters/LOCATOR Lite - Copy (1).docx` | `templates/reference/LOCATOR Lite - Copy (1).pdf` | `category=lite`, `impl=locator` | All cover fields, table items, renewal, notes | **ACTIVE (Phase 1)** |
| `LOCATOR Lite Rental` | `templates/masters/LOCATOR Lite - Rental.docx` | `templates/reference/LOCATOR Lite - Rental.pdf` | `category=lite`, `impl=rental` | Same as Lite | Configuration ready / Engine postponed |
| `LOCATOR Pro` | `templates/masters/LOCATOR Pro (2) (1).docx` | `templates/reference/LOCATOR Pro (2) (1).pdf` | `category=pro`, `impl=locator` | Same as Lite + Pro specs | Configuration ready / Engine postponed |
| `LOCATOR Pro Rental` | `templates/masters/LOCATOR Pro - Rental.docx` | `templates/reference/LOCATOR Pro - Rental.pdf` | `category=pro`, `impl=rental` | Same as Lite + Pro specs | Configuration ready / Engine postponed |
| `ASATEEL` | `templates/masters/ASATEEL (1) (1).docx` | `templates/reference/ASATEEL (1) (1).pdf` | `category=asateel` | Same as Lite + Asateel specs | Configuration ready / Engine postponed |

---

## 3. Template Directory Roles

- **`templates/raw/`**: Holds untouched original incoming company templates.
- **`templates/masters/`**: Holds production master templates used at runtime. **Treat as immutable source of truth!**
- **`templates/reference/`**: Holds canonical reference PDFs used for visual compliance audits and final page asset generation.
