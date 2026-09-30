# 14 PDF Pipeline

## 1. Dual-Engine PDF Conversion Pipeline

PDF generation is managed by [`app/pdf_engine.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/pdf_engine.py).

```
                      +-------------------+
                      |   DOCX Package    |
                      +-------------------+
                                |
                                v
                   Is Operating System Windows?
                             /     \
                       YES  /       \ NO
                           /         \
                          v           v
           +--------------------+  +--------------------+
           |  Microsoft Word    |  |    LibreOffice     |
           |   COM Automation   |  |  Headless Converter|
           |(_convert_with_word)|  |(_convert_libreoff.)|
           +--------------------+  +--------------------+
                     |                       |
                  SUCCESS?                SUCCESS?
                   /   \                   /   \
                 YES    NO               YES    NO
                 /       \               /       \
                v         v             v         v
                |     Fallback to       |       Raise
                |    LibreOffice        |     RuntimeError
                \         /             |
                 v       v              |
          +-----------------------------------+
          |  Raw Converted PDF File           |
          +-----------------------------------+
                            |
                            v
          +-----------------------------------+
          | PDF Page Assembler                |
          | (app/pdf_page_assembler.py)       |
          | - Validates body content on tail  |
          | - Appends clean approved PDF page |
          | - Validates final A4 page dimensions|
          +-----------------------------------+
                            |
                            v
          +-----------------------------------+
          |  Final Customer-Facing PDF        |
          +-----------------------------------+
```

---

## 2. Word COM Conversion (`_convert_with_word`)
Uses `win32com.client.DispatchEx("Word.Application")` to invoke Microsoft Word directly on Windows environments:
- Sets `Visible = False`, `DisplayAlerts = 0`.
- Exports via `document.ExportAsFixedFormat(..., 17)` (`wdExportFormatPDF = 17`).
- Guarantees exact Microsoft Word font engine rendering.

---

## 3. LibreOffice Fallback Converter (`_convert_with_libreoffice`)
Invokes `soffice` or `libreoffice` binary in headless mode:
```bash
soffice --headless --convert-to pdf --outdir <outdir> <docx_path>
```
The locator searches:
1. Environment variable `LIBREOFFICE_PATH`.
2. System `PATH` via `shutil.which()`.
3. Standard installation paths: `C:\Program Files\LibreOffice\program\soffice.exe`.

---

## 4. PDF Final Page Assembly (`assemble_pdf_page`)

Implemented in [`app/pdf_page_assembler.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/pdf_page_assembler.py):

1. **Content Inspection**: Checks if trailing page contains dynamic proposal body text keywords (`how the locator`, `terms and conditions`, `hardware specification`).
2. **Page Cleanup**: Deletes trailing empty template page if no body text is present (`doc.delete_page(total_pages - 1)`).
3. **Clean Asset Insertion**: Appends pre-cleared, approved static PDF asset (`assets/company/our_clientele_clean_locator_lite.pdf`).
4. **Dimension Validation**: Verifies that final page width and height match standard A4 dimensions ($595.32 \times 841.92 \text{ pt}$) within a 2.0 pt tolerance.
