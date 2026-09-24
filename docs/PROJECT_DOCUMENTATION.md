# AI-Powered Proposal Automation System
## Complete A-to-Z Project Documentation

**Document Type:** Master Product + Functional + Technical Specification  
**Version:** 1.0  
**Current Phase:** Phase 1 Foundation  
**Primary UI:** Gradio  
**Primary Output:** DOCX + PDF  
**Database:** None in Phase 1  
**External AI API:** None in Phase 1  
**Primary Source of Truth:** Existing approved Word proposal templates

---

# 1. Executive Summary

The AI-Powered Proposal Automation System is an internal application designed to automate the company's existing proposal-preparation workflow.

Employees currently receive a structured quotation message, identify the correct proposal type, open an existing Word document, manually edit customer information, quantity, prices, additional quotation items, renewal values, and totals, then save and export the final proposal.

The system will automate that exact workflow while preserving the existing company proposal design.

The project is **not** intended to generate an entirely new proposal design from AI. Existing Word documents remain the primary visual and business-content templates. The application changes only the dynamic information required for the specific quotation.

### Core principle

```text
Quotation Input
      ↓
Parse quotation
      ↓
Identify category + implementation type
      ↓
Select existing Word template
      ↓
Copy template
      ↓
Update dynamic fields
      ↓
Add/remove quotation rows when required
      ↓
Calculate totals
      ↓
Update renewal note
      ↓
Generate DOCX
      ↓
Generate PDF
      ↓
Validate
      ↓
Final Proposal
```

---

# 2. Business Problem

The existing workflow is repetitive and sensitive to manual mistakes.

Typical manual activities include:

- finding the correct Word file;
- changing customer name;
- changing contact person;
- changing salesperson / Prepared By;
- changing quantity;
- updating hardware price;
- updating annual subscription price;
- adding extra quotation rows;
- handling optional items;
- applying discounts;
- updating second-year renewal information;
- calculating subtotal;
- calculating 5% VAT;
- calculating the final amount;
- correcting layout when customer names or descriptions are longer;
- saving the final proposal;
- creating the PDF.

The project removes repetitive editing while keeping the company's approved document structure.

---

# 3. Project Objectives

## 3.1 Primary Objective

Allow an employee to paste the existing quotation message into a small local web interface and generate a proposal using the appropriate existing Word template.

## 3.2 Secondary Objectives

The system should:

1. preserve the existing proposal design;
2. use deterministic calculations;
3. support dynamic extra quotation rows;
4. support optional items;
5. support discounts;
6. support renewal amounts separately from first-year subscription prices;
7. support different proposal templates;
8. generate editable DOCX output;
9. generate PDF output;
10. minimize employee input changes;
11. provide validation before final output;
12. remain simple enough to maintain without a database in the first phase.

---

# 4. Non-Goals and Explicit Boundaries

The following are intentionally **not** part of Phase 1:

- SQL database;
- PostgreSQL/MySQL/SQLite persistence;
- customer CRM;
- price database;
- authentication and user management;
- cloud deployment;
- large enterprise dashboard;
- automatic reference-number sequence management;
- external LLM/AI API integration;
- Dashcam image insertion automation;
- automated customer-history management.

These can be considered after the foundation is stable.

---

# 5. Existing Source Documents

The project uses existing proposal documents as templates. The supplied project materials include variants such as:

- `LOCATOR Lite.docx`
- `LOCATOR Lite - Rental.docx`
- `LOCATOR Pro FORMAT.docx`
- `LOCATOR Pro - Rental.docx`
- `LOCATOR Pro LSS.docx`
- `LOCATOR Pro + DASHCAM.docx`
- `ASATEEL + LOCATOR Lite WORD.docx`
- standalone Dashcam proposal examples.

The documents are not identical. For example, the Pro LLS quotation includes an additional liquid-level fuel sensor row, while Dashcam proposals contain Dashcam-specific items and notes. The ASATEEL proposal also has its own hardware and renewal structure.

This is why the system uses **one reusable core engine plus template-specific adapters**, rather than one universal Word layout.

---

# 6. Existing Manual Workflow

Current workflow:

```text
Receive quotation
      ↓
Read category
      ↓
Read implementation type
      ↓
Find matching Word document
      ↓
Open document
      ↓
Edit customer details
      ↓
Edit contact person
      ↓
Edit salesperson / Prepared By
      ↓
Edit quantity
      ↓
Edit prices
      ↓
Add extra rows if provided
      ↓
Edit renewal
      ↓
Calculate totals
      ↓
Fix formatting if necessary
      ↓
Save DOCX
      ↓
Export PDF
```

The new system should automate this same process instead of forcing employees to learn a completely different proposal workflow.

---

# 7. Input Format

The employee's existing quotation format must remain unchanged.

Example:

```text
*Quotation*

*category* : lite

Client name : najd steel

Region : Dubai

Sales Person : ajmal

Lead Source : company ( existing client)

Implementation Type : dash cam

Quantity : 1

Price :
Dash cam : 850 aed
Data card 512 gb : 280 aed
Cloud subscription: 150 x 1 ( optional )
Installation : 250 aed

Renewal:
150 ( optional )

Contact Name : Mr. Noufal
Contact Number : +971 50 885 9529
Contact Email :

Note :
Ols share
```

The system should accept the exact text and should not force a second input format.

---

# 8. Input Field Mapping

| Incoming Field | Meaning | Proposal Usage |
|---|---|---|
| `category` | Product/proposal category | Template selection |
| `Client name` | Customer name | `To` |
| `Region` | Customer region | Only where required |
| `Sales Person` | Proposal preparer | `Prepared By` |
| `Lead Source` | Lead metadata | Usually not shown |
| `Implementation Type` | Implementation/proposal variant | Template and row logic |
| `Quantity` | Number of units | Quantity calculation |
| `Price` | One or more quotation items | Quotation table |
| `Renewal` | Later-year charge | Renewal note |
| `Contact Name` | Customer contact | `Attn` |
| `Contact Number` | Contact metadata | Not needed in Phase 1 document |
| `Contact Email` | Contact metadata | Not needed in Phase 1 document |
| `Note` | User note | Separate configurable field |

### Fixed mappings

```text
Client name
    ↓
To

Contact Name
    ↓
Attn

Sales Person
    ↓
Prepared By
```

---

# 9. Important Pricing Terminology

## 9.1 Hardware

`Hw` means hardware unit price.

Example:

```text
Hw : 270
Quantity : 10
```

Result:

```text
270 × 10 = AED 2,700
```

## 9.2 Subscription

`Subs` means the **Annual Subscription** price.

Internally use the field name:

```text
subscription_unit_price
```

Do not call this `software_price` internally.

## 9.3 Renewal

`Renewal` is separate from `Subs`.

Example:

```text
Subs : 330

Renewal:
330
```

means:

- first-year annual subscription = AED 330 per vehicle;
- second-year onwards renewal = AED 330 per vehicle per year.

---

# 10. Proposal Reference Number

Current examples use formats such as:

```text
XHPM_4824/09/2026
```

For the present implementation:

- do not create a serial-number database;
- do not build automatic sequence management around the `48` portion;
- treat the `24` portion as the day/date component;
- make day, month and year dynamic;
- isolate reference-number generation in one function so the logic can be upgraded later.

Phase 1 therefore focuses on document generation rather than reference-number sequence management.

---

# 11. Template Strategy

The system must use the existing Word documents.

## 11.1 Raw templates

Original documents are placed in:

```text
templates/raw/
```

They must never be modified by the application.

## 11.2 Master templates

Working copies are created in:

```text
templates/masters/
```

These become automation-ready templates.

## 11.3 Generated proposals

Final files go to:

```text
generated/
```

---

# 12. Template Selection

Template selection is rule-based.

Example:

```text
category = lite
implementation_type = locator
        ↓
LOCATOR Lite.docx
```

Future mappings may include:

```text
lite + rental
→ LOCATOR Lite - Rental.docx

pro + locator
→ LOCATOR Pro FORMAT.docx

pro + rental
→ LOCATOR Pro - Rental.docx

pro + lls
→ LOCATOR Pro LSS.docx

lite + asateel
→ ASATEEL + LOCATOR Lite WORD.docx

Dashcam
→ Dashcam proposal template
```

The system should never let the LLM invent Word filenames.

---

# 13. Phase 1 Template Scope

Phase 1 implements only:

```text
category = lite
implementation type = locator
```

using:

```text
LOCATOR Lite.docx
```

The first successful output should be generated from this one template before additional variants are added.

---

# 14. LOCATOR Lite Dynamic Areas

The first document adapter should update:

### Cover

- Reference No
- Date
- To
- Attn
- Prepared By

### Greeting

- Contact name

### Introductory paragraph

- Customer name
- Quantity

### Quotation table

- quantity
- hardware unit price
- hardware total
- subscription unit price
- subscription total
- extra rows
- discount rows
- optional rows
- subtotal
- VAT
- total

### Renewal note

- renewal amount

Static sections such as software specifications, hardware specifications, terms and conditions, benefits and acceptance should remain unchanged unless a later phase introduces configurable changes.

---

# 15. Static vs Dynamic Content

## Static Content

Keep unchanged:

- company logo;
- branding;
- proposal design;
- headers and footers;
- approved specification text;
- approved terms;
- benefit sections;
- acceptance/signature section;
- static wording in the selected template.

## Dynamic Content

Change only what the quotation requires:

- reference/date fields;
- customer;
- contact name;
- Prepared By;
- quantity;
- quotation products;
- unit prices;
- totals;
- renewal value;
- optional item state;
- extra rows.

---

# 16. Dynamic Extra Rows

The quotation table must not be hard-coded to exactly two rows.

The base Lite proposal has hardware and annual subscription items, but the input can add extra rows.

Examples:

- Driver Identification;
- Immobilizer;
- LLS / Fuel Sensor;
- Dashcam;
- Data Card;
- Cloud Subscription;
- Installation;
- Special Discount;
- future configured products.

Example input:

```text
Hw : 270
Subs : 330

Driver id : 55 aed x 10 nos
Immobilizer : 30 x 01 ( optional )
Special discount : 300 aed
```

The resulting quotation table becomes:

```text
1. GPS Tracking Device
2. Annual Subscription
3. Driver Identification
4. Immobilizer
5. Special Discount
```

No separate template is required for this combination.

---

# 17. Quotation Item Model

Every quotation row should be represented internally as an item.

Conceptual fields:

```text
product

description

quantity

unit_price

optional

included

item_type

image
```

Example:

```text
product = Immobilizer
description = Immobilizer
quantity = 1
unit_price = 30
optional = true
included = false
item_type = product
image = null
```

Special discount:

```text
product = Special Discount
description = (-) Special Discount
quantity = 1
unit_price = 300
optional = false
included = true
item_type = discount
image = null
```

---

# 18. Optional Item Logic

Optional status is a business attribute, not a description-only decoration.

Example:

```text
Cloud subscription: 150 x 1 ( optional )
```

Internally:

```text
product = Cloud Subscription
quantity = 1
unit_price = 150
optional = true
```

Optional does not mean free.

It means the proposal must understand that the item can be included or excluded.

The system should therefore maintain an `included` state.

```text
optional = true
included = true
```

means it participates in the total.

```text
optional = true
included = false
```

means it is shown but not charged.

If the input does not specify the commercial selection, the UI should make the status visible instead of silently guessing.

---

# 19. Special Discount Logic

A discount is a dedicated item type:

```text
item_type = discount
```

The calculation engine should keep discount handling separate from normal product calculation.

Phase 1 default behavior:

```text
Discount = deduction from subtotal
```

The rule should be isolated so the business behavior can be changed later.

---

# 20. Calculation Engine

The calculation engine must be independent from Word generation.

### Line total

For a normal included item:

```text
line_total = quantity × unit_price
```

### Subtotal

```text
subtotal = sum(included line totals) - discount
```

### VAT

```text
VAT = subtotal × 0.05
```

### Final total

```text
total = subtotal + VAT
```

All monetary values must be rounded to two decimal places.

---

# 21. Example: Lite Proposal

Input:

```text
Quantity = 2
HW = 270
Subs = 320
Renewal = 320
```

Calculation:

```text
Hardware = 270 × 2 = 540
Subscription = 320 × 2 = 640
Subtotal = 1180
VAT = 59
Total = 1239
```

The generated renewal note uses AED 320 for second year onward.

---

# 22. Example: Extra Rows

Input:

```text
Quantity = 10
HW = 270
Subs = 330
Driver ID = 55 × 10
Immobilizer = 30 × 1 optional
Special Discount = 300
```

The system should create the appropriate quotation rows dynamically.

Important: the system must not create another Word template for this combination.

---

# 23. Renewal Engine

Renewal is independent from first-year subscription.

Input:

```text
Subs: 300
Renewal: 300
```

means:

```text
First-year annual subscription = AED 300
Second-year onward = AED 300
```

Input:

```text
Subs: 330
Renewal: 300
```

means:

```text
First-year annual subscription = AED 330
Second-year onward = AED 300
```

The renewal note must use the renewal value, not the first-year subscription value.

---

# 24. Product Descriptions

Product descriptions should come from approved configuration or the selected template, not be invented by an LLM.

For example, the Dashcam proposal uses approved wording for the Dashcam, 512 GB storage card, cloud/platform subscription and installation rows.

The same concept will later apply to Driver ID, LLS, Immobilizer and other products.

---

# 25. Dashcam Image — Explicitly Deferred

A Dashcam proposal may contain a product image embedded in the description area.

This is a special case.

Phase 1 does **not** implement automatic image replacement.

The internal model may reserve:

```text
image = Optional[str]
```

but actual image insertion will be implemented later.

Future behavior:

```text
Dashcam product
      ↓
Configured image
      ↓
Insert into Dashcam description cell
```

No generic image system is required in Phase 1.

---

# 26. Parsing Strategy

Phase 1 uses deterministic parsing because the quotation format is already structured.

The parser should:

1. identify field names;
2. normalize whitespace;
3. detect the Price section;
4. detect Renewal;
5. detect optional markers;
6. parse quantities embedded in product lines;
7. normalize known product aliases;
8. return structured data.

Example aliases:

```text
Dash cam
DashCam
DASHCAM
→ Dashcam
```

```text
Subs
Subscription
Annual Subscription
→ subscription
```

---

# 27. Future AI Layer

AI is a future parsing enhancement, not the foundation of the document engine.

Future architecture:

```text
Raw Quotation
      ↓
LLM Parser
      ↓
Validated ProposalData
      ↓
Deterministic Business Logic
      ↓
Template Adapter
      ↓
DOCX
```

The LLM should not control:

- calculations;
- VAT;
- document filenames;
- approved legal terms;
- final pricing rules;
- reference numbering;
- product specifications.

---

# 28. Gradio Frontend

Phase 1 uses a small local Gradio application.

## Screen layout

### Section A — Quotation Input

Large multiline textbox.

Button:

```text
Analyze
```

### Section B — Extracted Data

Display:

- customer;
- contact;
- salesperson;
- category;
- implementation type;
- quantity.

### Section C — Quotation Items

Display:

- product;
- quantity;
- unit price;
- optional state;
- included state.

### Section D — Calculation

Display:

- subtotal;
- VAT;
- total;
- renewal.

### Section E — Output

Buttons:

```text
Generate DOCX
Generate PDF
```

The UI should remain small and internal. It is not a CRM dashboard.

---

# 29. User Experience

The ideal employee flow is:

```text
1. Paste quotation
2. Click Analyze
3. Review parsed data
4. Click Generate
5. Download DOCX/PDF
```

The application should show clear errors when data is missing or ambiguous.

---

# 30. Error Handling

Examples:

### Missing implementation type

```text
Cannot determine proposal type.
Please verify Implementation Type.
```

### Missing quantity

```text
Quantity is required.
```

### Missing price

```text
Price is missing for [Product].
```

### Unknown product

```text
Product not recognized: [Product]
```

### Missing template

```text
No proposal template configured for:
category = ...
implementation = ...
```

The system must not silently invent missing values.

---

# 31. Document Editing Strategy

The document engine should never create the proposal from scratch.

Process:

```text
Master DOCX
     ↓
Copy
     ↓
Working DOCX
     ↓
Modify working copy
     ↓
Save generated DOCX
```

The original template remains untouched.

---

# 32. Template Inspection

Before writing modification logic, the system must inspect the actual DOCX structure.

Inspect:

- paragraphs;
- tables;
- rows;
- cells;
- runs;
- headers;
- footers;
- embedded images.

Do not guess locations based only on visible text.

Use a test utility such as:

```text
tests/inspect_template.py
```

This is the first technical step before modifying LOCATOR Lite.

---

# 33. Document Engine Architecture

Recommended functions:

```text
copy_template()
update_cover()
update_customer()
update_greeting()
update_intro()
update_quote_table()
update_totals()
update_renewal_note()
save_document()
```

Keep each responsibility separate.

---

# 34. Template-Specific Adapter Architecture

Recommended future structure:

```text
app/
└── templates/
    ├── locator_lite.py
    ├── locator_lite_rental.py
    ├── locator_pro.py
    ├── locator_pro_rental.py
    ├── locator_pro_lls.py
    ├── asateel_lite.py
    └── dashcam.py
```

Phase 1 only:

```text
locator_lite.py
```

This prevents one giant document-editing function from becoming unmaintainable.

---

# 35. Project Structure

Recommended project structure:

```text
proposal-automation/
│
├── app/
│   ├── main.py
│   ├── models.py
│   ├── parser.py
│   ├── calculator.py
│   ├── template_selector.py
│   ├── document_engine.py
│   ├── reference_number.py
│   ├── config.py
│   │
│   └── templates/
│       └── locator_lite.py
│
├── templates/
│   ├── raw/
│   │   ├── LOCATOR Lite.docx
│   │   ├── LOCATOR Lite - Rental.docx
│   │   ├── LOCATOR Pro FORMAT.docx
│   │   ├── LOCATOR Pro - Rental.docx
│   │   ├── LOCATOR Pro LSS.docx
│   │   ├── LOCATOR Pro + DASHCAM.docx
│   │   └── ASATEEL + LOCATOR Lite WORD.docx
│   │
│   └── masters/
│       └── LOCATOR Lite.docx
│
├── config/
│   ├── templates.json
│   └── products.json
│
├── assets/
│   ├── products/
│   └── company/
│
├── generated/
│
├── tests/
│   └── inspect_template.py
│
├── requirements.txt
└── README.md
```

---

# 36. Technology Stack

## Phase 1

- Python
- Gradio
- Pydantic
- python-docx
- docxtpl where useful
- Pillow for future image processing
- LibreOffice/headless DOCX-to-PDF conversion

## Deliberately excluded

- SQL database;
- React frontend;
- external LLM API;
- cloud deployment;
- authentication framework.

---

# 37. Why Gradio

Gradio is appropriate for the first version because the application is a small internal tool with one primary action: generate a proposal from pasted quotation text.

It provides enough UI capability for:

- multiline input;
- review output;
- buttons;
- calculated values;
- downloadable files.

A more complex frontend can be introduced later if the product grows.

---

# 38. Configuration Files

Instead of a SQL database, use small configuration files.

## templates.json

Contains:

```text
template name
category
implementation type
file path
active state
```

## products.json

Contains:

```text
product name
aliases
description
optional allowed
item type
```

This keeps Phase 1 simple.

---

# 39. Testing Strategy

Testing should be based on actual historical quotation examples.

## Test 001 — Simple Lite

```text
Quantity = 2
HW = 270
Subs = 320
Renewal = 320
```

Expected:

```text
Hardware = 540
Subscription = 640
Subtotal = 1180
VAT = 59
Total = 1239
```

## Test 002 — Extra Rows

```text
Quantity = 10
HW = 270
Subs = 330
Driver ID = 55 × 10
Immobilizer = 30 × 1 optional
Discount = 300
```

Checks dynamic rows, optional status and discount.

## Test 003 — Dashcam

```text
Quantity = 1
Dashcam = 850
Data Card = 280
Cloud = 150 optional
Installation = 250
Renewal = 150 optional
```

The image case is tested later, not Phase 1.

---

# 40. Document Validation

Every generated document must be validated.

## Content validation

```text
Customer name
Contact name
Prepared By
Quantity
Prices
Renewal
```

## Calculation validation

```text
Line totals
Subtotal
VAT
Grand total
Discount
```

## Document validation

```text
Correct template
Correct proposal title
No missing dynamic fields
No stale customer information
```

## Layout validation

```text
No clipping
No overlapping text
No broken table borders
No missing images
No unexpected blank pages
No master template modification
```

---

# 41. DOCX Rendering and PDF QA

A generated DOCX should be rendered to PDF/images and visually inspected.

Recommended pipeline:

```text
Generate DOCX
      ↓
Render to PDF
      ↓
Render PDF pages to images
      ↓
Inspect page layout
      ↓
Fix if required
      ↓
Final DOCX + PDF
```

Visual checking is essential because text extraction alone cannot reliably detect page-layout issues.

---

# 42. Layout and Overflow Handling

Customer names and descriptions may be longer than the text in the original sample template.

The document engine must support:

- paragraph wrapping;
- expanding table cells;
- dynamic row height;
- safe page breaks;
- continuation of longer content;
- preserving headers and footers;
- preventing text clipping.

Do not automatically shrink the entire proposal just to fit one long value.

The layout engine should make minimal changes necessary to preserve the existing design.

---

# 43. Output Files

Generated files go to:

```text
generated/
```

Example:

```text
Najd_Steel_Proposal.docx
Najd_Steel_Proposal.pdf
```

The DOCX remains the editable source.

The PDF is the final sharing format.

---

# 44. File Safety

Never modify:

```text
templates/raw/*
templates/masters/*
```

unless a human intentionally updates the master templates.

Generated documents must always be separate copies.

---

# 45. Security and Reliability Rules

The system should:

- validate parsed values before document generation;
- reject invalid quantities;
- reject malformed prices;
- reject missing mandatory fields;
- never overwrite source files;
- isolate calculation logic from document logic;
- isolate template-specific logic from shared utilities;
- log generation errors clearly.

---

# 46. Phase 1 Development Sequence

Build in this exact order.

## Step 1 — Inspect the project

Confirm folders, installed packages and template files.

## Step 2 — Inspect LOCATOR Lite.docx

Programmatically inspect paragraphs, tables, rows, cells, headers and footers.

## Step 3 — Create LOCATOR Lite master

Copy the raw template into the master area and prepare only the necessary dynamic locations.

## Step 4 — Create data models

Create `ProposalData`, `CustomerInfo`, `QuotationItem`, and `RenewalInfo`.

## Step 5 — Create deterministic parser

Parse the current quotation format.

## Step 6 — Create calculator

Implement line totals, discount, subtotal, VAT and final total.

## Step 7 — Create template selector

Map Lite + Locator to the LOCATOR Lite master.

## Step 8 — Create LOCATOR Lite adapter

Update the document.

## Step 9 — Generate first DOCX

Use a fixed test case.

## Step 10 — Render and inspect

Fix layout until the generated document is visually correct.

## Step 11 — Add extra rows

Support Driver ID, Immobilizer, Special Discount and other dynamic items.

## Step 12 — Add Gradio

Expose the working pipeline through the UI.

## Step 13 — Add PDF generation

Convert and expose the PDF.

## Step 14 — Add remaining templates

Implement additional adapters one at a time.

## Step 15 — Add Dashcam image special case

Only when the general document engine is stable.

## Step 16 — Add AI parsing

Only after deterministic parsing and document generation work reliably.

---

# 47. Phase 1 Success Criteria

Phase 1 is complete only when:

- Gradio starts successfully;
- quotation can be pasted;
- quotation is parsed;
- category is recognized;
- implementation type is recognized;
- LOCATOR Lite is selected for Lite + Locator;
- original template is copied, not overwritten;
- customer is updated;
- contact person is updated;
- salesperson is mapped to Prepared By;
- quantity is updated;
- hardware price is updated;
- subscription price is updated;
- dynamic extra rows work;
- optional items are represented correctly;
- discount rows work;
- subtotal is correct;
- VAT is correct;
- total is correct;
- renewal note is correct;
- reference date is correct;
- DOCX is generated;
- PDF is generated;
- output is visually checked;
- no SQL/database is introduced;
- no external AI API is introduced;
- Dashcam image automation remains deferred.

---

# 48. Phase 2 — Additional Templates

Once LOCATOR Lite is stable, implement additional proposal types one by one.

Recommended order:

1. LOCATOR Lite Rental
2. LOCATOR Pro
3. LOCATOR Pro Rental
4. LOCATOR Pro + LLS
5. ASATEEL + LOCATOR Lite
6. Dashcam

Each template gets its own adapter if the Word structure differs.

---

# 49. Phase 3 — Dashcam Special Case

Dashcam introduces additional complexity because the template may contain product imagery and Dashcam-specific note blocks.

Implement:

- Dashcam product recognition;
- Dashcam description selection;
- image insertion;
- cloud subscription optional handling;
- renewal optional handling;
- Dashcam-specific notes.

This should happen only after generic dynamic quotation rows are working.

---

# 50. Phase 4 — AI Parser

Once deterministic parsing and document generation work, connect an LLM.

The LLM's output must be constrained to the existing internal schema.

Example future flow:

```text
Employee quotation
      ↓
LLM parser
      ↓
Structured ProposalData
      ↓
Validation
      ↓
Calculator
      ↓
Template adapter
      ↓
DOCX/PDF
```

The LLM improves language understanding but does not become the document-generation engine.

---

# 51. Future Expansion

Possible later features:

- database/history;
- customer records;
- pricing history;
- reference-number sequence management;
- user accounts;
- approval workflow;
- proposal search;
- proposal duplication;
- email delivery;
- cloud storage;
- audit reports;
- multiple business units;
- multilingual proposal generation.

These are future capabilities and are not required for the Phase 1 foundation.

---

# 52. Design Decisions Summary

| Decision | Phase 1 Direction |
|---|---|
| Frontend | Gradio |
| Backend | Python |
| Database | None |
| AI API | None |
| Document source | Existing DOCX templates |
| First template | LOCATOR Lite |
| Extra rows | Dynamic |
| Optional items | Supported |
| Discounts | Supported |
| Renewal | Separate from subscription |
| Reference sequence | Not automated |
| Date | Dynamic |
| Dashcam image | Deferred special case |
| Output | DOCX + PDF |
| Calculation | Deterministic Python |
| Validation | Required |

---

# 53. Final Architecture

```text
                 ┌──────────────────────┐
                 │ Employee             │
                 │ Quotation Message    │
                 └──────────┬───────────┘
                            ↓
                 ┌──────────────────────┐
                 │ Gradio Frontend      │
                 └──────────┬───────────┘
                            ↓
                 ┌──────────────────────┐
                 │ Quotation Parser     │
                 └──────────┬───────────┘
                            ↓
                 ┌──────────────────────┐
                 │ ProposalData         │
                 └──────┬───────┬───────┘
                        ↓         ↓
             ┌──────────────┐  ┌──────────────┐
             │ Template     │  │ Calculation  │
             │ Selector     │  │ Engine       │
             └──────┬───────┘  └──────┬───────┘
                    └────────┬────────┘
                             ↓
                  ┌────────────────────┐
                  │ Template Adapter   │
                  │ LOCATOR Lite       │
                  └──────────┬─────────┘
                             ↓
                  ┌────────────────────┐
                  │ DOCX Generator     │
                  └──────────┬─────────┘
                             ↓
                  ┌────────────────────┐
                  │ PDF Generator      │
                  └──────────┬─────────┘
                             ↓
                  ┌────────────────────┐
                  │ Validation / QA    │
                  └──────────┬─────────┘
                             ↓
                       Final Proposal
```

---

# 54. Final Project Definition

**AI-Powered Proposal Automation System** is an internal document-automation application that accepts the company's existing quotation message, identifies the required proposal configuration, selects the correct approved Word template, updates dynamic customer and quotation information, dynamically adds quotation rows when required, handles subscription and renewal values separately, calculates the commercial totals deterministically, and produces a final DOCX/PDF proposal while preserving the existing corporate document design.

The project is intentionally being built in stages.

The first target is not a fully autonomous AI system. The first target is a reliable **template-driven document automation engine** with a simple Gradio frontend. Once that foundation is correct, AI can be added to improve quotation understanding without changing the document-generation architecture.

---

# 55. Immediate Next Step

The immediate next development task is:

```text
Inspect the real LOCATOR Lite.docx structure
        ↓
Identify exact paragraphs/tables/cells/runs
        ↓
Build LOCATOR Lite adapter
        ↓
Generate one test DOCX
        ↓
Render and visually inspect it
```

Do not start the other proposal types until the first LOCATOR Lite document can be generated reliably and visually matches the source template.

---

# 56. Acceptance Statement

The Phase 1 system is considered successful when the employee can paste a real quotation, review the parsed information, click Generate, and receive an accurate proposal based on the existing LOCATOR Lite Word template without manually editing the Word file.

The generated document must preserve the company's approved layout and static content while correctly updating the quotation-specific information.
