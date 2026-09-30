# 08 Pricing Engine

## 1. Calculation Logic & Formulae

The pricing engine is implemented in [`app/calculator.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/calculator.py).

### Line Total Calculation (`line_total`)
```python
def line_total(item: QuotationItem) -> float:
    if not item.included:
        return 0.0

    value = item.quantity * item.unit_price
    if item.item_type == "discount":
        return -abs(value)
    return value
```

### Subtotal, VAT, and Total Calculation (`calculate`)
```python
def calculate(items: list[QuotationItem]) -> CalculationResult:
    subtotal = round(sum(line_total(item) for item in items), 2)
    if subtotal < 0:
        subtotal = 0.0

    vat = round(subtotal * VAT_RATE, 2)
    total = round(subtotal + vat, 2)

    return CalculationResult(
        subtotal=subtotal,
        vat=vat,
        total=total,
    )
```

Where `VAT_RATE` is loaded from [`config/settings.json`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/config/settings.json) (Default: `0.05` / 5%).

---

## 2. Formatting Rules & Two-Decimal Truncation

Financial values are formatted by functions in [`app/formatter.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/formatter.py):

### Standard Money Formatter (`format_money`)
Formats numeric amounts with thousands separators and exactly two decimal places:
- `280` -> `"280.00"`
- `1140` -> `"1,140.00"`
- `57` -> `"57.00"`

### Monthly Subscription Display Formatter (`format_monthly_subscription`)

```
CRITICAL RULE: TWO-DECIMAL TRUNCATION (FLOORING) FOR MONTHLY DISPLAY
-----------------------------------------------------------------------
Monthly subscription breakdown is calculated as: annual_price / 12.0
The result MUST be truncated (floored) to 2 decimal places, NOT rounded.
```

Code implementation:
```python
def format_monthly_subscription(annual_price: float | int | str | None) -> str:
    if annual_price is None or annual_price == "":
        return "0.00"
    try:
        num = float(annual_price)
        monthly_raw = num / 12.0
        truncated = math.floor(monthly_raw * 100.0) / 100.0
        return f"{truncated:.2f}"
    except (ValueError, TypeError):
        return "0.00"
```

**Examples**:
- `320` -> $320 / 12 = 26.6666...$ -> **`"26.66"`** (Standard `round()` would produce `26.67`, which is INCORRECT per business specification).
- `290` -> $290 / 12 = 24.1666...$ -> **`"24.16"`**.
