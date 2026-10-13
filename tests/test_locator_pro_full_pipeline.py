import pytest
import fitz
from pathlib import Path
from app.parser import parse_quotation
from app.calculator import calculate, line_total
from app.template_selector import select_template
from app.document_engine import generate_document
from app.pdf_engine import convert_to_pdf

PRO_QUOTATION_INPUT = """*Quotation*

*category* : pro

Client name : prestige regency car wash services

Region : Dubai

Sales Person : ajmal

Lead Source : company

Implementation Type : locator

Quantity : 6

Price :
Hw : 280
Subs : 360 aed

Renewal:
360

Contact Name : ms.Pamela
Contact Number :+971 52 887 2674
Contact Email :

NotMs.
Pls share it dear"""


def test_locator_pro_full_pipeline():
    # 1. Input parses
    proposal = parse_quotation(PRO_QUOTATION_INPUT)
    assert proposal.category == "pro"
    assert proposal.implementation_type == "locator"

    # 2. Template selection
    template_key, template_path = select_template(proposal.category, proposal.implementation_type)
    assert template_key == "LOCATOR Pro"
    assert "LOCATOR Pro" in template_path.name

    # 3. Customer & Contact correct
    assert proposal.customer.name == "prestige regency car wash services"
    assert proposal.customer.region == "Dubai"
    assert proposal.sales_person == "ajmal"
    assert proposal.lead_source == "company"
    assert proposal.customer.contact_name == "ms.Pamela"
    assert proposal.customer.contact_number == "+971 52 887 2674"
    assert proposal.customer.contact_email == ""
    assert proposal.note == "NotMs. Pls share it dear"

    # 4. Quantity & Unit Prices
    assert proposal.quantity == 6
    hw_item = next(i for i in proposal.items if i.product == "hardware")
    sub_item = next(i for i in proposal.items if i.product == "subscription")
    assert hw_item.unit_price == 280.0
    assert sub_item.unit_price == 360.0
    assert proposal.renewal.amount == 360.0

    # 5. Pricing totals
    hw_tot = line_total(hw_item)
    sub_tot = line_total(sub_item)
    assert hw_tot == 1680.0
    assert sub_tot == 2160.0

    calc = calculate(proposal.items)
    assert calc.subtotal == 3840.0
    assert calc.vat == 192.0
    assert calc.total == 4032.0

    # 6. DOCX Generation
    docx_path = generate_document(proposal)
    assert docx_path.exists()
    assert docx_path.suffix == ".docx"

    # 7. PDF Generation & Page Count
    pdf_path = convert_to_pdf(docx_path, reference_no=proposal.reference_no, template_key="LOCATOR Pro")
    assert pdf_path.exists()
    assert pdf_path.suffix == ".pdf"

    doc = fitz.open(pdf_path)
    assert len(doc) == 8

    # 8. Page Text & Content Assertions
    cover_text = " ".join(doc[0].get_text().split())
    assert "Prestige Regency Car Wash Services" in cover_text
    assert "Ms.Pamela" in cover_text
    assert "Prepared by:" in cover_text
    assert "Ajmal" in cover_text

    quote_text = " ".join(doc[1].get_text().split())
    assert "M/S prestige regency car wash services" in quote_text
    assert "6" in quote_text
    assert "3,840.00" in quote_text
    assert "192.00" in quote_text
    assert "4,032.00" in quote_text
    assert "360.00" in quote_text


    # Verify no duplicated runs like 3,840.000.00
    assert "3,840.000.00" not in quote_text
    assert "4,032.000.00" not in quote_text

    doc.close()
