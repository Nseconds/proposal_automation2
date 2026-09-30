# 04 Complete Data Flow

## 1. End-to-End Data Lifecycle

This document traces a concrete data sample from initial raw text input through every stage of transformation until final DOCX and PDF delivery.

---

## 2. Step-by-Step Data Transformation Walkthrough

### Stage 1: Raw Input String
The user enters raw plain text:

```text
*Quotation*
*category* : lite
Client name : AL FAZ GOODS WHOLESALERS L.L.C
Region : Dubai
Sales Person : Umarmukthadh N
Implementation Type : locator
Quantity : 2
Price :
Hw : 280
Subs : 290
Renewal:
290
Contact Name : Faisal
Contact Number : 054 500 4797
Contact Email : info@alfaz.ae
```

---

### Stage 2: Parser Block Output ([`app/parser.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/parser.py))
The block parser converts raw lines into a normalized field map and pricing line list:

```python
fields = {
    "category": "lite",
    "customer_name": "AL FAZ GOODS WHOLESALERS L.L.C",
    "region": "Dubai",
    "sales_person": "Umarmukthadh N",
    "implementation_type": "locator",
    "quantity": "2",
    "contact_name": "Faisal",
    "contact_number": "054 500 4797",
    "contact_email": "info@alfaz.ae",
    "renewal": "290"
}
price_lines = [
    "Hw : 280",
    "Subs : 290"
]
```

---

### Stage 3: `ProposalData` Pydantic Model ([`app/models.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/models.py))

```python
ProposalData(
    category="lite",
    implementation_type="locator",
    customer=CustomerInfo(
        name="AL FAZ GOODS WHOLESALERS L.L.C",
        region="Dubai",
        contact_name="Faisal",
        contact_number="054 500 4797",
        contact_email="info@alfaz.ae"
    ),
    sales_person="Umarmukthadh N",
    quantity=2,
    items=[
        QuotationItem(product="hardware", description="GPS Tracking Device...", quantity=2, unit_price=280.0),
        QuotationItem(product="subscription", description="Annual Subscription...\n(AED 24.16/month × 12 months)", quantity=2, unit_price=290.0)
    ],
    renewal=RenewalInfo(amount=290.0, optional=False),
    reference_no="AFGWL_4830/09/2026"
)
```

---

### Stage 4: Calculation Engine ([`app/calculator.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/calculator.py))

```python
CalculationResult(
    subtotal=1140.0,   # (2 * 280) + (2 * 290) = 560 + 580 = 1140.00
    vat=57.0,          # round(1140 * 0.05, 2) = 57.00
    total=1197.0       # 1140 + 57 = 1197.00
)
```

---

### Stage 5: OpenXML Field Injections ([`app/templates/locator_lite.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/templates/locator_lite.py))

| Target Location | Input Field | Raw Value | Injected XML Text / Node |
| --- | --- | --- | --- |
| Cover Page (Choice P#046 / Fallback P#063) | `reference_no` | `AFGWL_4830/09/2026` | `AFGWL_4830/09/2026` |
| Cover Page Customer Field (P#000) | `customer_name` | `AL FAZ GOODS WHOLESALERS L.L.C` | Split across runs with `<w:br/>` wrapped at <= 20 chars |
| Cover Page Contact Field | `contact_name` | `Faisal` | `Faisal` |
| Cover Page Prepared By Field | `sales_person` | `Umarmukthadh N` | `Umarmukthadh N` |
| Page 2 Greeting | `contact_name` | `Faisal` | `Dear Faisal,` |
| Page 2 Intro | `customer_name`, `quantity` | `AL FAZ...`, `2` | `M/S AL FAZ GOODS WHOLESALERS L.L.C`, `02 vehicles` |
| Quotation Table Row 1 (Col 2, 3, 4) | `hardware` | `qty=2, price=280` | `02`, `280.00`, `560.00` |
| Quotation Table Row 2 (Col 2, 3, 4) | `subscription` | `qty=2, price=290` | `02`, `290.00`, `580.00` |
| Quotation Table Subtotal | `subtotal` | `1140.0` | `1,140.00` |
| Quotation Table VAT | `vat` | `57.0` | `57.00` |
| Quotation Table Total | `total` | `1197.0` | `1,197.00` |
| Footers & Page Headers | `reference_no` | `AFGWL_4830/09/2026` | `Ref No. AFGWL_4830/09/2026` |
