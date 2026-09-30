# 15 Validation and Testing

## 1. Multi-Tier Validation Framework

The project enforces validation across 5 distinct tiers:

```
[ Tier 1: Unit & Formatter Tests ]
       │  (test_formatter.py, test_parser.py)
       ▼
[ Tier 2: Model & Calculator Validation ]
       │  (test_parser.py, app/validator.py)
       ▼
[ Tier 3: OpenXML Structure & XML Integrity ]
       │  (test_locator_lite_xml_integrity.py, test_benefits_section_top_margin_xml)
       ▼
[ Tier 4: DOCX & Section Isolation Regression ]
       │  (test_section_isolation.py, test_hardware_gap_regression.py, test_terms_gap_regression.py)
       ▼
[ Tier 5: PDF Conversion & PyMuPDF Coordinate Audit ]
          (test_pdf_assembler.py, test_locator_lite_generation.py, run_long_quotation_test.py)
```

---

## 2. Test Suite Overview (`tests/`)

| Test File | Focus Area | Key Assertions / Checks |
| --- | --- | --- |
| [`tests/test_formatter.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/tests/test_formatter.py) | Formatter logic | Currency string formatting & 2-decimal truncation for monthly rates (`26.66`) |
| [`tests/test_parser.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/tests/test_parser.py) | Parsing engine | Field extraction, multiline customer names, price lines, discount detection |
| [`tests/test_generation.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/tests/test_generation.py) | End-to-end generation | File existence and non-zero size for `.docx` outputs |
| [`tests/test_locator_lite_generation.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/tests/test_locator_lite_generation.py) | Template generation | Generation with standard & extra item quotations |
| [`tests/test_locator_lite_xml_integrity.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/tests/test_locator_lite_xml_integrity.py) | OpenXML tree audit | Validates exact XPath presence of cover fields and table structures |
| [`tests/test_multiline_customer_field.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/tests/test_multiline_customer_field.py) | Multiline cover | Asserts line wrapping at <= 20 chars and label box break sync |
| [`tests/test_hardware_gap_regression.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/tests/test_hardware_gap_regression.py) | Hardware section gap | Verifies elimination of empty paragraphs above Hardware Specification |
| [`tests/test_intro_gap_regression.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/tests/test_intro_gap_regression.py) | Intro section gap | Verifies vertical position of greeting text on Page 2 |
| [`tests/test_note_pagination_regression.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/tests/test_note_pagination_regression.py) | Note pagination | Verifies Software Specs stays on a clean page after Note |
| [`tests/test_section_isolation.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/tests/test_section_isolation.py) | 4-Section isolation | Verifies page safe-areas (y0 >= 147 pt body, y0 >= 100 pt benefits, XML margins 1440/2960/2019/2960) |
| [`tests/test_terms_gap_regression.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/tests/test_terms_gap_regression.py) | Terms section gap | Verifies Terms & Conditions page break isolation and empty paragraph cleanup |
| [`tests/test_pdf_assembler.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/tests/test_pdf_assembler.py) | PDF page assembly | Verifies insertion of clean approved final page and A4 dimension check |

---

## 3. Running Test Commands

To run the complete test suite:
```bash
.venv\Scripts\python.exe -m pytest
```
To run a specific test file:
```bash
.venv\Scripts\python.exe -m pytest tests/test_section_isolation.py -v
```
