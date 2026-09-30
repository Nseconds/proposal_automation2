# 21 How to Change Layout Safely

## 1. Strict Layout Modification Procedure

```
PRINCIPLE: LOCAL PROBLEM -> LOCAL FIX
-----------------------------------------------------------------------
Do NOT alter global section margins or global paragraph styles to fix a
localized layout issue on a single page.
```

---

## 2. Layout Change Checklist

1. **Identify Target Page & Element**: Determine exact page index and paragraph text via PyMuPDF block extraction.
2. **Compare Against Reference Master**: Compare generated `.pdf` against canonical PDF in `templates/reference/`.
3. **Inspect Raw OpenXML Package**: Unzip `word/document.xml` and verify paragraph XML markup (`w:pPr`, `w:spacing`, `w:pageBreakBefore`).
4. **Isolate Scope**: Ensure changes are scoped strictly to the target section trigger or paragraph.
5. **Conduct One-Variable Experiment**: Change a single value (e.g., `w:before="240"` or `top="2019"`) in a scratch script before editing production code.
6. **Re-render & Measure**: Re-render document and extract PyMuPDF coordinates to confirm resolution.
7. **Add Pytest Regression Test**: Add a regression test in `tests/test_section_isolation.py` enforcing the new layout boundary.
8. **Run Full Test Suite**: Execute `.venv\Scripts\python.exe -m pytest` to confirm all 28+ tests pass.
