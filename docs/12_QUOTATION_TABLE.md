# 12 Quotation Table

## 1. Table Architecture & Static Baseline Rows

The quotation pricing table is located at `Table 0` (`//w:tbl[1]`) inside `word/document.xml`.

The master template includes the following baseline rows:
- **Row 0**: Table Header (`SN`, `Item Description`, `Qty`, `Unit Cost (AED)`, `Total (AED)`)
- **Row 1**: Hardware line item (Teltonika FMC130)
- **Row 2**: Subscription line item (LOCATOR Lite Annual Subscription)
- **Row 3**: Subtotal summary row
- **Row 4**: 5% VAT summary row
- **Row 5**: Total with VAT summary row

---

## 2. Dynamic Row Insertion Logic (`_update_document_xml`)

When additional items (such as `driver_id`, `immobilizer`, `dashcam`, `special_discount`) are present, new rows are dynamically created by deep-cloning Row 1 (`copy.deepcopy(rows[1])`):

```python
extra_items = [item for item in proposal.items if item.product not in ("hardware", "subscription")]
if extra_items and len(rows) > 2:
    import copy
    insertion_point = rows[2]
    for idx, item in enumerate(extra_items, start=3):
        new_tr = copy.deepcopy(rows[1])

        # Enforce minimum row height (540 dxa = 27 pt) and cantSplit
        trPr = new_tr.xpath("./w:trPr", namespaces=NS)
        if trPr:
            for trh in trPr[0].xpath("./w:trHeight", namespaces=NS):
                trPr[0].remove(trh)
            trh = etree.SubElement(trPr[0], f"{{{W_NS}}}trHeight")
            trh.set(f"{{{W_NS}}}val", "540")
            trh.set(f"{{{W_NS}}}hRule", "atLeast")
            if not trPr[0].xpath("./w:cantSplit", namespaces=NS):
                etree.SubElement(trPr[0], f"{{{W_NS}}}cantSplit")

        # Inject values into cell columns
        _set_cell_text(new_tr, 0, f"{idx}", clear_all_extra=True)           # SN
        _set_cell_text(new_tr, 1, desc_text, clear_all_extra=True)         # Description
        _set_cell_text(new_tr, 2, f"{item.quantity:02d}", clear_all_extra=True) # Qty
        _set_cell_text(new_tr, 3, format_money(item.unit_price), clear_all_extra=True) # Unit Price
        _set_cell_text(new_tr, 4, tot_str, clear_all_extra=True)           # Total Price

        insertion_point.addnext(new_tr)
        insertion_point = new_tr
```

---

## 3. Cell Text Insertion Helper (`_set_cell_text`)

To preserve cell padding, width properties (`w:tcW`), and border styles, `_set_cell_text()` targets the primary `<w:t>` node inside the first paragraph of the specified column cell index:

```python
def _set_cell_text(tr, col_idx: int, text: str, clear_runs: list[int] | None = None, clear_all_extra: bool = False) -> None:
    tcs = tr.xpath("./w:tc", namespaces=NS)
    if col_idx >= len(tcs):
        return
    tc = tcs[col_idx]
    ps = tc.xpath("./w:p", namespaces=NS)
    ...
```
