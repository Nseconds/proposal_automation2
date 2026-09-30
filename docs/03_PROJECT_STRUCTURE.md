# 03 Project Structure

## 1. Directory Tree Overview

```
proposal-automation-working/
├── app/                        # Main Application Package
│   ├── __init__.py
│   ├── __main__.py             # Entry point runner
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
│   ├── templates/              # Template-specific XML rendering engines
│   │   ├── __init__.py
│   │   └── locator_lite.py     # XML manipulator for LOCATOR Lite template
│   └── validator.py            # Proposal & generated document validation rules
├── assets/                     # Static Image & PDF Assets
│   └── company/
│       ├── our_clientele_clean_locator_lite.pdf  # Clean approved final page asset
│       └── our_clientele_fixed.pdf               # Backup static clientele asset
├── config/                     # System Configuration JSON Files
│   ├── products.json           # Product aliases, descriptions & item types
│   ├── settings.json           # Global settings (VAT rate, ref formatting)
│   └── templates.json          # Template key to master file paths mapping
├── docs/                       # Project Documentation Suite
├── examples/                   # Sample generated proposal files for verification
├── generated/                  # Output directory for generated .docx and .pdf files
├── scratch/                    # Temporary diagnostic scripts & research artifacts
├── scripts/                    # Maintenance & helper scripts
├── templates/                  # Document Template Repositories
│   ├── masters/                # Approved IMMUTABLE production master templates
│   ├── raw/                    # Original unedited master templates
│   └── reference/              # Canonical reference PDFs for visual verification
├── tests/                      # Pytest Test Suite
│   ├── conftest.py
│   ├── test_formatter.py
│   ├── test_generation.py
│   ├── test_hardware_gap_regression.py
│   ├── test_intro_gap_regression.py
│   ├── test_locator_lite_generation.py
│   ├── test_locator_lite_xml_integrity.py
│   ├── test_multiline_customer_field.py
│   ├── test_note_pagination_regression.py
│   ├── test_parser.py
│   ├── test_pdf_assembler.py
│   ├── test_section_isolation.py
│   └── test_terms_gap_regression.py
├── pytest.ini                  # Pytest configuration file
├── requirements.txt            # Python dependencies (gradio, lxml, pymupdf, etc.)
├── run.py                      # Simple app launcher (`build_app().launch()`)
├── run_long_quotation_test.py  # Long quotation end-to-end integration test
├── start.bat                   # Windows environment launcher script
└── start.sh                    # Linux/macOS launcher script
```

---

## 2. Important Files Summary

| Path | Purpose | Primary Inputs | Output | When to Modify |
| --- | --- | --- | --- | --- |
| [`app/parser.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/parser.py) | Parses user text into structured fields | Raw quotation string | `ProposalData` | When adding new input text aliases or fields |
| [`app/models.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/models.py) | Defines core Pydantic data schemas | Parsed field dictionary | Validated objects | When extending data structures |
| [`app/calculator.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/calculator.py) | Computes pricing, VAT & totals | `list[QuotationItem]` | `CalculationResult` | When tax rates or line math rules change |
| [`app/template_selector.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/template_selector.py) | Selects template key & path | `category`, `implementation_type` | `(template_key, path)` | When adding new product templates |
| [`app/templates/locator_lite.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/templates/locator_lite.py) | Manipulates OpenXML inside template | `ProposalData`, master `.docx` | Rendered `.docx` bytes | When modifying cover or table XML logic |
| [`app/section_isolation.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/section_isolation.py) | Controls section breaks & margins | `word/document.xml` bytes | Isolated XML bytes | When fixing page overlap or gap bugs |
| [`app/pdf_engine.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/pdf_engine.py) | Converts DOCX to PDF | `.docx` path | `.pdf` path | When adding PDF converter engines |
| [`app/pdf_page_assembler.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/pdf_page_assembler.py) | Appends clean approved final page | Generated `.pdf` | Assembled `.pdf` | When updating final page static asset logic |
| [`config/products.json`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/config/products.json) | Product alias & description catalog | JSON configuration | Catalog dict | When adding or updating catalog items |
| [`config/templates.json`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/config/templates.json) | Master & reference template mapping | JSON configuration | Template map dict | When registering new template files |
