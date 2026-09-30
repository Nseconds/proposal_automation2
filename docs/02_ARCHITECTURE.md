# 02 Architecture

## 1. System Component Architecture

The system is structured into decoupled, single-responsibility modules operating over a immutable template package core.

```
+-----------------------------------------------------------------------------------+
|                                 USER INTERFACE                                    |
|                            Gradio App (app/main.py)                               |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
|                                 PARSER ENGINE                                     |
|                             (app/parser.py)                                       |
| - Block Parser & Line Splitter                                                    |
| - Label Normalizer & Alias Matcher                                                |
| - Multi-line Customer Name Boundary Lock                                          |
| - Pricing Line Normalizer (Hardware, Subscription, Discount, Extra Items)         |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
|                                DATA & PRICING LAYER                               |
|        (app/models.py, app/calculator.py, app/formatter.py, app/config.py)        |
| - ProposalData, CustomerInfo, QuotationItem, RenewalInfo Models                   |
| - Subtotal, 5% VAT, Total with VAT Engine                                         |
| - Two-decimal Truncated Monthly Subscription Formatter                             |
| - Auto Reference Number Generator (app/reference_number.py)                       |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
|                             TEMPLATE SELECTION LAYER                              |
|                           (app/template_selector.py)                              |
| - Category & Implementation Type Normalization                                    |
| - Mappings in config/templates.json                                               |
| - Masters Package Resolver (templates/masters/...)                                |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
|                              OPENXML DOCUMENT ENGINE                              |
|                    (app/document_engine.py, app/templates/locator_lite.py)        |
| - ZIP Unpack / Repack Engine                                                      |
| - word/document.xml, header1.xml, footer1.xml XPath Manipulator                   |
| - Cover Page Multiline Alignment & DrawingML / VML Capacity Insets                |
| - Dynamic Table Row Cloning & Cell Injections                                     |
| - Reference Number Multi-part Synchronization                                     |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
|                            SECTION & PAGINATION ENGINE                            |
|                            (app/section_isolation.py)                             |
| - 4-Section Architecture Enforcement (Cover, Body, Benefits, Tail)                |
| - Top Margin Twips Injector (1440 / 2960 / 2019 / 2960)                           |
| - Empty Spacer Paragraph Stripper & PageBreakBefore Injector                       |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
|                               PDF PIPELINE & ASSEMBLY                             |
|                   (app/pdf_engine.py, app/pdf_page_assembler.py)                  |
| - Win32 Word COM Converter (_convert_with_word)                                   |
| - LibreOffice Headless Converter Fallback (_convert_with_libreoffice)             |
| - Clean Approved "Our Clientele" Final Page Asset Assembly                        |
| - PyMuPDF Page Dimension Validation & Image Redaction Removal                     |
+-----------------------------------------------------------------------------------+
```

---

## 2. Structural Layer Boundaries

1. **Separation of Content & Presentation**: The raw quotation text carries content; presentation is strictly defined by the `.docx` master files in `templates/masters/`.
2. **Immutable Master Templates**: Master templates in `templates/masters/` must never be modified by runtime execution. Generated documents are created as fresh unzipped/repacked copies in `generated/`.
3. **Fail-Safe Fallbacks**:
   - Reference numbers fall back to generated codes based on customer name initials and date (`CARA_4828/09/2026`).
   - PDF conversion falls back from Windows Microsoft Word COM automation to headless LibreOffice (`soffice`).
