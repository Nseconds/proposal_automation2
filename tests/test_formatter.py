import pytest
from app.formatter import format_money, format_monthly_subscription
from app.parser import parse_quotation
from app.calculator import calculate
from app.document_engine import generate_document


def test_format_money():
    assert format_money(280) == "280.00"
    assert format_money(560) == "560.00"
    assert format_money(1140) == "1,140.00"
    assert format_money(57) == "57.00"
    assert format_money(1197) == "1,197.00"
    assert format_money(280.0) == "280.00"
    assert format_money(1140.5) == "1,140.50"


def test_format_monthly_subscription():
    # Precision display rules
    assert format_monthly_subscription(290) == "24.2"   # 290/12 = 24.166666... -> >2 dec places -> 24.2
    assert format_monthly_subscription(320) == "26.7"   # 320/12 = 26.666666... -> >2 dec places -> 26.7
    assert format_monthly_subscription(300) == "25"     # 300/12 = 25.0 -> <=2 dec places -> 25
    assert format_monthly_subscription(350) == "29.2"   # 350/12 = 29.166666... -> >2 dec places -> 29.2


def test_al_faz_formatting_end_to_end():
    raw = """*Quotation*

Category :  Lite

Client Name : AL FAZ GOODS WHOLESALERS L.L.C

Region: Dubai

Source: Company Lead

Sales person: Umarmukthadh N

Implemantation Type: Locator

Qty : 2  ( FMC 130)
Hw : 280
Sw: 290

Renewal pricing : 290

Contact Number: 054 500 4797
Contact Name: Faisal
Contact Email: info@alfaz.ae

Note :
"""
    proposal = parse_quotation(raw)
    calc_res = calculate(proposal.items)

    assert format_money(proposal.hardware_price) == "280.00"
    assert format_money(proposal.subscription_price) == "290.00"
    assert format_money(calc_res.subtotal) == "1,140.00"
    assert format_money(calc_res.vat) == "57.00"
    assert format_money(calc_res.total) == "1,197.00"

    sub_item = next(i for i in proposal.items if i.product == "subscription")
    assert "(AED 24.2/month × 12 months)" in sub_item.description

    docx_path = generate_document(proposal)
    assert docx_path.exists()
