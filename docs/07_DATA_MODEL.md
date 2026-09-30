# 07 Data Model

## 1. Data Model Hierarchy

The data model is implemented in [`app/models.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/models.py) using Pydantic `BaseModel`.

```
ProposalData
 ├── customer: CustomerInfo
 ├── items: List[QuotationItem]
 └── renewal: RenewalInfo
```

---

## 2. Field Specifications Table

| Class | Field | Type | Default | Description & Source | Used Where |
| --- | --- | --- | --- | --- | --- |
| `QuotationItem` | `product` | `str` | Required | Catalog product ID (e.g. `hardware`, `subscription`, `driver_id`) | Calculator, Table Renderer |
| `QuotationItem` | `description` | `str` | `""` | Detailed item text (enriched for subscriptions) | Table Renderer |
| `QuotationItem` | `quantity` | `int` | `1` | Quantity count | Calculator, Table Renderer |
| `QuotationItem` | `unit_price` | `float` | `0.0` | Unit price in AED | Calculator, Table Renderer |
| `QuotationItem` | `optional` | `bool` | `False` | Marked optional flag | Calculator (excluded from subtotal) |
| `QuotationItem` | `included` | `bool` | `True` | Inclusion in subtotal math | Calculator |
| `QuotationItem` | `item_type` | `str` | `"product"` | Type: `"product"`, `"subscription"`, `"discount"` | Calculator, Table Renderer |
| `CustomerInfo` | `name` | `str` | `""` | Company / Client Name | Cover P#000, Greeting, Filename |
| `CustomerInfo` | `region` | `str` | `""` | Sales region / emirate | Document engine |
| `CustomerInfo` | `contact_name` | `str` | `""` | Attention / Contact person | Cover P#049/066, Greeting |
| `CustomerInfo` | `contact_number`| `str` | `""` | Phone / Mobile | Metadata verification |
| `CustomerInfo` | `contact_email` | `str` | `""` | Email address | Metadata verification |
| `RenewalInfo` | `amount` | `Optional[float]` | `None` | Year 2+ renewal price | Page 2 Note Paragraph P#119 |
| `RenewalInfo` | `optional` | `bool` | `False` | Optional renewal flag | Page 2 Note Paragraph P#119 |
| `ProposalData` | `category` | `str` | `""` | Proposal category (e.g. `lite`) | Template Selector |
| `ProposalData` | `implementation_type` | `str` | `""` | Implementation (e.g. `locator`) | Template Selector |
| `ProposalData` | `quantity` | `int` | `1` | Overall vehicle quantity | Page 2 Intro text |
| `ProposalData` | `sales_person` | `str` | `""` | Prepared by / Sales rep | Cover P#050/067 |
| `ProposalData` | `reference_no` | `str` | `""` | Ref No (e.g. `CARA_4828/09/2026`) | Cover, Footers, Headers |

---

## 3. Backward Compatibility Convenience Properties

`ProposalData` defines getters and setters for top-level field access:
- `proposal.customer_name` -> `proposal.customer.name`
- `proposal.contact_name` -> `proposal.customer.contact_name`
- `proposal.region` -> `proposal.customer.region`
- `proposal.contact_number` -> `proposal.customer.contact_number`
- `proposal.contact_email` -> `proposal.customer.contact_email`
- `proposal.hardware_price` -> returns `unit_price` of item where `product == "hardware"`
- `proposal.subscription_price` -> returns `unit_price` of item where `product == "subscription"`
