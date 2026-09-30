# 24 Change History

## Chronological Technical History of Major Fixes

### 1. Parser Multiline Customer Name & Boundary Lock
- **Problem**: Multi-line customer names were bleeding into subsequent field labels, causing `Attn` or `Region` to capture company name continuation lines.
- **Root Cause**: Unbound string splitting on newline characters without label recognition state tracking.
- **Fix**: Implemented block state machine (`_parse_raw_blocks`) and field boundary validator (`_validate_field_boundaries`) in [`app/parser.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/parser.py).
- **Regression Protection**: Added [`tests/test_multiline_customer_field.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/tests/test_multiline_customer_field.py).

---

### 2. Cover Top Margin & Duplicate Header Exposure Fix
- **Problem**: Generated DOCX exposed a duplicate header graphic layer on the cover page.
- **Root Cause**: Cover paragraph `P#000` was inheriting body section top margin (`2960 twips`), pushing artwork downward and exposing underlying header layers.
- **Fix**: Created explicit Section 1 attached to `P#000` with `top="1440"` twips in [`app/templates/locator_lite.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/templates/locator_lite.py#L436-L471).
- **Regression Protection**: Added XML section margin assertions in [`tests/test_locator_lite_xml_integrity.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/tests/test_locator_lite_xml_integrity.py).

---

### 3. Hardware Specification Empty Paragraph Gap Fix
- **Problem**: Hardware Specification section was starting with a large blank gap on page 4.
- **Root Cause**: Residual empty spacer paragraphs (`<w:p/>`) between Software Specs and Hardware Specs.
- **Fix**: Added empty spacer paragraph stripper in [`app/templates/locator_lite.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/templates/locator_lite.py#L532-L559).
- **Regression Protection**: Added [`tests/test_hardware_gap_regression.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/tests/test_hardware_gap_regression.py).

---

### 4. Terms & Conditions Spacing & Page Isolation Fix
- **Problem**: Terms & Conditions section was drifting across page boundaries depending on quotation table row count.
- **Root Cause**: Missing pageBreakBefore property and residual empty spacer paragraphs.
- **Fix**: Added explicit `pageBreakBefore` injection and spacer cleanup in [`app/templates/locator_lite.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/templates/locator_lite.py#L560-L586) and [`app/section_isolation.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/section_isolation.py#L212-L273).
- **Regression Protection**: Added [`tests/test_terms_gap_regression.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/tests/test_terms_gap_regression.py).

---

### 5. Benefits Section 2019 Twips Geometry Resolution
- **Problem**: Benefits page content was either overlapping header artwork (`top=1440`) or overflowing onto continuation pages (`top=2960`).
- **Root Cause**: Header artwork vertical clearance requirement differed from standard body pages.
- **Fix**: Derived Section 3 geometry with `top="2019"` twips ($100.95 \text{ pt}$) in [`app/section_isolation.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/section_isolation.py#L147-L165).
- **Regression Protection**: Added `test_benefits_section_top_margin_xml` in [`tests/test_section_isolation.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/tests/test_section_isolation.py#L172-L241).

---

### 6. Approved Static "Our Clientele" Final Page Assembly
- **Problem**: Dynamic rendering of the final "Our Clientele" page caused text reflow and white box masking artifacts over the blue footer banner.
- **Root Cause**: Complex vector image layers inside approved reference PDF were distorted during dynamic DOCX reflow.
- **Fix**: Implemented direct approved static PDF page assembly and PyMuPDF image replacement in [`app/pdf_page_assembler.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/pdf_page_assembler.py).
- **Regression Protection**: Added [`tests/test_pdf_assembler.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/tests/test_pdf_assembler.py).
