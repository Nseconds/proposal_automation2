import zipfile
from pathlib import Path
from lxml import etree
import pymupdf
from app.models import ProposalData, CustomerInfo, QuotationItem, RenewalInfo
from app.document_engine import generate_document
from app.pdf_engine import convert_to_pdf

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS, "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}


def test_hardware_specification_top_gap():
    """
    Regression Test for Hardware Specification Top Gap:
    1. Empty spacer paragraphs before Hardware heading are removed.
    2. Hardware Specification heading retains pageBreakBefore.
    3. Hardware Specification heading starts at y0 ~ 148.1 pt (top body margin).
    """
    proposal = ProposalData(
        category="lite",
        implementation_type="locator",
        customer=CustomerInfo(name="HW TEST CORP", contact_name="Mr. Tester"),
        sales_person="Ajmal Roshan",
        quantity=5,
        reference_no="HW_8888/09/2026",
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

    hw_p = None
    hw_idx = None
    for idx, p in enumerate(all_ps):
        txt = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
        if "hardware specification" in txt.lower():
            hw_p = p
            hw_idx = idx
            break

    assert hw_p is not None, "Hardware Specification heading not found in document.xml"

    # 1. Hardware heading must have pageBreakBefore
    hw_pPr = hw_p.xpath("./w:pPr", namespaces=NS)
    assert hw_pPr and hw_pPr[0].xpath("./w:pageBreakBefore", namespaces=NS), "Hardware heading must have pageBreakBefore"

    # 2. Preceding paragraph must NOT be an empty paragraph
    curr = hw_p.getprevious()
    prev_p_txt = None
    while curr is not None:
        if curr.tag.endswith("p"):
            prev_p_txt = "".join(curr.xpath(".//w:t/text()", namespaces=NS)).strip()
            break
        curr = curr.getprevious()

    assert prev_p_txt is not None and prev_p_txt != "", "Empty spacer paragraph found immediately before Hardware heading"

    # 3. Render PDF and check y0 coordinate of Hardware heading
    out_pdf = convert_to_pdf(out_docx, reference_no=proposal.reference_no)
    assert out_pdf.exists()

    doc_pdf = pymupdf.open(out_pdf)
    hw_page = None
    for page in doc_pdf:
        if "hardware specification" in page.get_text().lower():
            hw_page = page
            break

    assert hw_page is not None, "Hardware Specification heading not found on any page of PDF"

    blocks = [b for b in hw_page.get_text("blocks") if "hardware specification" in b[4].lower()]
    assert len(blocks) > 0, "Hardware heading text block not found on Hardware PDF page"

    hw_y0 = blocks[0][1]
    assert abs(hw_y0 - 148.1) < 5.0, f"Expected Hardware heading y0 near 148.1 pt, got {hw_y0} pt"
