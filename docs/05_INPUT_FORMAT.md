# 05 Input Format

## 1. Supported Field Aliases

The input parser ([`app/parser.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/parser.py#L12-L56)) normalizes casing, asterisks, colons, and whitespace to support the following exact aliases:

| Field Name | Supported Aliases | Required / Optional |
| --- | --- | --- |
| `category` | `category`, `cat`, `*category*`, `Category`, `CATEGORY` | Required (e.g., `Category: Lite`) |
| `customer_name` | `client name`, `client`, `customer name`, `customer`, `company name`, `company`, `Client Name`, `Client name`, `Customer Name`, `Customer name` | Required |
| `region` | `region`, `city`, `location`, `emirate`, `Region` | Optional |
| `sales_person` | `sales person`, `salesperson`, `sales rep`, `sales representative`, `sales executive`, `Sales Person`, `Sales person`, `Salesperson` | Optional |
| `lead_source` | `lead source`, `source`, `Lead Source`, `Source` | Optional |
| `implementation_type` | `implementation type`, `implemantation type`, `implementation`, `implemantation`, `impl type`, `type`, `Implementation Type`, `Implemantation Type`, `Implementation` | Required (e.g., `Implementation Type: Locator`) |
| `quantity` | `quantity`, `qty`, `no of vehicles`, `number of vehicles`, `vehicles`, `Quantity`, `Qty`, `QTY` | Optional (Default: `1`) |
| `hardware_price` | `hw`, `hardware`, `hardware price`, `Hw`, `HW`, `Hardware`, `Hardware price` | Optional |
| `subscription_price` | `subs`, `sw`, `subscription`, `subscription price`, `annual subscription`, `Subs`, `SUBS`, `Subs:`, `Sw`, `SW`, `Subscription`, `Subscription price` | Optional |
| `renewal` | `renewal`, `renewal fee`, `renewal cost`, `renewal price`, `renewal pricing`, `Renewal`, `Renewal pricing`, `Renewal Pricing` | Optional |
| `contact_name` | `contact name`, `contact person`, `attn`, `attention`, `Contact Name`, `Contact name` | Optional |
| `contact_number` | `contact number`, `contact phone`, `contact mobile`, `phone`, `mobile`, `number`, `Contact Number`, `Contact number` | Optional |
| `contact_email` | `contact email`, `email`, `e-mail`, `Contact Email`, `Contact email` | Optional |
| `note` | `note`, `notes`, `remarks`, `Note` | Optional |
| `price` | `price`, `prices`, `Price`, `PRICES` | Section Header Marker |

---

## 2. Multiline Handling & Continuation Line Rules

### The Core Parser State Machine
The parser reads the quotation line-by-line:
1. When a line contains a recognized label with a colon (e.g. `Client Name :`), `current_field` is set to `customer_name`.
2. Subsequent non-blank lines that do **not** contain another recognized field label are appended to `current_field` as continuation lines.
3. This guarantees that multi-line customer names (such as company names spanning 2 or 3 lines) remain grouped inside `customer_name` and do not accidentally bleed into subsequent field labels.

### Boundary Safety Validation
Before finalizing parsing, [`_validate_field_boundaries()`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/parser.py#L236-L239) checks that `customer_name` does not contain sub-field keywords like `contact name:`, `region:`, `sales person:`, etc. If a boundary violation occurs, an explicit `ValueError` is thrown.

---

## 3. Canonical Input Example

```text
*Quotation*
Category : Lite
Client Name : XTRA HYGIENIC PAPER MANUFACTURING
SECOND LINE TRADING L.L.C
Region : Abu Dhabi
Sales Person : Ajmal Roshan
Implementation Type : Locator
Quantity : 5
Price :
Hw : 280
Subs : 300
Driver id : 55 aed x 5 nos
Immobilizer : 30 x 01 ( optional )
Special discount : 200 aed
Renewal pricing : 300
Contact Name : Mr. John Doe
Contact Number : +971 50 987 6543
Contact Email : john@xtrahygienic.ae
Note : Standard 1-year warranty included.
```
