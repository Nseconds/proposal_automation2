# 06 Parser

## 1. Parser Architecture & Entry Point

The quotation parser is implemented in [`app/parser.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/parser.py). The primary entry point is `parse_quotation(text: str) -> ProposalData`.

```python
def parse_quotation(text: str) -> ProposalData:
    if not text or not text.strip():
        raise ValueError("Quotation input is empty.")

    fields, price_lines = _parse_raw_blocks(text)
    ...
```

---

## 2. Block Parser State Machine (`_parse_raw_blocks`)

The parser separates input into non-pricing metadata fields and pricing line items:

```python
def _parse_raw_blocks(text: str) -> tuple[dict[str, str], list[str]]:
    normalized_text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.strip() for line in normalized_text.splitlines()]

    field_blocks: dict[str, list[str]] = {}
    price_lines: list[str] = []
    current_field: str | None = None
    in_price_section = False

    for line in lines:
        if not line:
            continue

        if ":" in line:
            left, right = line.split(":", 1)
            recognized = _is_recognized_label(left)

            if recognized == "price":
                in_price_section = True
                current_field = None
                if right.strip():
                    price_lines.append(right.strip())
                continue

            if recognized in {"hardware_price", "subscription_price"} or _is_product_line(left, right):
                price_lines.append(line)
                current_field = None
                continue

            if recognized is not None:
                in_price_section = False
                current_field = recognized
                if recognized not in field_blocks:
                    field_blocks[recognized] = []
                if right.strip():
                    field_blocks[recognized].append(right.strip())
                continue

        # Continuation lines (e.g. multi-line customer name)
        if in_price_section:
            price_lines.append(line)
        elif current_field is not None:
            field_blocks[current_field].append(line)
```

---

## 3. Product Normalization & Catalog Mapping (`_parse_price_lines`)

Pricing lines are matched against catalog entries in [`config/products.json`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/config/products.json):

1. **Hardware & Subscription**: Fixed quantity matching main proposal vehicle count.
2. **Discount Items**: Automatically recognized by alias (e.g. `special discount`, `discount`) and assigned `item_type = "discount"`, `quantity = 1`.
3. **Optional Items**: Recognized by regex `\boptional\b` and marked `optional = True`, `included = False`.
4. **Explicit Quantities**: Extracted via pattern `(\d+)\s*(?:nos|pcs|x)` (e.g. `Driver id : 55 aed x 10 nos` -> `quantity = 10`).
