# Proposal Automation System — Engineering Documentation

Welcome to the engineering documentation suite for the **Proposal Automation System**.

---

## Documentation Directory Index

1. [01 System Overview](01_SYSTEM_OVERVIEW.md) — Purpose, pipeline overview, and core principles.
2. [02 Architecture](02_ARCHITECTURE.md) — System components, layer boundaries, and fallback architecture.
3. [03 Project Structure](03_PROJECT_STRUCTURE.md) — Detailed directory tree and file inventory.
4. [04 Data Flow](04_DATA_FLOW.md) — End-to-end data lifecycle with concrete examples.
5. [05 Input Format](05_INPUT_FORMAT.md) — Supported field aliases, multiline rules, and canonical examples.
6. [06 Parser](06_PARSER.md) — Block parser state machine and product normalization.
7. [07 Data Model](07_DATA_MODEL.md) — Pydantic schema specifications and convenience properties.
8. [08 Pricing Engine](08_PRICING_ENGINE.md) — Subtotal, 5% VAT, line total, and 2-decimal monthly truncation.
9. [09 Template Selection](09_TEMPLATE_SELECTION.md) — Category resolution and active template mapping.
10. [10 DOCX XML Engine](10_DOCX_XML_ENGINE.md) — OpenXML package structure and minimal touch principle.
11. [11 Cover Page](11_COVER_PAGE.md) — DrawingML/VML shape insets, text box capacity, and multiline alignment.
12. [12 Quotation Table](12_QUOTATION_TABLE.md) — Table 0 baseline rows, dynamic row cloning, and cell text insertion.
13. [13 Section Pagination](13_SECTION_PAGINATION.md) — 4-Section architecture, 2019 twips Benefits fix, and gap removal.
14. [14 PDF Pipeline](14_PDF_PIPELINE.md) — Word COM automation, LibreOffice fallback, and clean page assembly.
15. [15 Validation and Testing](15_VALIDATION_AND_TESTING.md) — 5-tier validation framework and pytest suite runner.
16. [16 Debugging Guide](16_DEBUGGING_GUIDE.md) — Step-by-step diagnostic workflow and PyMuPDF coordinate extraction.
17. [17 Template Audit Guide](17_TEMPLATE_AUDIT_GUIDE.md) — SHA-256 checking, OpenXML auditing, and visual comparison.
18. [18 How to Add a New Field](18_HOW_TO_ADD_NEW_FIELD.md) — Checklist for extending fields from parser to renderer.
19. [19 How to Add a New Template](19_HOW_TO_ADD_NEW_TEMPLATE.md) — Checklist for registering and implementing new templates.
20. [20 How to Change Pricing](20_HOW_TO_CHANGE_PRICING.md) — Modifying VAT, discount types, and math rules safely.
21. [21 How to Change Layout Safely](21_HOW_TO_CHANGE_LAYOUT_SAFELY.md) — "Local Problem -> Local Fix" procedure.
22. [22 Troubleshooting](22_TROUBLESHOOTING.md) — Diagnostic matrix for common symptoms and root causes.
23. [23 Known Layout Rules](23_KNOWN_LAYOUT_RULES.md) — Section twip margin specifications and rendering differences.
24. [24 Change History](24_CHANGE_HISTORY.md) — Chronological history of major bug fixes and solutions.
25. [25 Developer Handover](25_DEVELOPER_HANDOVER.md) — "Where Do I Change This?" map and golden rules.
26. [PROPOSAL_AUTOMATION_A_TO_Z.md](PROPOSAL_AUTOMATION_A_TO_Z.md) — Combined master reference manual.
