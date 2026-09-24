# AI-Powered Proposal Automation System
## Complete A-to-Z Project Documentation — Version 2

**Date:** 24 September 2026  
**Status:** Implementation-ready / Phase 1 foundation

> **Core principle:** automate the existing proposal workflow, preserve the company Word templates, use the supplied correct-layout PDFs as the visual reference, keep calculations deterministic, and add AI only after the document engine is stable.

## 1. Executive Summary
The system accepts the company’s existing quotation message, parses it, selects the correct Word template, edits only dynamic content, adds extra quotation rows when supplied, calculates totals, generates DOCX/PDF, and validates the output. No SQL/database or external AI API is required in the current phase.

## 2. Current Template Set
- LOCATOR Lite
- LOCATOR Lite Rental
- LOCATOR Pro FORMAT
- LOCATOR Pro Rental
- LOCATOR Pro LSS
- LOCATOR Pro + DASHCAM
- ASATEEL + LOCATOR Lite

## 3. Current Reference Strategy
Each template has an immutable DOCX source in `templates/raw/` and an immutable correct-layout PDF in `templates/reference/`. The DOCX is editable source; the PDF is visual truth.

## 4. Input Format
The employee-facing quotation message does not change. Required business mappings: `Client name → To`, `Contact Name → Attn`, `Sales Person → Prepared By`, `Subs → first-year Annual Subscription`, `Renewal → second-year renewal note`.

## 5. Dynamic Rows
Driver ID, Immobilizer, LLS, Installation, Dashcam, Data Card, Cloud Subscription, Special Discount and other supplied items are dynamic quotation rows. They do not require separate templates.

## 6. Architecture
```text
Quotation → Parser → ProposalData → Template Selector → Template Adapter → Targeted DOCX/XML Edit → Calculation → DOCX → PDF → QA
```

## 7. Phase 1
Start with LOCATOR Lite only. Build exact field mapping, XML-safe editing, dynamic row cloning, calculations, renewal note, DOCX/PDF generation and reference-PDF comparison.

## 8. Phase 2+
Add other template adapters, Dashcam image exception, then AI parsing, and only later consider persistence/admin features if genuinely needed.

## 9. Template Audit Findings
The completed audit found high rendering sensitivity across the seven templates, VML shapes, numerous DrawingML anchors, and non-embedded Open Sans references. These findings support targeted/hybrid editing rather than document recreation. The exact internal cause of Word 2021 layout differences is not proven solely by this audit.

## 10. Next Technical Milestone
Implement and visually validate the LOCATOR Lite adapter against the supplied reference PDF. Do not modify other templates until this passes.
