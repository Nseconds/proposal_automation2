import zipfile
from pathlib import Path
from lxml import etree
import pytest

from app.formatter import format_monthly_value, format_monthly_subscription, format_money
from app.parser import parse_quotation
from app.calculator import calculate
from app.document_engine import generate_document

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}


def test_format_monthly_value_precision_rules():
    """Verify display precision formatting rules for calculated monthly values."""
    cases = [
        (26, "26"),
        (26.0, "26"),
        ("26.00", "26"),
        (26.6, "26.6"),
        ("26.60", "26.6"),
        (26.64, "26.64"),
        (26.65, "26.65"),
        (26.666, "26.7"),
        (26.6666667, "26.7"),
        (26.123456, "26.1"),
        (30.25, "30.25"),
        (30.256, "30.3"),
    ]
    for val, expected in cases:
        assert format_monthly_value(val) == expected, f"Failed for val={val!r}: got {format_monthly_value(val)!r}, expected {expected!r}"


def test_format_monthly_subscription_annual_prices():
    """Verify format_monthly_subscription for various annual price inputs."""
    assert format_monthly_subscription(320) == "26.7"       # 320 / 12 = 26.6666... -> 26.7
    assert format_monthly_subscription(319.68) == "26.64"   # 319.68 / 12 = 26.64 -> 26.64
    assert format_monthly_subscription(363) == "30.25"      # 363 / 12 = 30.25 -> 30.25
    assert format_monthly_subscription(363.072) == "30.3"   # 363.072 / 12 = 30.256 -> 30.3
    assert format_monthly_subscription(312) == "26"         # 312 / 12 = 26.0 -> 26


def test_end_to_end_monthly_subscription_description(tmp_path: Path):
    """End-to-end verification that annual subscription=320 displays (AED 26.7/month × 12 months) in description.

    Verifies Unit Cost = 320.00 and financial calculations remain unchanged.
    """
    raw = """*Quotation*
Category : Lite
Client Name : PRECISION DISPLAY TEST CUSTOMER
Region: Dubai
Source: Company Lead
Sales person: Ajmal Roshan
Implementation Type: Locator
Qty : 10
Hw : 270
Subs : 320
Renewal pricing : 320
Contact Number: 054 500 4797
Contact Name: Test Contact
Contact Email: test@customer.ae
Note :
"""
    proposal = parse_quotation(raw)
    calc_res = calculate(proposal.items)

    # 1. Verify underlying financial calculations remain UNCHANGED
    sub_item = next(i for i in proposal.items if i.product == "subscription")
    assert sub_item.unit_price == 320.0
    assert format_money(proposal.subscription_price) == "320.00"
    assert format_money(calc_res.subtotal) == "5,900.00"
    assert format_money(calc_res.vat) == "295.00"
    assert format_money(calc_res.total) == "6,195.00"

    # 2. Verify parsed description contains 26.7 (not 26.6666667 or 26.66)
    assert "(AED 26.7/month × 12 months)" in sub_item.description
    assert "26.6666667" not in sub_item.description
    assert "26.66" not in sub_item.description

    # 3. Generate DOCX and inspect DOCX Table 0 subscription description text
    out_docx = generate_document(proposal)
    assert out_docx.exists()

    with zipfile.ZipFile(out_docx, "r") as z:
        doc_xml = z.read("word/document.xml")
    root = etree.fromstring(doc_xml)

    tbl = root.xpath("//w:tbl", namespaces=NS)[0]
    sub_row = tbl.xpath("./w:tr", namespaces=NS)[2]  # Subscription row
    desc_text = "".join(sub_row.xpath("./w:tc[2]//w:t/text()", namespaces=NS))

    assert "(AED 26.7/month × 12 months)" in desc_text
    assert "26.6666667" not in desc_text
    assert "26.66" not in desc_text
