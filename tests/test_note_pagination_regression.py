import zipfile
from pathlib import Path
from lxml import etree
from app.models import ProposalData, CustomerInfo, QuotationItem, RenewalInfo
from app.document_engine import generate_document

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS, "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}


def test_note_pagination_and_spacer_removal():
    """
    Regression Test for Quotation NOTE Pagination:
    1. NOTE paragraph exists in document.xml.
    2. NOTE paragraph does NOT have pageBreakBefore.
    3. NOTE paragraph does NOT have keepNext.
    4. Software Specifications heading retains pageBreakBefore.
    5. No empty spacer paragraphs exist between NOTE and Software Specifications heading.
    """
    proposal = ProposalData(
        category="lite",
        implementation_type="locator",
        customer=CustomerInfo(name="REGRESSION TEST CORP", contact_name="Mr. Tester"),
        sales_person="Ajmal Roshan",
        quantity=5,
        reference_no="REG_9999/09/2026",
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

    note_p = None
    note_idx = None
    for idx, p in enumerate(all_ps):
        txt = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
        if txt.lower().startswith("note:"):
            note_p = p
            note_idx = idx
            break

    # 1. NOTE paragraph must exist
    assert note_p is not None, "NOTE paragraph starting with 'NOTE:' was not found in document.xml"

    # 2. NOTE must not have pageBreakBefore or keepNext
    note_pPr = note_p.xpath("./w:pPr", namespaces=NS)
    if note_pPr:
        assert not note_pPr[0].xpath("./w:pageBreakBefore", namespaces=NS), "NOTE paragraph must not have pageBreakBefore"
        assert not note_pPr[0].xpath("./w:keepNext", namespaces=NS), "NOTE paragraph must not have keepNext"

    # 3. Inspect paragraphs between NOTE and Software Specifications
    software_p = None
    spacer_ps = []
    curr = note_p.getnext()
    while curr is not None:
        txt = "".join(curr.xpath(".//w:t/text()", namespaces=NS)).strip()
        if "software specification" in txt.lower():
            software_p = curr
            break
        if curr.tag.endswith("p") and not txt:
            spacer_ps.append(curr)
        curr = curr.getnext()

    # 4. Software heading must exist
    assert software_p is not None, "Software Specifications heading not found after NOTE"

    # 5. Software heading must retain pageBreakBefore
    sw_pPr = software_p.xpath("./w:pPr", namespaces=NS)
    assert sw_pPr and sw_pPr[0].xpath("./w:pageBreakBefore", namespaces=NS), "Software Specifications heading must retain pageBreakBefore"

    # 6. No empty spacer paragraphs must exist between NOTE and Software Specifications heading
    assert len(spacer_ps) == 0, f"Found {len(spacer_ps)} unexpected empty spacer paragraphs between NOTE and Software Specifications"
