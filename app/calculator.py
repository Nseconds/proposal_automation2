from __future__ import annotations

from .config import VAT_RATE
from .models import CalculationResult, QuotationItem


def line_total(item: QuotationItem) -> float:
    if not item.included or item.free_of_cost:
        return 0.0

    value = item.quantity * item.unit_price
    if item.item_type == "discount" or item.product == "special_discount":
        return -abs(value)
    return value


def calculate(items: list[QuotationItem]) -> CalculationResult:
    raw_subtotal = sum(line_total(item) for item in items)
    if raw_subtotal < 0:
        raise ValueError(
            f"Total discounts ({abs(raw_subtotal):.2f}) exceed subtotal of chargeable items. "
            "Discounts cannot exceed the sum of chargeable items."
        )
    subtotal = round(raw_subtotal, 2)

    vat = round(subtotal * VAT_RATE, 2)
    total = round(subtotal + vat, 2)

    return CalculationResult(
        subtotal=subtotal,
        vat=vat,
        total=total,
    )
