import zipfile
from pathlib import Path
from lxml import etree
import pymupdf
from app.models import ProposalData, CustomerInfo, QuotationItem, RenewalInfo
from app.document_engine import generate_document
from app.pdf_engine import convert_to_pdf

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS, "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}


def test_terms_conditions_gap_and_confirmation_fit():
    """
    Regression Test for Terms & Conditions Gap & Confirmation Page Fit:
    1. Empty spacer paragraphs before Terms heading are removed.
    2. Terms & Conditions heading retains pageBreakBefore.
    3. Terms & Conditions heading starts at y0 ~ 148.0 pt (top body margin).
    4. Confirmation and Acceptance heading + body fits completely on the same page (Page 6).
    """
    proposal = ProposalData(
        category="lite",
        implementation_type="locator",
        customer=CustomerInfo(name="TERMS REGRESSION CORP", contact_name="Mr. Tester"),
        sales_person="Ajmal Roshan",
        quantity=5,
        reference_no="TERMS_9999/09/2026",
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

    terms_p = None
    terms_idx = None
    for idx, p in enumerate(all_ps):
        txt = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
        if "terms and conditions:" in txt.lower():
            terms_p = p
            terms_idx = idx
            break

    assert terms_p is not None, "Terms and Conditions heading not found in document.xml"

    # 1. Terms heading must have pageBreakBefore
    terms_pPr = terms_p.xpath("./w:pPr", namespaces=NS)
    assert terms_pPr and terms_pPr[0].xpath("./w:pageBreakBefore", namespaces=NS), "Terms heading must have pageBreakBefore"

    # 2. Preceding paragraph must NOT be an empty paragraph
    curr = terms_p.getprevious()
    prev_p_txt = None
    while curr is not None:
        if curr.tag.endswith("p"):
            prev_p_txt = "".join(curr.xpath(".//w:t/text()", namespaces=NS)).strip()
            break
        curr = curr.getprevious()

    assert prev_p_txt is not None and prev_p_txt != "", "Empty spacer paragraph found immediately before Terms heading"

    # 3. Render PDF and check y0 coordinates of Terms and Confirmation
    out_pdf = convert_to_pdf(out_docx, reference_no=proposal.reference_no)
    assert out_pdf.exists()

    doc_pdf = pymupdf.open(out_pdf)
    terms_page_num = None
    conf_page_num = None

    for i, page in enumerate(doc_pdf):
        txt = page.get_text().lower()
        if "terms and conditions:" in txt:
            terms_page_num = i
        if "confirmation and acceptance:" in txt:
            conf_page_num = i

    assert terms_page_num is not None, "Terms and Conditions not found on any PDF page"
    assert conf_page_num is not None, "Confirmation and Acceptance not found on any PDF page"

    # Terms and Confirmation should be on the SAME page
    assert terms_page_num == conf_page_num, f"Terms (Page {terms_page_num+1}) and Confirmation (Page {conf_page_num+1}) should be on the same page"

    # Verify Terms heading y0 is near 148.0 pt
    page_terms = doc_pdf[terms_page_num]
    blocks = [b for b in page_terms.get_text("blocks") if "terms and conditions:" in b[4].lower()]
    assert len(blocks) > 0, "Terms heading text block not found"
    assert abs(blocks[0][1] - 148.0) < 5.0, f"Expected Terms heading y0 near 148.0 pt, got {blocks[0][1]} pt"
