# 18 How to Add a New Field

## Step-by-Step Procedure: Adding a New Field (e.g. `Sales Region`)

This guide outlines the exact checklist required to add a new dynamic field to the proposal automation pipeline.

---

### Step 1: Update Input Parser Aliases ([`app/parser.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/parser.py))
Add the field and its recognized text aliases to `FIELD_ALIASES`:

```python
# In app/parser.py
FIELD_ALIASES: dict[str, list[str]] = {
    ...
    "sales_region": [
        "sales region", "region code", "sales territory",
        "Sales Region", "Sales Territory"
    ],
}
```

---

### Step 2: Update Data Model Schemas ([`app/models.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/models.py))
Add the field to `CustomerInfo` or `ProposalData`:

```python
# In app/models.py
class CustomerInfo(BaseModel):
    name: str = ""
    region: str = ""
    sales_region: str = ""  # New field
    ...
```

Add getter/setter helper property to `ProposalData` if required:
```python
@property
def sales_region(self) -> str:
    return self.customer.sales_region

@sales_region.setter
def sales_region(self, value: str) -> None:
    self.customer.sales_region = value
```

---

### Step 3: Extract Field in Parser ([`app/parser.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/parser.py))
Update `parse_quotation()` to pull the parsed block and pass it into `CustomerInfo`:

```python
sales_region = fields.get("sales_region", "")
...
customer=CustomerInfo(
    name=customer_name,
    region=region,
    sales_region=sales_region,
    ...
)
```

---

### Step 4: Map Field to OpenXML Renderer ([`app/templates/locator_lite.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/templates/locator_lite.py))
Locate target paragraph XPath in `_update_document_xml()` and set text:

```python
elif text.startswith("Sales Region:"):
    _set_paragraph_text(p, f"Sales Region: {proposal.sales_region}")
```

---

### Step 5: Add Pytest Unit Tests ([`tests/test_parser.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/tests/test_parser.py))
Add test assertion verifying that input containing `Sales Region : Middle East` parses correctly into `proposal.sales_region == "Middle East"`.

```python
def test_sales_region_parsing():
    raw = "*category* : lite\nClient name : TEST CORP\nSales Region : Middle East\nImplementation Type : locator"
    proposal = parse_quotation(raw)
    assert proposal.sales_region == "Middle East"
```

---

### Step 6: Verify End-to-End Test Suite
Run pytest to verify zero regression:
```bash
.venv\Scripts\python.exe -m pytest
```
