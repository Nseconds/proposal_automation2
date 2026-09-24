# Next Antigravity Task

Phase 2: Template-safe LOCATOR Lite document editing.

Use `templates/raw/LOCATOR Lite.docx` as the immutable source and `templates/reference/LOCATOR Lite.pdf` as the visual source of truth.

Use a targeted/hybrid DOCX/XML editing strategy. Do not rebuild the document. Preserve VML, DrawingML anchors, page artwork, headers, footers, styles and existing static content.

Implement only LOCATOR Lite first:
- customer name
- contact/Attn
- sales person/Prepared By
- date/reference date
- greeting/introduction
- quantity
- HW price/total
- subscription price/total
- renewal note
- dynamic extra quotation rows
- subtotal/VAT/grand total

Do not add AI, SQL, Dashcam image insertion, or other template adapters yet.

Before editing, map exact XML locations for the dynamic fields and verify the quotation-table row-cloning approach.

After generating DOCX, render to PDF with Microsoft Word on Windows when available and compare against the reference PDF for structural/layout consistency.
