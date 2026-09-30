# 01 System Overview

## 1. Executive Summary & Core Purpose
The **Proposal Automation System** is an enterprise document generation platform engineered to convert unstructured user quotation messages into pixel-perfect, professionally formatted Microsoft Word (`.docx`) and Adobe PDF (`.pdf`) documents.

The primary requirement of this project is to preserve approved corporate branding, vector artwork, typography, margins, header/footer graphics, floating illustrations, and table geometry from master company templates without altering or corrupting the document structure.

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

## 2. High-Level Document Automation Flow

```mermaid
flowchart TD
    A[User Raw Quotation Text] --> B[App Parser: app/parser.py]
    B --> C[ProposalData Model: app/models.py]
    C --> D[Calculator Engine: app/calculator.py]
    C --> E[Template Selector: app/template_selector.py]
    E --> F[Master DOCX Package: templates/masters/...]
    D --> G[Document Engine: app/templates/locator_lite.py]
    F --> G
    G --> H[OpenXML Modification & Section Isolation: app/section_isolation.py]
    H --> I[Generated DOCX File: generated/...]
    I --> J[PDF Engine: app/pdf_engine.py]
    J --> K[PDF Assembly & Clean Asset Insertion: app/pdf_page_assembler.py]
    K --> L[Validator: app/validator.py]
    L --> M[Final Output PDF & DOCX]
```

---

## 3. End-to-End Pipeline Stages

1. **Input Ingestion**: User pastes or submits a structured quotation text block into the Gradio UI ([`app/main.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/main.py)) or via API.
2. **Parsing & Boundary Checking**: [`app/parser.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/parser.py) normalizes labels, extracts key-value blocks, handles multiline customer names without boundary leakage, parses line items/prices, and assigns defaults.
3. **Internal Data Modeling**: Creates a validated [`ProposalData`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/models.py#L38-L112) instance containing `CustomerInfo`, `QuotationItem` lists, `RenewalInfo`, and dynamically generated reference numbers ([`app/reference_number.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/reference_number.py)).
4. **Financial Calculation**: [`app/calculator.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/calculator.py) computes line totals, handles discounts and optional items, rounds subtotal to 2 decimal places, calculates 5% UAE VAT, and derives the final total.
5. **Template Selection**: [`app/template_selector.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/template_selector.py) maps the requested `category` (e.g. `lite`) and `implementation_type` (e.g. `locator`) to the active master template file in `templates/masters/`.
6. **Targeted XML Modification**: The document engine ([`app/templates/locator_lite.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/templates/locator_lite.py)) unzips the master `.docx`, updates `word/document.xml`, `word/header1.xml`, `word/footer1.xml`, formats multiline cover page fields, clones/populates quotation table rows, and applies reference numbers without disturbing DrawingML or VML shape elements.
7. **Section Isolation & Pagination**: [`app/section_isolation.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/section_isolation.py) enforces a 4-Section OpenXML architecture to guarantee top margin safe-areas (72 pt cover vs 148 pt body vs 100.95 pt benefits) and prevents page break overlap bugs.
8. **PDF Conversion & Assembly**: [`app/pdf_engine.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/pdf_engine.py) converts DOCX to PDF (using Win32 Word COM or LibreOffice fallback) and invokes [`app/pdf_page_assembler.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/pdf_page_assembler.py) to append the approved clean static "Our Clientele" final page.
9. **Runtime Validation**: [`app/validator.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/validator.py) checks that all required fields and output files exist and are free of corruption.
