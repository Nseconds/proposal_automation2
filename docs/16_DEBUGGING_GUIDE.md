# 16 Debugging Guide

## 1. System Debugging Principles

```
RULE 1: NEVER GUESS VISUAL OFFSETS
-----------------------------------------------------------------------
Do not add arbitrary paragraph spacing or arbitrary margins without
extracting actual PyMuPDF page coordinate blocks or inspecting the
underlying OpenXML tree first.
```

---

## 2. Step-by-Step Diagnostic Order

```
[ Step 1: Reproduce Issue ]
  Run the target quotation through app/main.py or run_long_quotation_test.py.
  Generate both .docx and .pdf files.

[ Step 2: Extract PDF Coordinate Blocks ]
  Open generated PDF using PyMuPDF (fitz) and print page block coordinates:
  doc = fitz.open(pdf_path)
  for page in doc:
      print(page.get_text("blocks"))

[ Step 3: Inspect Raw OpenXML Package ]
  Unzip word/document.xml and inspect paragraph/section nodes:
  - Check top margin twips in w:sectPr (w:pgMar w:top=...)
  - Search for empty spacer paragraphs (<w:p/> containing no text/drawings)
  - Check w:pageBreakBefore elements inside w:pPr

[ Step 4: Isolate Layer ]
  Determine whether failure originated in:
  a) Parser (incorrect string parsing) -> Inspect app/parser.py
  b) Pricing Engine (math rounding)    -> Inspect app/calculator.py / app/formatter.py
  c) XML Injection (corrupted tags)    -> Inspect app/templates/locator_lite.py
  d) Section Isolation (margin shift)  -> Inspect app/section_isolation.py
  e) PDF Pipeline (converter/assembly) -> Inspect app/pdf_engine.py

[ Step 5: Implement One-Variable Local Fix ]
  Apply a localized fix to the root cause element. Never apply global margin
  changes to resolve localized section gaps.

[ Step 6: Verify Pytest & Regression Tests ]
  Run pytest to confirm all 28+ regression tests pass cleanly.
```

---

## 3. Extracting PDF Coordinate Blocks with PyMuPDF

```python
import pymupdf

doc = pymupdf.open("generated/test_proposal.pdf")
for i, page in enumerate(doc):
    print(f"\n--- PAGE {i+1} ---")
    blocks = page.get_text("blocks")
    for b in blocks:
        # b[0]=x0, b[1]=y0, b[2]=x1, b[3]=y1, b[4]=text
        if b[4].strip():
            print(f"y0={b[1]:5.1f} pt | text={repr(b[4].strip()[:50])}")
```
