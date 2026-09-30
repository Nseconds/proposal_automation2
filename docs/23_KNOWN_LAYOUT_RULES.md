# 23 Known Layout Rules

## 1. Permanent Section Geometry Specifications

| Section | Target Content | OpenXML Section Top Margin | Point Equivalent | Purpose |
| --- | --- | --- | --- | --- |
| **Section 1** | Cover Page (`P#000`) | `1440 twips` | `72.0 pt` | Isolates Cover graphics; exposes background artwork correctly |
| **Section 2** | Quotation, Software, Hardware, Terms | `2960 twips` | `148.0 pt` | Positions body text below top header banner (`y0 >= 147.0 pt`) |
| **Section 3** | Benefits of GPS Tracking System | `2019 twips` | `100.95 pt` | Aligns Benefits page content below top graphic (`y0 >= 100.0 pt`) |
| **Section 4** | How LOCATOR, Additional Features, Clientele | `2960 twips` | `148.0 pt` | Positions tail body text below top header banner |

---

## 2. Environment & Rendering Variations

- **Word 2013 / 2016 vs Word 2021 / Office 365**: Modern Word versions interpret DrawingML shape insets (`bodyPr tIns/bIns`) strictly. Setting `tIns="0"` and `bIns="0"` is mandatory.
- **Font Rendering**: Template relies on **Open Sans** (Regular & Bold). If Open Sans is missing from the host OS, Word COM and LibreOffice substitute Arial or Calibri, causing slight horizontal font width shifts.
- **PDF Conversion Differences**: Microsoft Word COM export uses Microsoft's native GDI/DirectWrite font metric engine. LibreOffice uses Cairo/FreeType font engine. Production validation requires testing on host operating system.
