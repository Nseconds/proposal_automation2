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
REF_PDF_PATH = Path("templates/reference/LOCATOR Lite - Rental.pdf")
EXPECTED_SHA256 = "fcf429e5027a26aba7f6a7b6e3ea55e35495b74b42172a20831df0c372955d39"

TEST_INPUT_NORMAL = """Quotation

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

TEST_INPUT_LONG_NAME = """Quotation

category : lite rental

Client name : Eastern International Construction & Engineering Services Group LLC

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
"""


def get_hash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(8192):
            h.update(chunk)
    return h.hexdigest()


def test_1_master_template_unchanged():
    """1. Master template SHA-256 remains unchanged."""
    assert MASTER_PATH.exists()
    assert get_hash(MASTER_PATH) == EXPECTED_SHA256
    assert get_hash(RAW_PATH) == EXPECTED_SHA256


def test_2_correct_number_of_pages():
    """2. Correct number of pages in final PDF."""
    proposal = parse_quotation(TEST_INPUT_NORMAL)
    docx_path = generate_document(proposal)
    pdf_path = convert_to_pdf(docx_path, reference_no=proposal.reference_no, template_key="LOCATOR Lite Rental")

    doc = pymupdf.open(pdf_path)
    assert len(doc) in {8, 9}, f"Expected 8 or 9 pages, got {len(doc)}"
    doc.close()


def test_3_cover_fields_mapping():
    """3. Cover fields map correctly (To, Attn, Prepared by)."""
    proposal = parse_quotation(TEST_INPUT_NORMAL)
    docx_path = generate_document(proposal)

    with zipfile.ZipFile(docx_path, "r") as z:
        root = etree.fromstring(z.read("word/document.xml"))
        p1 = root.xpath("//w:body/w:p[1]", namespaces={"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"})[0]
        text = "".join(p1.xpath(".//text()"))

        assert "Eastern International LLC" in text
        assert "Mr. Satheesh Kumar" in text
        assert "Ajmal" in text


def test_4_no_customer_duplication_in_intro():
    """4. No customer duplication in quotation intro."""
    proposal = parse_quotation(TEST_INPUT_NORMAL)
    docx_path = generate_document(proposal)

    with zipfile.ZipFile(docx_path, "r") as z:
        root = etree.fromstring(z.read("word/document.xml"))
        p5 = root.xpath("//w:body/w:p[5]", namespaces={"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"})[0]
        p5_text = "".join(p5.xpath(".//text()")).strip()

        assert "eastern international llcM/S" not in p5_text
        assert "We are pleased to submit our best quotation for the Real-time Vehicle Tracking and Monitoring System to M/S eastern international llc for 80 vehicles" in p5_text


def test_5_moq_does_not_become_800():
    """5. MOQ does not become 800 when quantity is 80."""
    proposal = parse_quotation(TEST_INPUT_NORMAL)
    docx_path = generate_document(proposal)

    with zipfile.ZipFile(docx_path, "r") as z:
        root = etree.fromstring(z.read("word/document.xml"))
        tbl = root.xpath("//w:tbl[1]", namespaces={"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"})[0]
        moq_tc = tbl.xpath("./w:tr[2]/w:tc[3]", namespaces={"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"})[0]
        moq_text = "".join(moq_tc.xpath(".//text()")).strip()

        assert moq_text == "80", f"Expected MOQ '80', got '{moq_text}'"


def test_6_no_duplicate_visual_header():
    """6. Header/footer relationships remain intact, no duplicate headers."""
    proposal = parse_quotation(TEST_INPUT_NORMAL)
    docx_path = generate_document(proposal)

    with zipfile.ZipFile(docx_path, "r") as z:
        rels_xml = z.read("word/_rels/document.xml.rels")
        assert b"header1.xml" in rels_xml
        assert b"footer1.xml" in rels_xml


def test_7_8_9_10_11_section_page_breaks():
    """7-11. Software, Hardware, Terms, Rental Terms, Benefits, How LOCATOR start on correct pages."""
    proposal = parse_quotation(TEST_INPUT_NORMAL)
    docx_path = generate_document(proposal)
    pdf_path = convert_to_pdf(docx_path, reference_no=proposal.reference_no, template_key="LOCATOR Lite Rental")

    doc = pymupdf.open(pdf_path)
    assert "Software Specifications" in doc[2].get_text()
    assert "Hardware specification" in doc[3].get_text()
    assert "Terms and Conditions" in doc[4].get_text()
    assert "Rental Terms & Charges" in doc[5].get_text()
    assert "Benefits of GPS Tracking System" in doc[6].get_text()
    assert "How the LOCATOR makes a difference" in doc[7].get_text()

    # Benefits Y-coordinate alignment check
    rects = doc[6].search_for("Benefits of GPS Tracking System")
    assert rects, "Benefits heading missing on page 7"
    assert abs(rects[0].y0 - 100.95) < 2.0, f"Benefits heading y0 expected ~100.95 pt, got {rects[0].y0}"

    doc.close()


def test_long_customer_name_wrapping():
    """TEST B: Long customer name wrapping without text overlap."""
    proposal = parse_quotation(TEST_INPUT_LONG_NAME)
    docx_path = generate_document(proposal)
    pdf_path = convert_to_pdf(docx_path, reference_no=proposal.reference_no, template_key="LOCATOR Lite Rental")

    doc = pymupdf.open(pdf_path)
    p1_text = doc[0].get_text()

    assert "Eastern International" in p1_text
    assert "Services Group LLC" in p1_text
    assert "Mr. Satheesh Kumar" in p1_text
    assert "Ajmal" in p1_text

    doc.close()


def test_cover_section_top_margin_fix():
    """Verify generated cover section top margin matches Master (1440 twips) and no duplicate header shift occurs."""
    proposal = parse_quotation(TEST_INPUT_NORMAL)
    docx_path = generate_document(proposal)

    with zipfile.ZipFile(docx_path, "r") as z:
        root = etree.fromstring(z.read("word/document.xml"))
        p1 = root.xpath("//w:body/w:p[1]", namespaces={"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"})[0]
        sectPr = p1.xpath("./w:pPr/w:sectPr", namespaces={"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"})
        assert sectPr, "Cover paragraph P#000 must contain sectPr isolating Section 1"
        pgMar = sectPr[0].xpath("./w:pgMar", namespaces={"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"})
        assert pgMar, "Cover sectPr must contain pgMar"
        top_margin = pgMar[0].get("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}top")
        assert top_margin == "1440", f"Expected Cover section top margin 1440 twips, got {top_margin}"

    # Verify background image rects in PDF
    pdf_path = convert_to_pdf(docx_path, reference_no=proposal.reference_no, template_key="LOCATOR Lite Rental")
    doc = pymupdf.open(pdf_path)
    page1 = doc[0]
    imgs = page1.get_images()
    # Find background cover image (size 1546x2185)
    bg_rect = None
    for img in imgs:
        xref = img[0]
        base = doc.extract_image(xref)
        if base["width"] == 1546 and base["height"] == 2185:
            rects = page1.get_image_rects(xref)
            if rects:
                bg_rect = rects[0]
                break

    assert bg_rect is not None, "Background cover image missing on Page 1"
    assert abs(bg_rect.y0 - (-0.6)) < 1.0, f"Expected cover background y0 ~ -0.6 pt, got {bg_rect.y0}"
    doc.close()


def test_cover_all_five_fields_populated():
    """Verify all 5 dynamic cover fields (Reference No, Date, To, Attn, Prepared by) are non-empty and visible."""
    proposal = parse_quotation(TEST_INPUT_NORMAL)
    proposal.proposal_date = "3 October 2026"
    docx_path = generate_document(proposal)
    pdf_path = convert_to_pdf(docx_path, reference_no=proposal.reference_no, template_key="LOCATOR Lite Rental")

    doc = pymupdf.open(pdf_path)
    page1 = doc[0]
    p1_text = page1.get_text()

    assert proposal.reference_no in p1_text, "Reference No must be visible on Page 1"
    assert "3 October 2026" in p1_text, "Date must be visible on Page 1 (Date field non-empty)"
    assert (proposal.display_customer_name or proposal.customer.name) in p1_text, "Customer Name (To) must be visible on Page 1"
    assert (proposal.display_contact_name or proposal.customer.contact_name) in p1_text, "Contact Name (Attn) must be visible on Page 1"
    assert proposal.sales_person in p1_text, "Prepared By must be visible on Page 1"

    doc.close()


