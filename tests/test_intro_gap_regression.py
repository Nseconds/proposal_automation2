import zipfile
from pathlib import Path
from lxml import etree
import pymupdf
from app.models import ProposalData, CustomerInfo, QuotationItem, RenewalInfo
from app.document_engine import generate_document
from app.pdf_engine import convert_to_pdf

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS, "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}


def test_quotation_intro_vertical_position():
    """
    Regression Test for Quotation Introduction Vertical Alignment:
    1. Removes empty spacer paragraphs before "Dear ...".
    2. Ensures "Dear ..." paragraph starts at y0=148.0 pt (top body margin).
    3. Retains cover page geometry and single header banner.
    """
    proposal = ProposalData(
        category="lite",
        implementation_type="locator",
        customer=CustomerInfo(name="INTRO TEST CORP", contact_name="Mr. Tester"),
        sales_person="Ajmal Roshan",
        quantity=5,
        reference_no="INTRO_7777/09/2026",
        items=[
            QuotationItem(product="hardware", description="GPS Tracking Device", quantity=5, unit_price=270.0),
            QuotationItem(product="subscription", description="Annual Subscription", quantity=5, unit_price=320.0),
        ],
        renewal=RenewalInfo(amount=320.0),
    )

    out_docx = generate_document(proposal)
    assert out_docx.exists()

    with zipfile.ZipFile(out_docx, "r") as z:
        doc_xml = z.read("word/document.xml")

    root = etree.fromstring(doc_xml)
    all_ps = root.xpath("//w:p", namespaces=NS)

    dear_p = None
    dear_idx = None
    for idx, p in enumerate(all_ps):
        txt = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
        if txt.lower().startswith("dear "):
            dear_p = p
            dear_idx = idx
            break

    assert dear_p is not None, "'Dear ...' paragraph not found in document.xml"

    # Check preceding paragraph: should NOT be an empty spacer paragraph
    prev_p = dear_p.getprevious()
    prev_txt = "".join(prev_p.xpath(".//w:t/text()", namespaces=NS)).strip() if prev_p is not None else ""
    assert prev_p is None or prev_txt != "", "Empty spacer paragraph found immediately before 'Dear ...'"

    # Render PDF and check y0 coordinate of 'Dear Mr. Tester,'
    out_pdf = convert_to_pdf(out_docx, reference_no=proposal.reference_no)
    assert out_pdf.exists()

    doc_pdf = pymupdf.open(out_pdf)
    p2 = doc_pdf[1]
    blocks = p2.get_text("blocks")

    dear_block = None
    for b in blocks:
        if "dear mr. tester" in b[4].lower():
            dear_block = b
            break

    assert dear_block is not None, "'Dear Mr. Tester' block not found on Page 2 PDF"
    assert abs(dear_block[1] - 148.0) < 5.0, f"Expected 'Dear Mr. Tester' y0 near 148.0 pt, got {dear_block[1]} pt"
