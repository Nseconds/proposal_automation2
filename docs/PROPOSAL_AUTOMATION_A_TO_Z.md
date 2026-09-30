# PROPOSAL AUTOMATION SYSTEM — A TO Z COMPLETE ENGINEERING DOCUMENTATION

```
===================================================================================
                       DOCUMENT VERSION: 2.0.0 (STABLE)
            PROJECT: PROPOSAL AUTOMATION SYSTEM (LOCATOR LITE EDITION)
===================================================================================
```

---

## TABLE OF CONTENTS
1. [System Overview & Core Purpose](#1-system-overview--core-purpose)
2. [Architecture & Component Diagram](#2-architecture--component-diagram)
3. [Project Directory & File Structure](#3-project-directory--file-structure)
4. [Complete Data Flow & Transformation Lifecycle](#4-complete-data-flow--transformation-lifecycle)
5. [Quotation Input Format & Alias Catalog](#5-quotation-input-format--alias-catalog)
6. [Input Parser Implementation](#6-input-parser-implementation)
7. [Pydantic Data Model Specifications](#7-pydantic-data-model-specifications)
8. [Pricing & Financial Engine](#8-pricing--financial-engine)
9. [Template Selection & Active Catalog](#9-template-selection--active-catalog)
10. [OpenXML Package Architecture & Manipulation Rationale](#10-openxml-package-architecture--manipulation-rationale)
11. [Cover Page Mechanics & Text Box Insets](#11-cover-page-mechanics--text-box-insets)
12. [Quotation Table Dynamic Row Engine](#12-quotation-table-dynamic-row-engine)
13. [4-Section OpenXML Isolation & Page Geometry](#13-4-section-openxml-isolation--page-geometry)
14. [Dual PDF Conversion & Assembly Pipeline](#14-dual-pdf-conversion--assembly-pipeline)
15. [5-Tier Validation & Pytest Suite](#15-5-tier-validation--pytest-suite)
16. [Step-by-Step Visual Debugging Guide](#16-step-by-step-visual-debugging-guide)
17. [Template Audit Procedure](#17-template-audit-procedure)
18. [Procedure: How to Add a New Field](#18-procedure-how-to-add-a-new-field)
19. [Procedure: How to Add a New Template](#19-procedure-how-to-add-a-new-template)
20. [Procedure: How to Change Pricing Rules](#20-procedure-how-to-change-pricing-rules)
21. [Procedure: How to Change Layout Safely](#21-procedure-how-to-change-layout-safely)
22. [Troubleshooting Matrix](#22-troubleshooting-matrix)
23. [Known Layout Rules & Rendering Differences](#23-known-layout-rules--rendering-differences)
24. [Chronological Change History of Major Bug Fixes](#24-chronological-change-history-of-major-bug-fixes)
25. [Developer Handover & Modification Map](#25-developer-handover--modification-map)
26. [Golden Rules for Future Developers](#26-golden-rules-for-future-developers)
27. [Simple Plain-English System Explanation](#27-simple-plain-english-system-explanation)
28. [Canonical Code Snippets](#28-canonical-code-snippets)

---

## 1. System Overview & Core Purpose

The **Proposal Automation System** converts unstructured user quotation messages into pixel-perfect, professionally formatted Microsoft Word (`.docx`) and Adobe PDF (`.pdf`) documents based on approved corporate templates.

```
+-----------------------------------------------------------------------+
|                 CORE PRINCIPLE: APPROVED TEMPLATE = SOURCE OF TRUTH    |
+-----------------------------------------------------------------------+
| The system modifies ONLY dynamic text and table values inside OpenXML |
| package parts. It NEVER rebuilds the document from scratch or distorts|
| approved static layout geometry.                                      |
+-----------------------------------------------------------------------+
```

---

## 2. Architecture & Component Diagram

```mermaid
flowchart TD
    SubGraph1[User Interface Layer]
    UI[Gradio Web App: app/main.py] --> Parser[App Parser: app/parser.py]

    SubGraph2[Data & Calculation Layer]
    Parser --> Model[ProposalData Schema: app/models.py]
    Model --> Calc[Pricing Engine: app/calculator.py]
    Model --> Selector[Template Selector: app/template_selector.py]

    SubGraph3[OpenXML Render Engine]
    Selector --> Master[Master DOCX: templates/masters/...]
    Calc --> Render[Template Engine: app/templates/locator_lite.py]
    Master --> Render
    Render --> SectionIso[Section Isolation: app/section_isolation.py]

    SubGraph4[PDF & Output Layer]
    SectionIso --> DocxOut[Generated DOCX: generated/...]
    DocxOut --> PdfEng[PDF Converter: app/pdf_engine.py]
    PdfEng --> Assembler[PDF Page Assembler: app/pdf_page_assembler.py]
    Assembler --> Validator[Validator: app/validator.py]
    Validator --> FinalPDF[Final PDF & DOCX Deliverable]
```

---

## 3. Project Directory & File Structure

```
proposal-automation-working/
├── app/                        # Main Application Package
│   ├── calculator.py           # Financial calculation engine (Subtotal, VAT, Total)
│   ├── config.py               # Global path resolution & configuration loader
│   ├── document_engine.py      # Entry point for template rendering & DOCX generation
│   ├── formatter.py            # Currency & monthly subscription formatting
│   ├── main.py                 # Gradio Web UI implementation & state management
│   ├── models.py               # Pydantic data models (ProposalData, CustomerInfo, etc.)
│   ├── parser.py               # Quotation input parser & block state machine
│   ├── pdf_engine.py           # PDF conversion bridge (Word COM + LibreOffice)
│   ├── pdf_page_assembler.py   # PDF final page assembly & PyMuPDF asset injection
│   ├── reference_number.py     # Reference number generator (e.g., CARA_4828/09/2026)
│   ├── section_isolation.py    # 4-Section OpenXML pagination & margin controller
│   ├── template_selector.py    # Rule-based template resolution engine
│   ├── templates/
│   │   └── locator_lite.py     # XML manipulator for LOCATOR Lite template
│   └── validator.py            # Proposal & generated document validation rules
├── assets/                     # Static Image & PDF Assets
│   └── company/
│       ├── our_clientele_clean_locator_lite.pdf
│       └── our_clientele_fixed.pdf
├── config/                     # System Configuration JSON Files
│   ├── products.json           # Product aliases, descriptions & item types
│   ├── settings.json           # Global settings (VAT rate, ref formatting)
│   └── templates.json          # Template key to master file paths mapping
├── docs/                       # Comprehensive Engineering Documentation Suite
├── generated/                  # Output directory for generated .docx and .pdf files
├── templates/                  # Document Template Repositories
│   ├── masters/                # Approved IMMUTABLE production master templates
│   ├── raw/                    # Original unedited master templates
│   └── reference/              # Canonical reference PDFs for visual verification
└── tests/                      # Pytest Test Suite (28 passed tests)
```

---

## 4. Complete Data Flow & Transformation Lifecycle

```
Input Raw Text:
  "Client Name : AL FAZ GOODS WHOLESALERS L.L.C"
         ↓
Parser Output (app/parser.py):
  fields["customer_name"] = "AL FAZ GOODS WHOLESALERS L.L.C"
         ↓
Pydantic Model (app/models.py):
  ProposalData.customer.name = "AL FAZ GOODS WHOLESALERS L.L.C"
         ↓
Calculator Engine (app/calculator.py):
  subtotal = 1140.0, vat = 57.0, total = 1197.0
         ↓
OpenXML Target Injections (app/templates/locator_lite.py):
  Cover P#000: Wrapped into <= 20 char runs with <w:br/>
  Quotation Table Row 1: Hardware Qty 02, Price 280.00, Total 560.00
  Quotation Table Row 2: Subscription Qty 02, Price 290.00, Total 580.00
  Subtotal Cell: "1,140.00" | VAT Cell: "57.00" | Total Cell: "1,197.00"
         ↓
Section Isolation (app/section_isolation.py):
  Cover: top=1440 | Body: top=2960 | Benefits: top=2019 | Tail: top=2960
         ↓
PDF Assembly (app/pdf_page_assembler.py):
  Appends clean approved static "Our Clientele" PDF asset & validates A4 size.
```

---

## 5. Quotation Input Format & Alias Catalog

Normalizes casing, colons, asterisks, and whitespace:

| Field Name | Recognized Aliases in `app/parser.py` | Required / Optional |
| --- | --- | --- |
| `category` | `category`, `cat`, `*category*`, `Category`, `CATEGORY` | Required |
| `customer_name` | `client name`, `client`, `customer name`, `customer`, `company name`, `company` | Required |
| `region` | `region`, `city`, `location`, `emirate` | Optional |
| `sales_person` | `sales person`, `salesperson`, `sales rep`, `sales representative` | Optional |
| `implementation_type` | `implementation type`, `implemantation type`, `implementation`, `impl type` | Required |
| `quantity` | `quantity`, `qty`, `no of vehicles`, `number of vehicles` | Optional (Default: `1`) |
| `hardware_price` | `hw`, `hardware`, `hardware price` | Optional |
| `subscription_price` | `subs`, `sw`, `subscription`, `subscription price`, `annual subscription` | Optional |
| `renewal` | `renewal`, `renewal fee`, `renewal cost`, `renewal price`, `renewal pricing` | Optional |
| `contact_name` | `contact name`, `contact person`, `attn`, `attention` | Optional |
| `contact_number` | `contact number`, `contact phone`, `contact mobile`, `phone`, `mobile` | Optional |
| `contact_email` | `contact email`, `email`, `e-mail` | Optional |

---

## 6. Input Parser Implementation

Implemented in [`app/parser.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/parser.py).

- Uses a block state machine (`_parse_raw_blocks`) to process input line-by-line.
- Appends non-labeled continuation lines to `current_field` to handle multi-line company names without label leakage.
- Validates field boundaries using `_validate_field_boundaries()` to guarantee sub-labels like `contact name:` are not captured inside `customer_name`.

---

## 7. Pydantic Data Model Specifications

Defined in [`app/models.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/models.py).

- **`ProposalData`**: Core document state container containing `customer` (`CustomerInfo`), `items` (`List[QuotationItem]`), `renewal` (`RenewalInfo`), `quantity`, `reference_no`.
- Provides backward-compatibility properties: `customer_name`, `contact_name`, `region`, `hardware_price`, `subscription_price`.

---

## 8. Pricing & Financial Engine

Implemented in [`app/calculator.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/calculator.py) and [`app/formatter.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/formatter.py).

- **Subtotal**: Sum of `item.quantity * item.unit_price` (discount items negated; optional items excluded).
- **VAT**: `round(subtotal * 0.05, 2)`.
- **Total**: `round(subtotal + vat, 2)`.
- **Monthly Subscription Display**: Calculated as `annual_price / 12.0` and **truncated (floored) to 2 decimal places** via `math.floor(monthly_raw * 100.0) / 100.0` (e.g. `320` -> **`"26.66"`**).

---

## 9. Template Selection & Active Catalog

Implemented in [`app/template_selector.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/template_selector.py) and configured in [`config/templates.json`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/config/templates.json).

- **`LOCATOR Lite`**: Active Phase 1 master template (`templates/masters/LOCATOR Lite - Copy (1).docx`).
- **Postponed Master Templates**: `LOCATOR Lite Rental`, `LOCATOR Pro`, `LOCATOR Pro Rental`, `ASATEEL`.

---

## 10. OpenXML Package Architecture & Manipulation Rationale

DOCX is a zipped OpenXML archive (`word/document.xml`, `header1.xml`, `footer1.xml`). The engine uses `lxml.etree` XPath manipulation to edit target text nodes directly without using global `paragraph.text` setters, preserving DrawingML shapes, VML artwork, table borders, and headers/footers intact.

---

## 11. Cover Page Mechanics & Text Box Insets

Implemented in [`app/templates/locator_lite.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/templates/locator_lite.py).

- **Text Box Insets & Heights**: `bodyPr tIns="0" bIns="0" anchor="t"`, VML shape `height:180pt`, extent `cy="9500"`.
- **Multiline Customer Wrapping**: `_format_customer_name_paragraph()` splits company names into <= 20 char lines separated by `<w:br/>`.
- **Label Box Sync**: `_sync_to_label_paragraph()` inserts matching `<w:br/>` tags into `"To:"` label paragraph to maintain vertical alignment.

---

## 12. Quotation Table Dynamic Row Engine

Implemented in [`app/templates/locator_lite.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/templates/locator_lite.py).

- `Table 0` contains static baseline rows (Header, Hardware, Subscription, Subtotal, VAT, Total).
- Extra items (Driver ID, Immobilizer, Dashcam, Discounts) are dynamically added by deep-cloning Row 1 (`copy.deepcopy(rows[1])`), setting `trHeight=540 dxa`, `cantSplit`, and injecting formatted cell text via `_set_cell_text()`.

---

## 13. 4-Section OpenXML Isolation & Page Geometry

Implemented in [`app/section_isolation.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/section_isolation.py).

1. **Section 1 (Cover `P#000`)**: `w:pgMar w:top="1440"` (72 pt) — Exposes cover background graphic layer.
2. **Section 2 (Body Pages)**: `w:pgMar w:top="2960"` (148 pt) — Positions text below top header banner (`y0 >= 147 pt`).
3. **Section 3 (Benefits Page)**: `w:pgMar w:top="2019"` (100.95 pt) — Experimentally derived clearance for Benefits page.
4. **Section 4 (Tail Body Pages)**: `w:pgMar w:top="2960"` (148 pt) — Positions tail text below top header banner.

---

## 14. Dual PDF Conversion & Assembly Pipeline

Implemented in [`app/pdf_engine.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/pdf_engine.py) and [`app/pdf_page_assembler.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/pdf_page_assembler.py).

1. **Primary Converter**: Microsoft Word COM automation (`_convert_with_word`).
2. **Fallback Converter**: Headless LibreOffice (`_convert_with_libreoffice`).
3. **Page Assembler**: Replaces trailing page with clean approved static asset (`assets/company/our_clientele_clean_locator_lite.pdf`) and validates A4 page dimensions ($595.32 \times 841.92 \text{ pt}$).

---

## 15. 5-Tier Validation & Pytest Suite

Tests are located in `tests/` (28 passing tests):
- Tier 1: Unit & Formatter (`test_formatter.py`, `test_parser.py`)
- Tier 2: Model & Calculator (`test_parser.py`, `app/validator.py`)
- Tier 3: OpenXML Structure (`test_locator_lite_xml_integrity.py`)
- Tier 4: Section Isolation (`test_section_isolation.py`, `test_hardware_gap_regression.py`, `test_terms_gap_regression.py`)
- Tier 5: PDF Pipeline & PyMuPDF Coordinates (`test_pdf_assembler.py`, `test_locator_lite_generation.py`)

---

## 16. Step-by-Step Visual Debugging Guide

1. **Reproduce**: Run quotation through `app/main.py` or `run_long_quotation_test.py`.
2. **Extract PyMuPDF Coordinates**: Inspect block `y0` coordinates on generated PDF pages.
3. **Inspect OpenXML Tree**: Unzip `word/document.xml` and inspect `w:sectPr`, `w:pPr`, and spacer `<w:p/>` nodes.
4. **Isolate Root Cause**: Determine if issue is parser, calculator, cover XML, section margins, or PDF assembly.
5. **Apply Local Fix**: Implement one-variable fix. Never apply global layout changes for localized problems.
6. **Verify Pytest**: Ensure all 28+ pytest tests pass cleanly.

---

## 17. Template Audit Procedure

1. **SHA-256 Hash Verification**: Verify `templates/masters/` matches `templates/raw/`.
2. **XPath Tree Audit**: Inspect `word/document.xml` to verify target text nodes.
3. **Shape Inset Check**: Verify `tIns="0" bIns="0"` and extent `cy="9500"`.
4. **Section Margin Audit**: Verify `1440`, `2960`, `2019` section margins.
5. **PDF Reference Comparison**: Compare generated PDF against `templates/reference/`.

---

## 18. Procedure: How to Add a New Field

1. Add recognized label aliases to `FIELD_ALIASES` in `app/parser.py`.
2. Add field to `CustomerInfo` or `ProposalData` in `app/models.py`.
3. Extract field value in `parse_quotation()` in `app/parser.py`.
4. Add XPath target injection in `_update_document_xml()` in `app/templates/locator_lite.py`.
5. Add parser unit test in `tests/test_parser.py`.
6. Run `.venv\Scripts\python.exe -m pytest`.

---

## 19. Procedure: How to Add a New Template

1. Deposit master `.docx` in `templates/masters/`, raw in `templates/raw/`, ref PDF in `templates/reference/`.
2. Register mapping in `config/templates.json`.
3. Add selection rule in `app/template_selector.py`.
4. Implement XML renderer in `app/templates/<new_template>.py`.
5. Dispatch renderer in `app/document_engine.py`.
6. Add integration test in `tests/test_generation.py`.

---

## 20. Procedure: How to Change Pricing Rules

1. Update `vat_rate` in `config/settings.json` if tax rate changes.
2. Update `line_total()` in `app/calculator.py` for new item types or discounts.
3. Update `format_monthly_subscription()` in `app/formatter.py` (preserve 2-decimal truncation).
4. Run pytest suite to verify calculation math.

---

## 21. Procedure: How to Change Layout Safely

1. Identify target element and page coordinates.
2. Inspect raw OpenXML paragraph properties in `word/document.xml`.
3. Modify only local paragraph properties or section breaks.
4. Re-render and compare against canonical PDF reference.
5. Add regression test in `tests/test_section_isolation.py`.
6. Run `.venv\Scripts\python.exe -m pytest`.

---

## 22. Troubleshooting Matrix

| Symptom | Likely Cause | Recommended Fix |
| --- | --- | --- |
| Customer name clipped on cover | Text box height too small | Set `tIns="0" bIns="0"`, `height:180pt`, `cy="9500"` in `locator_lite.py` |
| Large blank space on page 4 | Spacer `<w:p/>` paragraphs | Remove empty paragraphs preceding section heading |
| Text overlaps header graphic | Body margin too small | Set Section 2/4 top margin to `2960` twips in `section_isolation.py` |
| Benefits page heading out of place | Section 3 geometry | Set Section 3 top margin to `2019` twips in `section_isolation.py` |
| Monthly subscription rate `26.67` | Rounding instead of flooring | Use `math.floor(val * 100) / 100` in `formatter.py` |

---

## 23. Known Layout Rules & Rendering Differences

- **Section Margins**: Cover `1440` (72 pt), Body `2960` (148 pt), Benefits `2019` (100.95 pt).
- **Word 2013 vs Word 2021**: Modern Word requires explicit `bodyPr tIns="0" bIns="0"` to avoid vertical text box clipping.
- **Font Dependencies**: System relies on **Open Sans**. Font substitution can cause slight width variations.

---

## 24. Chronological Change History of Major Bug Fixes

1. **Parser Multiline Customer Lock**: Block parser state machine to prevent continuation lines from leaking into field labels.
2. **Cover Section 1 Isolation**: Attached Section 1 (`top=1440`) to `P#000` to prevent header graphic exposure.
3. **Hardware & Terms Gap Stripping**: Empty spacer paragraph removal preceding section break headings.
4. **Benefits Section 2019 Twips Fix**: Derived `top=2019` twips section margin for Benefits page.
5. **Approved Static Clientele PDF Assembly**: Direct insertion of clean static approved PDF page.

---

## 25. Developer Handover & Modification Map

| Task | File to Edit | Function / Variable |
| --- | --- | --- |
| Add parser alias | [`app/parser.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/parser.py) | `FIELD_ALIASES` |
| Add catalog product | [`config/products.json`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/config/products.json) | Product catalog dictionary |
| Update VAT rate | [`config/settings.json`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/config/settings.json) | `vat_rate` |
| Edit cover XML logic | [`app/templates/locator_lite.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/templates/locator_lite.py) | `_update_document_xml()` |
| Edit section margins | [`app/section_isolation.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/section_isolation.py) | `enforce_section_isolation()` |
| Edit PDF assembler | [`app/pdf_page_assembler.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/pdf_page_assembler.py) | `assemble_pdf_page()` |

---

## 26. Golden Rules for Future Developers

1. **Master template is source of truth**. Never alter approved master artwork.
2. **Modify only required XML**. Never use global `paragraph.text = "..."`.
3. **Local problem -> Local fix**. Do not change global section margins for local gaps.
4. **Two-decimal truncation for monthly breakdown**. Monthly subscription MUST floor, not round.
5. **PDF validation is mandatory**. Always run pytest after edits.

---

## 27. Simple Plain-English System Explanation

"When a sales rep pastes a quotation message into the web app, the **Parser** reads the customer name, items, and prices into a clean data object called **ProposalData**. The **Calculator** computes the subtotal, 5% UAE VAT, total, and monthly subscription breakdown. The **Template Selector** picks the approved master Word template (`LOCATOR Lite`). The **Document Engine** opens the master DOCX file, locates the target text tags in the underlying XML files, updates the customer info and pricing table, and applies page breaks. Finally, the **PDF Pipeline** converts the document to PDF, inserts the clean approved 'Our Clientele' final page, and delivers the finished files to the user."

---

## 28. Canonical Code Snippets

### 1. Parsing Quotation Input
```python
from app.parser import parse_quotation

proposal = parse_quotation(raw_quotation_text)
print(proposal.customer_name, proposal.reference_no)
```

### 2. Calculating Proposal Pricing
```python
from app.calculator import calculate

result = calculate(proposal.items)
print(f"Subtotal: {result.subtotal}, VAT: {result.vat}, Total: {result.total}")
```

### 3. Generating DOCX Document
```python
from app.document_engine import generate_document

docx_path = generate_document(proposal)
print(f"Generated DOCX: {docx_path}")
```

### 4. Converting to PDF
```python
from app.pdf_engine import convert_to_pdf

pdf_path = convert_to_pdf(docx_path, reference_no=proposal.reference_no)
print(f"Generated PDF: {pdf_path}")
```

---

```
===================================================================================
                             END OF DOCUMENTATION
===================================================================================
```
