import hashlib
from pathlib import Path
import zipfile
from lxml import etree
import pytest
import pymupdf

from app.calculator import calculate
from app.document_engine import generate_document
from app.parser import parse_quotation
from app.pdf_engine import convert_to_pdf
from app.template_selector import select_template

MASTER_PATH = Path("templates/masters/LOCATOR Lite - Rental.docx")
RAW_PATH = Path("templates/raw/LOCATOR Lite - Rental.docx")
EXPECTED_MASTER_SHA256 = "fcf429e5027a26aba7f6a7b6e3ea55e35495b74b42172a20831df0c372955d39"

TEST_INPUT = """Quotation

category : lite rental

Client name : eastern international llc

Region : Sharjah

Sales Person : Ajmal

Lead Source : company

Implementation Type : locator rental

Quantity : 80 nos

Price :
360 x 12 : 360 aed

Renewal :
360

Contact Name : Mr. Satheesh kumar

Contact Number : 0565056785

Contact Email : sathesh.k@easternllc.ae"""


def get_sha256(filepath: Path) -> str:
    h = hashlib.sha256()
    with filepath.open("rb") as f:
        while chunk := f.read(8192):
            h.update(chunk)
    return h.hexdigest()


def test_master_template_integrity():
    """Verify master and raw DOCX templates remain unmodified and byte-for-byte identical."""
    assert MASTER_PATH.exists(), "Master template DOCX missing"
    assert RAW_PATH.exists(), "Raw template DOCX missing"

    master_sha = get_sha256(MASTER_PATH)
    raw_sha = get_sha256(RAW_PATH)

    assert master_sha == EXPECTED_MASTER_SHA256, f"Master template SHA-256 changed: got {master_sha}"
    assert raw_sha == EXPECTED_MASTER_SHA256, f"Raw template SHA-256 changed: got {raw_sha}"


def test_template_selection():
    """Verify 'lite rental' selects 'LOCATOR Lite Rental' template."""
    key, path = select_template("lite rental", "locator rental")
    assert key == "LOCATOR Lite Rental"
    assert path.resolve() == MASTER_PATH.resolve()


def test_parser_and_proposal_data():
    """Verify quotation parsing into ProposalData."""
    proposal = parse_quotation(TEST_INPUT)
    assert proposal.category == "lite rental"
    assert proposal.implementation_type == "locator rental"
    assert proposal.customer.name == "eastern international llc"
    assert proposal.customer.region == "Sharjah"
    assert proposal.customer.contact_name == "Mr. Satheesh kumar"
    assert proposal.customer.contact_number == "0565056785"
    assert proposal.customer.contact_email == "sathesh.k@easternllc.ae"
    assert proposal.sales_person == "Ajmal"
    assert proposal.lead_source == "company"
    assert proposal.quantity == 80
    assert proposal.renewal.amount == 360.0
    assert proposal.reference_no.startswith("EIL_")


def test_financial_calculations():
    """Verify calculation values for 80 units @ 360 AED."""
    proposal = parse_quotation(TEST_INPUT)
    calc = calculate(proposal.items)
    assert calc.subtotal == 28800.0
    assert calc.vat == 1440.0
    assert calc.total == 30240.0


def test_docx_generation_and_xml_fields(tmp_path):
    """Verify DOCX generation and presence of dynamic XML fields."""
    proposal = parse_quotation(TEST_INPUT)
    docx_path = generate_document(proposal)

    assert docx_path.exists()
    assert docx_path.stat().st_size > 0

    with zipfile.ZipFile(docx_path, "r") as z:
        doc_xml = z.read("word/document.xml")
        root = etree.fromstring(doc_xml)

        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        text = "".join(root.xpath("//w:t/text()", namespaces=ns))

        assert "Eastern International LLC" in text or "eastern international llc" in text
        assert "Mr. Satheesh Kumar" in text
        assert "Ajmal" in text
        assert "28,800.00" in text
        assert "1,440.00" in text
        assert "30,240.00" in text
        assert "Annual Subscription – GPS Tracking Device [ Rental basis ] & Software Access [LOCATOR Lite]" in text

        # Verify footer reference number
        footer_xml = z.read("word/footer1.xml")
        f_root = etree.fromstring(footer_xml)
        f_text = "".join(f_root.xpath("//w:t/text()", namespaces=ns))
        assert proposal.reference_no in f_text


def test_pdf_generation_and_page_count():
    """Verify PDF conversion produces valid 9-page output."""
    proposal = parse_quotation(TEST_INPUT)
    docx_path = generate_document(proposal)
    pdf_path = convert_to_pdf(docx_path, reference_no=proposal.reference_no, template_key="LOCATOR Lite Rental")

    assert pdf_path.exists()
    assert pdf_path.stat().st_size > 0

    doc = pymupdf.open(pdf_path)
    assert len(doc) in {8, 9}, f"Expected 8 or 9 pages in final PDF, got {len(doc)}"

    p1_text = doc[0].get_text()
    assert "Eastern International LLC" in p1_text
    assert "Mr. Satheesh Kumar" in p1_text

    p2_text = doc[1].get_text()
    assert "Dear Mr. Satheesh Kumar," in p2_text
    assert "28,800.00" in p2_text
    assert "1,440.00" in p2_text
    assert "30,240.00" in p2_text
    assert "360.00" in p2_text or "360" in p2_text

    doc.close()
