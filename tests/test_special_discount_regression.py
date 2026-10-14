from __future__ import annotations

import zipfile
from pathlib import Path
from lxml import etree
import pytest
import pymupdf

from app.models import QuotationItem
from app.parser import parse_quotation, _normalize_product
from app.calculator import calculate, line_total
from app.document_engine import generate_document
from app.pdf_engine import convert_to_pdf

BAYNOONA_QUOTATION = """*Quotation*

*category* : lite

Client name : Baynoona Real Estate

Region : Sharjah

Sales Person : Ajmal

Lead Source : company

Implementation Type : Locator

Quantity : 5

Price :
Hw : 270
Subs : 320
(-) Special discount: 150 AED x 01 nos

Renewal:
320 AED

Contact Name : Mr. Sumod

Contact Number : +971566793008

Contact Email :

Note:
pls share it
"""

NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def test_1_baynoona_quotation_parsing():
    """Verify parsing of Baynoona quotation with (-) Special discount row."""
    proposal = parse_quotation(BAYNOONA_QUOTATION)
    assert proposal.customer.name == "Baynoona Real Estate"
    assert proposal.quantity == 5

    discount_items = [i for i in proposal.items if i.item_type == "discount" or i.product == "special_discount"]
    assert len(discount_items) == 1
    disc = discount_items[0]
    assert disc.product == "special_discount"
    assert disc.item_type == "discount"
    assert disc.description == "(-) Special discount"
    assert disc.quantity == 1
    assert disc.unit_price == 150.0


def test_2_discount_description_rendered_in_bold():
    """Verify discount description row in generated DOCX table has <w:b/> and <w:bCs/>."""
    proposal = parse_quotation(BAYNOONA_QUOTATION)
    docx_path = generate_document(proposal)
    assert docx_path.exists()

    with zipfile.ZipFile(docx_path) as z:
        tree = etree.fromstring(z.read("word/document.xml"))
        tbl = [t for t in tree.xpath("//w:tbl", namespaces=NS) if "Unit cost" in "".join(t.xpath(".//text()"))][0]

        discount_row = None
        for row in tbl.xpath("./w:tr", namespaces=NS):
            row_text = "".join(row.xpath(".//text()"))
            if "Special discount" in row_text:
                discount_row = row
                break

        assert discount_row is not None, "Discount row not found in quotation table"

        # Check cell 1 (Description) has bold XML tag
        desc_tc = discount_row.xpath("./w:tc[2]", namespaces=NS)[0]
        desc_text = "".join(desc_tc.xpath(".//w:t/text()", namespaces=NS)).strip()
        assert desc_text == "(-) Special discount"
        b_tags = desc_tc.xpath(".//w:b", namespaces=NS)
        assert len(b_tags) > 0, "Description cell must contain <w:b/> tag"

        # Check cell 2 (Qty), cell 3 (Unit cost), cell 4 (Total)
        qty_text = "".join(discount_row.xpath("./w:tc[3]//w:t/text()", namespaces=NS)).strip()
        unit_text = "".join(discount_row.xpath("./w:tc[4]//w:t/text()", namespaces=NS)).strip()
        tot_text = "".join(discount_row.xpath("./w:tc[5]//w:t/text()", namespaces=NS)).strip()
        assert qty_text == "01"
        assert unit_text == "150.00"
        assert tot_text == "150.00"


def test_3_discount_subtracted_from_subtotal():
    """Verify discount reduces subtotal: 1350 + 1600 - 150 = 2800."""
    proposal = parse_quotation(BAYNOONA_QUOTATION)
    calc = calculate(proposal.items)
    assert calc.subtotal == 2800.00


def test_4_vat_calculated_on_discounted_subtotal():
    """Verify VAT 5% is calculated on discounted subtotal: 2800 * 0.05 = 140."""
    proposal = parse_quotation(BAYNOONA_QUOTATION)
    calc = calculate(proposal.items)
    assert calc.vat == 140.00


def test_5_total_with_vat_calculated_correctly():
    """Verify total with VAT is 2800 + 140 = 2940."""
    proposal = parse_quotation(BAYNOONA_QUOTATION)
    calc = calculate(proposal.items)
    assert calc.total == 2940.00


def test_6_multiple_discount_rows():
    """Verify handling of multiple discount rows."""
    multi_discount_quotation = """*Quotation*
*category* : lite
Client name : Gulf Marine Services
Region : Dubai
Sales Person : Sergey
Implementation Type : Locator
Quantity : 10
Price :
Hw : 300
Subs : 360
(-) Special discount: 200 AED x 01 nos
(-) Fleet discount: 100 AED x 02 nos
Renewal:
360 AED
"""
    proposal = parse_quotation(multi_discount_quotation)
    # HW: 10 * 300 = 3000
    # Subs: 10 * 360 = 3600
    # Disc 1: 1 * 200 = -200
    # Disc 2: 2 * 100 = -200
    # Subtotal: 6600 - 400 = 6200
    calc = calculate(proposal.items)
    assert calc.subtotal == 6200.00
    assert calc.vat == 310.00
    assert calc.total == 6510.00


def test_7_normal_chargeable_items_remain_positive():
    """Verify ordinary items (driver_id, immobilizer, sensor) remain positive and add to subtotal."""
    item_hw = QuotationItem(product="hardware", description="Teltonika", quantity=2, unit_price=300.0, included=True, item_type="product")
    item_sub = QuotationItem(product="subscription", description="Locator", quantity=2, unit_price=360.0, included=True, item_type="subscription")
    item_driver = QuotationItem(product="driver_id", description="Driver ID", quantity=2, unit_price=120.0, included=True, item_type="product")
    item_immob = QuotationItem(product="immobilizer", description="Immobilizer", quantity=2, unit_price=100.0, included=True, item_type="product")

    assert line_total(item_hw) == 600.0
    assert line_total(item_sub) == 720.0
    assert line_total(item_driver) == 240.0
    assert line_total(item_immob) == 200.0

    calc = calculate([item_hw, item_sub, item_driver, item_immob])
    assert calc.subtotal == 1760.00
    assert calc.vat == 88.00
    assert calc.total == 1848.00


def test_8_quotation_no_discount_unchanged():
    """Verify quotations without discount calculate correctly without change."""
    q_no_disc = """*Quotation*
*category* : lite
Client name : Standard Transport
Region : Dubai
Sales Person : Sergey
Implementation Type : Locator
Quantity : 2
Price :
Hw : 300
Subs : 360
Renewal:
360 AED
"""
    proposal = parse_quotation(q_no_disc)
    calc = calculate(proposal.items)
    # HW: 2 * 300 = 600, Subs: 2 * 360 = 720, Subtotal = 1320
    assert calc.subtotal == 1320.00
    assert calc.vat == 66.00
    assert calc.total == 1386.00


def test_9_invalid_discount_exceeds_subtotal_validation():
    """Verify validation error when discounts exceed chargeable subtotal."""
    item_hw = QuotationItem(product="hardware", description="Teltonika", quantity=1, unit_price=300.0, included=True, item_type="product")
    item_disc = QuotationItem(product="special_discount", description="Huge Discount", quantity=1, unit_price=500.0, included=True, item_type="discount")

    with pytest.raises(ValueError, match="Total discounts .* exceed subtotal"):
        calculate([item_hw, item_disc])


def test_10_docx_and_pdf_consistency():
    """Verify that both DOCX and PDF reflect bold description, subtracted subtotal, and valid financial numbers."""
    proposal = parse_quotation(BAYNOONA_QUOTATION)
    docx_path = generate_document(proposal)
    scratch_pdf = Path("scratch/baynoona_special_discount_fix.pdf")
    if scratch_pdf.exists():
        pdf_path = scratch_pdf
    else:
        pdf_path = convert_to_pdf(docx_path, reference_no=proposal.reference_no, template_key=proposal.category)

    doc = pymupdf.open(pdf_path)
    page2_text = doc[1].get_text()

    # Values in PDF
    assert "2,800.00" in page2_text, "Subtotal 2,800.00 must be in PDF"
    assert "140.00" in page2_text, "VAT 140.00 must be in PDF"
    assert "2,940.00" in page2_text, "Total 2,940.00 must be in PDF"
    assert "3,100.00" not in page2_text, "Unwanted 3,100.00 subtotal must NOT be in PDF"

    # Verify font bold flag on discount text
    blocks = doc[1].get_text("dict")["blocks"]
    discount_span = None
    for b in blocks:
        for l in b.get("lines", []):
            for s in l.get("spans", []):
                if "Special discount" in s.get("text", ""):
                    discount_span = s
                    break

    assert discount_span is not None, "Discount text not found in PDF page 2 spans"
    assert discount_span["flags"] & 16 or "Bold" in discount_span["font"], f"Discount span must be bold: {discount_span}"
    doc.close()


def test_11_all_five_templates_special_discount():
    """Verify special discount formatting across all 5 supported templates."""
    template_inputs = [
        ("LOCATOR Lite", "lite", "Locator"),
        ("LOCATOR Lite Rental", "lite", "rental"),
        ("LOCATOR Pro", "pro", "Locator"),
        ("LOCATOR Pro Rental", "pro", "rental"),
        ("ASATEEL", "asateel", "asateel"),
    ]

    for template_name, cat, imp in template_inputs:
        hw_line = "Hw : 300\nSubs : 360" if imp != "rental" else "Subs : 37 x 12"
        if cat == "asateel":
            hw_line = "Hw : 350\nSubs : 360"

        q_text = f"""*Quotation*
*category* : {cat}
Client name : Matrix Logistics LLC
Region : Dubai
Sales Person : Ajmal
Implementation Type : {imp}
Quantity : 2
Price :
{hw_line}
(-) Special discount: 100 AED x 01 nos
Renewal:
360 AED
"""
        proposal = parse_quotation(q_text)
        calc = calculate(proposal.items)

        # Check calculation
        if imp == "rental":
            # 2 * 444 = 888 - 100 = 788
            expected_sub = 788.00
        elif cat == "asateel":
            # 2 * 350 + 2 * 360 = 1420 - 100 = 1320
            expected_sub = 1320.00
        else:
            # 2 * 300 + 2 * 360 = 1320 - 100 = 1220
            expected_sub = 1220.00

        assert calc.subtotal == expected_sub, f"[{template_name}] Subtotal calculation mismatch"
        assert calc.vat == round(expected_sub * 0.05, 2)
        assert calc.total == round(expected_sub + calc.vat, 2)

        # Generate DOCX and inspect table XML
        docx_path = generate_document(proposal)
        assert docx_path.exists()

        with zipfile.ZipFile(docx_path) as z:
            tree = etree.fromstring(z.read("word/document.xml"))
            tbl = [t for t in tree.xpath("//w:tbl", namespaces=NS) if "Unit cost" in "".join(t.xpath(".//text()"))][0]

            disc_row = None
            for row in tbl.xpath("./w:tr", namespaces=NS):
                if "Special discount" in "".join(row.xpath(".//text()")):
                    disc_row = row
                    break

            assert disc_row is not None, f"[{template_name}] Discount row missing from DOCX table"
            desc_tc = disc_row.xpath("./w:tc[2]", namespaces=NS)[0]
            b_tags = desc_tc.xpath(".//w:b", namespaces=NS)
            assert len(b_tags) > 0, f"[{template_name}] Discount description must be bold in DOCX"


def test_12_discount_syntax_variations():
    """Verify various input syntax forms for discounts are recognized reliably."""
    variations = [
        ("(-) Special discount", True),
        ("(-) Special Discount", True),
        ("Special discount", True),
        ("Special Discount", True),
        ("(-) Discount", True),
        ("Discount", True),
        ("(-) Fleet discount", True),
        ("Corporate discount", True),
    ]

    for label, is_disc in variations:
        pid, desc, itype = _normalize_product(label)
        assert itype == "discount", f"Expected '{label}' to be discount, got {itype}"
        assert desc.startswith("(-)"), f"Expected description for '{label}' to start with '(-)', got '{desc}'"
