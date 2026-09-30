# 20 How to Change Pricing

## 1. Modifying Pricing Logic

Pricing logic resides in two primary files:
- **Calculation Rules**: [`app/calculator.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/calculator.py)
- **Formatting Rules**: [`app/formatter.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/formatter.py)

---

## 2. Checklist for Pricing Modifications

1. **Changing VAT Rate**:
   Update `vat_rate` in [`config/settings.json`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/config/settings.json):
   ```json
   {
     "vat_rate": 0.05
   }
   ```
2. **Adding New Discount Types**:
   Update `line_total()` in [`app/calculator.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/calculator.py):
   ```python
   if item.item_type in ("discount", "special_promo"):
       return -abs(value)
   ```
3. **Updating Monthly Subscription Breakdown Formula**:
   Update `format_monthly_subscription()` in [`app/formatter.py`](file:///c:/Users/muham/Desktop/proposal-automation-working-full/proposal-automation-working/app/formatter.py). Remember to preserve the **two-decimal truncation** rule (`math.floor(monthly_raw * 100.0) / 100.0`).
4. **Testing Price Edge Cases**:
   Run unit tests covering `quantity = 0`, `quantity = 1`, discounts, optional items, explicit item quantities, subtotal zero-flooring, and 5% VAT calculations.
