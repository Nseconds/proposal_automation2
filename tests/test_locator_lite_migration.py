from pathlib import Path
import pytest
import pymupdf
import zipfile
import xml.etree.ElementTree as ET

from app.models import ProposalData, QuotationItem, RenewalInfo, CustomerInfo
from app.parser import parse_quotation, _clean_user_note
from app.calculator import calculate, line_total
from app.document_engine import generate_document
from app.pdf_engine import convert_to_pdf

MIGRATION_QUOTATION_INPUT = """*Quotation*

*category* :  lite

Client name : Zee Stores international

Region :  Abudhabi

Sales Person : Ajmal

Lead Source: Company  - Existing

Implementation Type:  Locator - migration

Quantity: 1

Price :
Migration charges
Removal, reinstallation, and reconfiguration : 100 AED x 01 nos ( Free of cost )
Subscription : 1 nos x 320 AED
Temperature sensor : 01 nos x 180 AED

Renewal:
320 AED

Contact Name : Mr. Nafih
Contact Number :  +971 56 681 6832
Contact Email : nafih.pv@zeestores.ae

Note :
mention in note ,
Client has to provide NOC for the current Devices, then only the migration proceess will be able to complete
"""


def test_parse_migration_quotation():
    proposal = parse_quotation(MIGRATION_QUOTATION_INPUT)

    assert proposal.category == "lite"
    assert proposal.customer_name == "Zee Stores international"
    assert proposal.region == "Abudhabi"
    assert proposal.sales_person == "Ajmal"
    assert proposal.lead_source == "Company  - Existing" or proposal.lead_source == "Company - Existing"
    assert proposal.implementation_type == "Locator - migration"
    assert proposal.quantity == 1
    assert proposal.contact_name == "Mr. Nafih"
    assert proposal.contact_number == "+971 56 681 6832"
    assert proposal.contact_email == "nafih.pv@zeestores.ae"
    assert proposal.renewal.amount == 320.0
    assert proposal.user_note == "Client has to provide NOC for the current Devices, then only the migration proceess will be able to complete"


def test_migration_pricing_calculation():
    proposal = parse_quotation(MIGRATION_QUOTATION_INPUT)
    res = calculate(proposal.items)

    assert len(proposal.items) == 3

    # 1. Removal, reinstallation, and reconfiguration (Free of cost)
    item_foc = next(i for i in proposal.items if "removal" in i.product)
    assert item_foc.quantity == 1
    assert item_foc.unit_price == 100.0
    assert item_foc.free_of_cost is True
    assert line_total(item_foc) == 0.00

    # 2. Subscription
    item_sub = next(i for i in proposal.items if i.product == "subscription")
    assert item_sub.quantity == 1
    assert item_sub.unit_price == 320.0
    assert item_sub.free_of_cost is False
    assert line_total(item_sub) == 320.00

    # 3. Temperature sensor
    item_temp = next(i for i in proposal.items if "temperature" in i.product)
    assert item_temp.quantity == 1
    assert item_temp.unit_price == 180.0
    assert item_temp.free_of_cost is False
    assert line_total(item_temp) == 180.00

    # Summary Totals
    assert res.subtotal == 500.00
    assert res.vat == 25.00
    assert res.total == 525.00


def test_user_note_instruction_cleaning():
    raw_text = "mention in note ,\nClient has to provide NOC for the current Devices, then only the migration proceess will be able to complete"
    cleaned = _clean_user_note(raw_text)
    assert cleaned == "Client has to provide NOC for the current Devices, then only the migration proceess will be able to complete"
    assert "mention in note" not in cleaned


def test_multiline_user_note_parsing():
    multiline_input = """*Quotation*
*category* : lite
Client name : MULTILINE NOTE CORP
Implementation Type : locator
Quantity : 1
Price :
Subs : 320 AED
Renewal:
320 AED
Note :
Line 1: Installation requires site access approval.
Line 2: Client must provide access permits.
Line 3: Technicians available from 9 AM to 5 PM.
"""
    proposal = parse_quotation(multiline_input)
    assert "Line 1: Installation requires site access approval." in proposal.user_note
    assert "Line 2: Client must provide access permits." in proposal.user_note
    assert "Line 3: Technicians available from 9 AM to 5 PM." in proposal.user_note


def test_migration_document_generation(tmp_path: Path):
    proposal = parse_quotation(MIGRATION_QUOTATION_INPUT)
    docx_path = generate_document(proposal)
    assert docx_path.exists()

    pdf_path = convert_to_pdf(docx_path, reference_no=proposal.reference_no)
    assert pdf_path.exists()

    # Inspect PDF content
    doc = pymupdf.open(pdf_path)
    full_text = "".join(page.get_text() for page in doc)

    # Verify Customer and Contact Info
    assert "Zee Stores international" in full_text
    assert "Mr. Nafih" in full_text
    assert "Ajmal" in full_text

    # Verify Table items
    assert "Removal, reinstallation, and reconfiguration" in full_text
    assert "100.00" in full_text
    assert "Free" in full_text or "Free of cost" in full_text
    assert "320.00" in full_text
    assert "Temperature sensor" in full_text
    assert "180.00" in full_text
    assert "500.00" in full_text
    assert "25.00" in full_text
    assert "525.00" in full_text

    # Verify Combined NOTE entries
    assert "NOTE:" in full_text
    assert "a. Annual Subscription charges from Second year onwards" in full_text
    assert "b. Client has to provide NOC for the current Devices" in full_text
