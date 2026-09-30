# 19 How to Add a New Template

## Step-by-Step Procedure: Adding a New Template (e.g. `LOCATOR Pro`)

This document provides an A-Z checklist for activating a new master template in the proposal automation engine.

---

### Step 1: Deposit Canonical Template Files
1. Copy approved master `.docx` file into `templates/masters/` (e.g., `LOCATOR Pro (2) (1).docx`).
2. Copy approved raw `.docx` file into `templates/raw/`.
3. Copy approved reference `.pdf` file into `templates/reference/` (e.g., `LOCATOR Pro (2) (1).pdf`).

---

### Step 2: Register Template Mapping ([`config/templates.json`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/config/templates.json))
Add entry to `config/templates.json`:

```json
"LOCATOR Pro": {
  "docx": "templates/masters/LOCATOR Pro (2) (1).docx",
  "reference_pdf": "templates/reference/LOCATOR Pro (2) (1).pdf"
}
```

---

### Step 3: Update Template Selector Rules ([`app/template_selector.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/template_selector.py))
Register the `(category, implementation_type)` tuple trigger:

```python
supported = {
    ...
    ("pro", "locator"): "LOCATOR Pro",
}
```

---

### Step 4: Create Template XML Render Module ([`app/templates/locator_pro.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/templates/locator_pro.py))
1. Create `app/templates/locator_pro.py` implementing `generate(proposal, template_path, output_path)`.
2. Inspect target paragraph XML nodes inside `LOCATOR Pro` master template.
3. Map cover fields, quotation table cloning, and section isolation.

---

### Step 5: Wire Engine Dispatcher ([`app/document_engine.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/document_engine.py))

```python
if template_key == "LOCATOR Pro":
    from .templates.locator_pro import generate as generate_pro
    return generate_pro(proposal, template_path, output_path)
```

---

### Step 6: Add Pytest Integration Tests
Add test case in `tests/test_generation.py` generating a proposal for `category="pro"`, `implementation_type="locator"`. Validate output existence and PDF conversion.
