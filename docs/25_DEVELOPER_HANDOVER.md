# 25 Developer Handover

## 1. Developer Map: "Where Do I Change This?"

| Requirement | Target File | Target Function / Variable | Change Type |
| --- | --- | --- | --- |
| Add new quotation text label alias | [`app/parser.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/parser.py) | `FIELD_ALIASES` | Parser |
| Add new catalog product | [`config/products.json`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/config/products.json) | JSON Catalog Object | Configuration |
| Modify VAT or default serial format | [`config/settings.json`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/config/settings.json) | `vat_rate`, `reference_fixed_serial` | Configuration |
| Add template mapping rule | [`app/template_selector.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/template_selector.py) | `supported` dictionary | Template Resolution |
| Modify cover page text box alignment | [`app/templates/locator_lite.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/templates/locator_lite.py) | `_update_document_xml()` | OpenXML Engine |
| Modify quotation table row formatting | [`app/templates/locator_lite.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/templates/locator_lite.py) | `_set_cell_text()` / dynamic loop | OpenXML Engine |
| Adjust section breaks or page safe-areas | [`app/section_isolation.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/section_isolation.py) | `enforce_section_isolation()` | Page Layout |
| Add PDF converter or Word COM tweak | [`app/pdf_engine.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/pdf_engine.py) | `_convert_with_word()` / `_convert_with_libreoffice()` | PDF Engine |
| Modify final static page asset logic | [`app/pdf_page_assembler.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/pdf_page_assembler.py) | `assemble_pdf_page()` | PDF Assembly |
| Add new regression test | [`tests/`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/tests/) | `test_*.py` | Pytest |

---

## 2. Golden Rules for Future Developers

1. **Master Template is Source of Truth**: Never redesign approved artwork in `templates/masters/`.
2. **Minimal XML Mutation**: Update only target text nodes (`<w:t>`). Never use global `paragraph.text = "..."` replacement.
3. **Local Problem -> Local Fix**: Never alter global section margins to fix a localized gap on a single page.
4. **Preserve Two-Decimal Truncation**: Monthly subscription display MUST truncate (floor) $annual / 12$, NOT round.
5. **Always Run Pytest**: Validate changes against all 28+ regression tests using `.venv\Scripts\python.exe -m pytest`.
