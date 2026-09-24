# Template Audit Summary

Seven canonical DOCX/PDF template pairs were audited before further document-engineering work.

## Findings

- All seven templates use layout-sensitive document structures.
- Legacy VML shapes and anchored DrawingML objects are present.
- Open Sans is referenced and is not embedded as a font binary in the DOCX package.
- Quotation tables use auto-height structures suitable for controlled row insertion.
- Rendering must be validated against the supplied reference PDFs.
- The safest implementation strategy is targeted/hybrid DOCX/XML editing rather than rebuilding the documents.

## Template pairs

1. LOCATOR Lite
2. LOCATOR Lite Rental
3. LOCATOR Pro
4. LOCATOR Pro Rental
5. LOCATOR Pro + LLS
6. LOCATOR Pro + Dashcam
7. ASATEEL + LOCATOR Lite

## Current implementation scope

Start with LOCATOR Lite only. Do not modify raw templates or reference PDFs. Add the other six template adapters only after LOCATOR Lite passes layout validation.
