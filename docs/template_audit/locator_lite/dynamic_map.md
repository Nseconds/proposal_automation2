# CANONICAL TEMPLATE AUDIT: LOCATOR LITE

**Target Master DOCX**: `templates/masters/LOCATOR Lite - Copy (1).docx`  
**Reference PDF**: `templates/reference/LOCATOR Lite - Copy (1).pdf`  
**Audit Date**: September 2026  
**Status**: READ-ONLY AUDIT COMPLETE  

---

## 1. DYNAMIC FIELD MAP (18 FIELDS)

### FIELD 1: REFERENCE_NUMBER
→ **LOCATION**: Cover Page — Values Floating Text Box (`w:txbxContent` in `mc:Choice` P#046 and `mc:Fallback` P#063)  
→ **EXACT XML PATH**: `//w:body//mc:Choice//wps:wsp//w:txbxContent//w:p[46]` & `//w:body//mc:Fallback//v:textbox//w:txbxContent//w:p[63]`  
→ **CURRENT VALUE**: `"CARA_4763/04/2025"`  
→ **EDIT METHOD**: Unify or update split runs in both `mc:Choice` (DrawingML) and `mc:Fallback` (VML) XML nodes. Set Run 0 to target reference string and clear remaining runs.  
→ **FORMATTING**: Font: Open Sans, Size: Unassigned/Default, Bold: True, Color: `#FFFFFF` (White), Align: Left  
→ **RISK**: MEDIUM (Text is split across 4 runs; must sync Choice & Fallback nodes)  

---

### FIELD 2: DATE
→ **LOCATION**: Cover Page — Values Floating Text Box (`w:txbxContent` in `mc:Choice` P#047 and `mc:Fallback` P#064)  
→ **EXACT XML PATH**: `//w:body//mc:Choice//wps:wsp//w:txbxContent//w:p[47]` & `//w:body//mc:Fallback//v:textbox//w:txbxContent//w:p[64]`  
→ **CURRENT VALUE**: `"25 September 2026"`  
→ **EDIT METHOD**: Target Run 3 text replacement in both Choice and Fallback XML containers.  
→ **FORMATTING**: Font: Open Sans, Size: Unassigned/Default, Bold: True, Color: `#FFFFFF` (White), Align: Left  
→ **RISK**: LOW  

---

### FIELD 3: CUSTOMER_NAME
→ **LOCATION**: Cover Page — Values Floating Text Box (`w:txbxContent` in `mc:Choice` P#048 and `mc:Fallback` P#065)  
→ **EXACT XML PATH**: `//w:body//mc:Choice//wps:wsp//w:txbxContent//w:p[48]` & `//w:body//mc:Fallback//v:textbox//w:txbxContent//w:p[65]`  
→ **CURRENT VALUE**: `"CARA JEWELLERS FZC"`  
→ **EDIT METHOD**: Replace Run 0 text in Choice and Fallback XML nodes. Box width is fixed (~2.43 inches); text wraps naturally for long customer names without overflowing or requiring font size changes.  
→ **FORMATTING**: Font: Open Sans, Size: Unassigned/Default, Bold: True, Color: `#FFFFFF` (White), Align: Left  
→ **RISK**: MEDIUM  

---

### FIELD 4: CONTACT_NAME
→ **LOCATION**: Cover Page — Values Floating Text Box (`w:txbxContent` in `mc:Choice` P#049 and `mc:Fallback` P#066)  
→ **EXACT XML PATH**: `//w:body//mc:Choice//wps:wsp//w:txbxContent//w:p[49]` & `//w:body//mc:Fallback//v:textbox//w:txbxContent//w:p[66]`  
→ **CURRENT VALUE**: `"Mr. Amrish"`  
→ **EDIT METHOD**: Set Run 0 to full contact name and clear Run 1 text.  
→ **FORMATTING**: Font: Open Sans, Size: Unassigned/Default, Bold: True, Color: `#FFFFFF` (White), Align: Left  
→ **RISK**: LOW  

---

### FIELD 5: PREPARED_BY
→ **LOCATION**: Cover Page — Values Floating Text Box (`w:txbxContent` in `mc:Choice` P#050 and `mc:Fallback` P#067)  
→ **EXACT XML PATH**: `//w:body//mc:Choice//wps:wsp//w:txbxContent//w:p[50]` & `//w:body//mc:Fallback//v:textbox//w:txbxContent//w:p[67]`  
→ **CURRENT VALUE**: `"Ajmal Roshan"`  
→ **EDIT METHOD**: Replace Run 0 text in Choice and Fallback XML nodes.  
→ **FORMATTING**: Font: Open Sans, Size: Unassigned/Default, Bold: True, Color: `#FFFFFF` (White), Align: Left  
→ **RISK**: LOW  

---

### FIELD 6: GREETING_CONTACT_NAME
→ **LOCATION**: Page 2 — Body Paragraph P#087  
→ **EXACT XML PATH**: `//w:body//w:p[87]`  
→ **CURRENT VALUE**: `"Dear Mr. Amrish,"`  
→ **EDIT METHOD**: Replace Run 0 text with formatted greeting: `Dear {contact_name},`.  
→ **FORMATTING**: Font: Open Sans, Size: 12.0pt, Bold: False, Color: `#404040`, Align: Both  
→ **RISK**: LOW  

---

### FIELD 7: INTRO_CUSTOMER_NAME
→ **LOCATION**: Page 2 — Body Paragraph P#088  
→ **EXACT XML PATH**: `//w:body//w:p[88]/w:r[1]`  
→ **CURRENT VALUE**: `"M/S CARA JEWELLERS FZC"`  
→ **EDIT METHOD**: Target Run 1 text replacement inside P#088.  
→ **FORMATTING**: Font: Open Sans, Size: 12.0pt, Bold: False, Color: `#404040`, Align: Both  
→ **RISK**: LOW  

---

### FIELD 8: INTRO_QUANTITY
→ **LOCATION**: Page 2 — Body Paragraph P#088  
→ **EXACT XML PATH**: `//w:body//w:p[88]/w:r[2]`  
→ **CURRENT VALUE**: `" for 03 vehicles, along with the terms and conditions outlined below:"`  
→ **EDIT METHOD**: Replace quantity substring (e.g., `03 vehicles`) within Run 2 text.  
→ **FORMATTING**: Font: Open Sans, Size: 12.0pt, Bold: False, Color: `#404040`, Align: Both  
→ **RISK**: LOW  

---

### FIELD 9: HARDWARE_QUANTITY
→ **LOCATION**: Page 2 — Quotation Table (Table 0, Row 1, Cell 2)  
→ **EXACT XML PATH**: `//w:body//w:tbl[0]/w:tr[1]/w:tc[2]/w:p[0]/w:r[0]`  
→ **CURRENT VALUE**: `"01"`  
→ **EDIT METHOD**: Replace cell paragraph Run 0 text with formatted quantity string.  
→ **FORMATTING**: Font: Open Sans, Size: 11.5pt, Bold: False, Color: `#404040`, Align: Center  
→ **RISK**: LOW  

---

### FIELD 10: HARDWARE_UNIT_PRICE
→ **LOCATION**: Page 2 — Quotation Table (Table 0, Row 1, Cell 3)  
→ **EXACT XML PATH**: `//w:body//w:tbl[0]/w:tr[1]/w:tc[3]/w:p[0]`  
→ **CURRENT VALUE**: `"00.00"`  
→ **EDIT METHOD**: Set Run 0 text to formatted unit price and clear Run 1 text.  
→ **FORMATTING**: Font: Open Sans, Size: 11.5pt, Bold: False, Color: `#404040`, Align: Right  
→ **RISK**: LOW  

---

### FIELD 11: HARDWARE_TOTAL
→ **LOCATION**: Page 2 — Quotation Table (Table 0, Row 1, Cell 4)  
→ **EXACT XML PATH**: `//w:body//w:tbl[0]/w:tr[1]/w:tc[4]/w:p[0]`  
→ **CURRENT VALUE**: `"00.00"`  
→ **EDIT METHOD**: Set Run 0 text to formatted line total and clear Run 1 text.  
→ **FORMATTING**: Font: Open Sans, Size: 11.5pt, Bold: False, Color: `#404040`, Align: Right  
→ **RISK**: LOW  

---

### FIELD 12: SUBSCRIPTION_QUANTITY
→ **LOCATION**: Page 2 — Quotation Table (Table 0, Row 2, Cell 2)  
→ **EXACT XML PATH**: `//w:body//w:tbl[0]/w:tr[2]/w:tc[2]/w:p[0]/w:r[0]`  
→ **CURRENT VALUE**: `"01"`  
→ **EDIT METHOD**: Replace Run 0 text with formatted quantity string.  
→ **FORMATTING**: Font: Open Sans, Size: 11.5pt, Bold: False, Color: `#404040`, Align: Center  
→ **RISK**: LOW  

---

### FIELD 13: SUBSCRIPTION_UNIT_PRICE
→ **LOCATION**: Page 2 — Quotation Table (Table 0, Row 2, Cell 3)  
→ **EXACT XML PATH**: `//w:body//w:tbl[0]/w:tr[2]/w:tc[3]/w:p[0]/w:r[0]`  
→ **CURRENT VALUE**: `"00.00"`  
→ **EDIT METHOD**: Replace Run 0 text with formatted unit price.  
→ **FORMATTING**: Font: Open Sans, Size: 11.5pt, Bold: False, Color: `#404040`, Align: Right  
→ **RISK**: LOW  

---

### FIELD 14: SUBSCRIPTION_TOTAL
→ **LOCATION**: Page 2 — Quotation Table (Table 0, Row 2, Cell 4)  
→ **EXACT XML PATH**: `//w:body//w:tbl[0]/w:tr[2]/w:tc[4]/w:p[0]/w:r[0]`  
→ **CURRENT VALUE**: `"00.00"`  
→ **EDIT METHOD**: Replace Run 0 text with formatted line total.  
→ **FORMATTING**: Font: Open Sans, Size: 11.5pt, Bold: False, Color: `#404040`, Align: Right  
→ **RISK**: LOW  

---

### FIELD 15: SUBTOTAL
→ **LOCATION**: Page 2 — Quotation Table (Table 0, Row 3, Cell 4)  
→ **EXACT XML PATH**: `//w:body//w:tbl[0]/w:tr[3]/w:tc[4]/w:p[0]`  
→ **CURRENT VALUE**: `"00.00"`  
→ **EDIT METHOD**: Set Run 0 text to subtotal amount and clear Run 1 text.  
→ **FORMATTING**: Font: Open Sans, Size: 11.5pt, Bold: True, Color: `#404040`, Align: Right  
→ **RISK**: LOW  

---

### FIELD 16: VAT
→ **LOCATION**: Page 2 — Quotation Table (Table 0, Row 4, Cell 4)  
→ **EXACT XML PATH**: `//w:body//w:tbl[0]/w:tr[4]/w:tc[4]/w:p[0]`  
→ **CURRENT VALUE**: `"00.00"`  
→ **EDIT METHOD**: Set Run 0 text to VAT amount and clear Runs 1, 2, 3.  
→ **FORMATTING**: Font: Open Sans, Size: 11.5pt, Bold: True, Color: `#404040`, Align: Right  
→ **RISK**: LOW  

---

### FIELD 17: GRAND_TOTAL
→ **LOCATION**: Page 2 — Quotation Table (Table 0, Row 5, Cell 4)  
→ **EXACT XML PATH**: `//w:body//w:tbl[0]/w:tr[5]/w:tc[4]/w:p[0]`  
→ **CURRENT VALUE**: `"00.00"`  
→ **EDIT METHOD**: Set Run 0 text to grand total amount and clear Runs 1, 2, 3.  
→ **FORMATTING**: Font: Open Sans, Size: 11.5pt, Bold: True, Color: `#404040`, Align: Right  
→ **RISK**: LOW  

---

### FIELD 18: RENEWAL_AMOUNT
→ **LOCATION**: Page 2 — Below Quotation Table (Body Paragraph P#119)  
→ **EXACT XML PATH**: `//w:body//w:p[119]/w:r[3]`  
→ **CURRENT VALUE**: `"xx"`  
→ **EDIT METHOD**: Replace Run 3 text (`"xx"`) with formatted second-year renewal unit price.  
→ **FORMATTING**: Font: Open Sans, Size: 12.0pt, Bold: False, Color: `#404040`, Align: Left  
→ **RISK**: LOW  

---

## 2. COVER PAGE LABELS VS VALUES STRUCTURAL AUDIT

- **Labels Box**: Housed inside Shape 1 (`wps:wsp` / `v:textbox`). Contains static text labels:
  - `Reference No:` (P#002 / P#024)
  - `Date:` (P#003 / P#025)
  - `To:` (P#004 / P#026)
  - `Attn:` (P#005 / P#027)
  - `Prepared by:` (P#006 / P#028)
- **Values Box**: Housed inside Shape 2 (`wps:wsp` / `v:textbox`). Contains dynamic values:
  - `REFERENCE_NUMBER` (P#046 / P#063)
  - `DATE` (P#047 / P#064)
  - `CUSTOMER_NAME` (P#048 / P#065)
  - `CONTACT_NAME` (P#049 / P#066)
  - `PREPARED_BY` (P#050 / P#067)
- **Conclusion**: Labels and values are completely decoupled in separate floating text box shapes. Dynamic value replacement mutates only Shape 2 text nodes without modifying Shape 1 labels.

---

## 3. CUSTOMER NAME WRAPPING AUDIT

- **Container**: Floating Text Box (Shape 2)
- **Box Width**: ~3500 twips (~2.43 inches)
- **Line Spacing**: 1.0 (Single)
- **Font / Size**: Open Sans, 11pt, Bold: True, Color: White (`#FFFFFF`)
- **Wrapping Behavior**: Word renders natural text wrapping within the text box boundaries.
- **Vertical Expansion**: The text box expands vertically downwards. When `CUSTOMER_NAME` wraps onto 2 or 3 lines (e.g. `XTRA HYGIENIC PAPER MANUFACTURING`), subsequent paragraphs (`Attn`, `Prepared by`) shift downwards naturally without overlapping or requiring arbitrary font size scaling.

---

## 4. QUOTATION TABLE AUDIT

- **Table Index**: 0 (Main Quotation Table on Page 2)
- **Dimensions**: 6 Rows × 5 Columns
- **Column Widths (twips)**: `[620, 5780, 1120, 1460, 1560]` (`[0.43", 4.01", 0.78", 1.01", 1.08"]`)
- **Row Breakdown**:
  - `Row 0` (Header): Shading `8DB3E2` (Light Blue), Bold Text, 12pt
  - `Row 1` (Hardware Item): Shading `DDEBF7` (Very Light Blue Tint), 11.5pt
  - `Row 2` (Subscription Item): Shading `auto` (White background), 11.5pt
  - `Row 3` (Subtotal): Shading `DDEBF7`, Bold Text, 11.5pt
  - `Row 4` (VAT 5%): Shading `DDEBF7`, Bold Text, 11.5pt
  - `Row 5` (Total with VAT): Shading `DDEBF7`, Bold Text, 11.5pt

---

## 5. ROW-CLONING CANDIDATE FOR DYNAMIC ROWS

- **Best Candidate**: **Row 1 (Hardware Row)**
- **Justification**: Row 1 contains a complete 5-cell structure with explicit cell widths (`620`, `5780`, `1120`, `1460`, `1560`), cell padding properties, and standard table borders. Deep cloning Row 1's XML node (`<w:tr>`) provides a robust template for inserting dynamic product rows (Driver ID, Immobilizer, Special Discount, Installation) while preserving precise alignment and typography.

---

## 6. STATIC REGIONS

The following document elements are static and MUST NEVER be altered by proposal generation:
1. Cover page background vector artwork & gradient shapes (`v:shape` / `wps:wsp`)
2. Header and footer artwork and logos (`word/header1.xml`, `word/footer1.xml`)
3. Page 2 introductory overview & software product description
4. Table 1 (Delivery Time, Payment Terms, Payment Options, Warranty, Customer Support, Validity)
5. Technical Hardware Specifications (Teltonika FMC130 device specifications on Page 3)
6. Terms & Conditions and Signature Lines (Confirmation and Acceptance)
7. System Benefits & Clientele showcase on Pages 4-5
