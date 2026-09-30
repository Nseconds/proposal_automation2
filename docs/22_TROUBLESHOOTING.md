# 22 Troubleshooting

## Troubleshooting Matrix

| Symptom | Likely Layer | What to Inspect | Do Not Immediately Do |
| --- | --- | --- | --- |
| Customer name clipped vertically on cover | Cover XML / Text Box Inset | Inset properties (`tIns="0"`, `bIns="0"`), height style (`180pt`), extent (`cy=9500`) in `locator_lite.py` | Do not decrease font size or add random blank lines |
| Multi-line customer name overlaps "To:" label | Cover Label Sync | `_sync_to_label_paragraph()` break insertion count (`n_lines`) | Do not hardcode line breaks in raw text |
| Large blank gap above Hardware Specification | Empty Paragraph Spacers | Check for empty `<w:p/>` nodes preceding "Hardware Specification" heading | Do not alter global Section 2 top margin (`2960`) |
| Body text overlaps header graphic on Page 2+ | Section Geometry | Verify Section 2 top margin is `2960` twips (148 pt) in `app/section_isolation.py` | Do not reduce header image size |
| Benefits page heading starts too low or overflows | Section 3 Geometry | Verify Section 3 top margin is `2019` twips (100.95 pt) in `app/section_isolation.py` | Do not apply `1440` or `2960` globally |
| Final "Our Clientele" page missing blue footer or text clipped | PDF Assembler | `assemble_pdf_page()` in `app/pdf_page_assembler.py` and asset existence | Do not rasterize entire PDF or generate final page dynamically |
| "LibreOffice was not found" error during PDF conversion | PDF Engine | `LIBREOFFICE_PATH` environment variable or system `soffice` installation | Do not skip PDF generation step |
| Monthly subscription rate displays `26.67` instead of `26.66` | Formatter Engine | `format_monthly_subscription()` truncation in `app/formatter.py` | Do not use standard Python `round()` |
| Duplicate header artwork exposed on Cover Page | Cover Section Isolation | Verify Cover paragraph `P#000` contains `w:sectPr` with `top="1440"` in `locator_lite.py` | Do not delete header XML files from ZIP |
