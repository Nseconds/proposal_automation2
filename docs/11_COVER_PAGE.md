# 11 Cover Page

## 1. Cover Page Layout & Inset Mechanics

The cover page is defined in paragraph `P#000` inside `word/document.xml`. It hosts floating text boxes, DrawingML text frames, and VML shapes that hold key dynamic fields:

- **Reference Number**: Target paragraph starting with `CARA_4763` (Choice P#046 & Fallback P#063).
- **Proposal Date**: Target paragraph ending with `September 2026` (Choice P#047 & Fallback P#064).
- **Client / Customer Name**: Target paragraph with initial text `CARA JEWELLERS FZC` (`P#000`).
- **Label Box "To:"**: Label alignment paragraph.
- **Attention / Contact Name**: Target paragraph with initial text `Mr. Amrish` (Choice P#049 & Fallback P#066).
- **Prepared By / Sales Rep**: Target paragraph with initial text `Ajmal Roshan` (Choice P#050 & Fallback P#067).

---

## 2. DrawingML / VML Dual Shape Architecture

Microsoft Word uses dual-representation elements (`<mc:AlternateContent>`) containing:
- `<mc:Choice>`: Modern DrawingML shape syntax (`wps:wsp`).
- `<mc:Fallback>`: Legacy VML shape syntax (`v:shape`).

Both choices must be updated in sync to ensure identical visual appearance across Word 2013, Word 2016, Word 2021, Office 365, and LibreOffice.

### Text Box Height & Inset Capacity Fixes
To prevent multi-line customer names from being vertically clipped at the bottom of the shape container:
```python
# 1. Zero out DrawingML bodyPr insets and anchor to top
for b in root.xpath('//*[local-name()="bodyPr"]'):
    b.set("tIns", "0")
    b.set("bIns", "0")
    b.set("anchor", "t")

# 2. Expand VML shape height from 123pt/130pt to 180pt
for shape in root.xpath('//*[local-name()="shape"]'):
    style = shape.get("style", "")
    if "height:" in style:
        style_new = (
            style.replace("height:123pt", "height:180pt")
            .replace("height:130.25pt", "height:180pt")
            .replace("height:112.8pt", "height:180pt")
            .replace("v-text-anchor:bottom", "v-text-anchor:top")
        )
        shape.set("style", style_new)

# 3. Expand DrawingML extent height capacity (cy=9500)
for wsp in root.xpath('//*[local-name()="wsp"]'):
    for ext in wsp.xpath('.//*[local-name()="ext"]'):
        if ext.get("cy") in ["6332", "6336"]:
            ext.set("cy", "9500")
```

---

## 3. Multiline Customer Name Wrapping (`_format_customer_name_paragraph`)

When a customer name exceeds 20 characters per line, `_format_customer_name_paragraph()` wraps it cleanly into multiple text runs separated by `<w:br/>` tags, applying 10pt Open Sans Bold White formatting:

```python
def _format_customer_name_paragraph(p, customer_name: str) -> int:
    ...
    # Wraps long company names into <= 20 char lines separated by <w:br/>
    # Returns the total line count (n_lines)
```

### Label Box Synchronizer (`_sync_to_label_paragraph`)
To keep the left-hand `"To:"` label box aligned vertically with a multi-line customer name on the right, `_sync_to_label_paragraph(p, n_lines)` inserts matching `<w:br/>` break elements into the `"To:"` label paragraph:

```python
def _sync_to_label_paragraph(p, n_lines: int) -> None:
    ...
    if n_lines > 1:
        for _ in range(n_lines - 1):
            etree.SubElement(r, f"{{{W_NS}}}br")
```
