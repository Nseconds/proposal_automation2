# 17 Template Audit Guide

## 1. Purpose of Template Auditing

A Template Audit verifies that a production master template (`templates/masters/`) matches the approved reference template (`templates/raw/` and `templates/reference/`) in structure, XML namespaces, styles, vector drawings, and table definitions before engine development begins.

---

## 2. Audit Checklist & Verification Steps

### Step 1: File Identity & Hash Check
Compare master `.docx` file SHA-256 against raw template `.docx`:
```bash
CertUtil -hashfile "templates/masters/LOCATOR Lite - Copy (1).docx" SHA256
CertUtil -hashfile "templates/raw/LOCATOR Lite - Copy (1).docx" SHA256
```
If hashes match, the master is byte-identical to raw.

### Step 2: OpenXML Structure Inspection
Unzip `.docx` package and inspect `word/document.xml`:
- Verify presence of target paragraphs (`P#000` for cover customer name, `CARA_4763` for ref number, `25 September 2026` for date, `Mr. Amrish` for contact, `Ajmal Roshan` for sales rep).
- Inspect `Table 0` (`//w:tbl[1]`) column cell widths (`w:tcW`), border styles (`w:tcBorders`), and text alignments (`w:jc`).

### Step 3: DrawingML / VML Shape Audit
- Verify presence of dual Choice/Fallback markup (`<mc:AlternateContent>`).
- Inspect shape extent dimensions (`ext cy=6332` / `cy=9500`) and shape height styles (`height:123pt` / `height:180pt`).

### Step 4: Section Margin Audit
- Section 1 (Cover): `w:pgMar w:top="1440"` (72 pt).
- Section 2 (Body): `w:pgMar w:top="2960"` (148 pt).
- Section 3 (Benefits): `w:pgMar w:top="2019"` (100.95 pt).

### Step 5: Canonical PDF Audit
Compare generated PDF pages against `templates/reference/LOCATOR Lite - Copy (1).pdf` using PyMuPDF block coordinate comparison scripts.
