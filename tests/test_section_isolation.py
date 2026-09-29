import zipfile
from pathlib import Path
from lxml import etree
import pymupdf

from app.models import ProposalData, CustomerInfo, QuotationItem, RenewalInfo
from app.parser import parse_quotation
from app.document_engine import generate_document
from app.pdf_engine import convert_to_pdf

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}

USER_TEST_INPUT = """*Quotation*

*category* : lite

Client name : TEST CUSTOMER

Region : Dubai

Sales Person : Ajmal Roshan

Implementation Type : locator

Quantity : 2

Price :
Hw : 270
Subs : 320

Renewal:
320

Contact Name : Mr. Test

Driver id : 55 aed x 10 nos
Immobilizer functionality : 30 x 01 ( optional )
Special discount : 300 aed
Installation : 250 aed
"""


def test_user_exact_quotation_input_pagination(tmp_path: Path):
    proposal = parse_quotation(USER_TEST_INPUT)
    docx_path = generate_document(proposal)
    assert docx_path.exists()

    pdf_path = convert_to_pdf(docx_path, reference_no=proposal.reference_no)
    assert pdf_path.exists()

    doc = pymupdf.open(pdf_path)
    page_texts = [page.get_text() for page in doc]
    total_pages = len(doc)

    # 1. Verify Cover page is Page 1
    page_1_text = page_texts[0]
    assert "Proposal for" in page_1_text, "Cover page must be Page 1"

    # 2. Find page containing Quotation completion (Total with VAT)
    total_page_idx = -1
    for idx, text in enumerate(page_texts):
        if "Total with VAT" in text:
            total_page_idx = idx
            break

    assert total_page_idx != -1, "Total with VAT page should exist"
    quotation_end_page_text = page_texts[total_page_idx]

    # 3. NOTE is part of quotation flow and stays on the same page when it fits
    assert "NOTE: Annual Subscription charges" in quotation_end_page_text, (
        "NOTE must be placed on the same page following quotation totals when space is available!"
    )

    # 4. Software Specifications MUST start on a clean new page after NOTE
    software_page_text = page_texts[total_page_idx + 1]
    assert "Software Specifications" in software_page_text, (
        "Software Specifications must begin on a new page after NOTE completes!"
    )
    assert "Software Specifications" not in quotation_end_page_text, (
        "Software Specifications must never share a page with NOTE!"
    )

    # 5. Hardware Specification MUST start on the next page
    hardware_page_text = page_texts[total_page_idx + 2]
    assert "Hardware specification" in hardware_page_text, (
        "Hardware specification must start on the page after Software Specifications!"
    )

    # 6. Terms and Conditions MUST start on the next page
    terms_page_text = page_texts[total_page_idx + 3]
    assert "Terms and Conditions:" in terms_page_text, (
        "Terms and Conditions must start on the page after Hardware Specification!"
    )

    # 7. Verify Header safe area alignment (y0 >= 147.0 pt) for all body text paragraphs (below header artwork)
    for i in range(1, total_pages - 1):
        blocks = doc[i].get_text("blocks")
        text_blocks = [b for b in blocks if b[4].strip() and not b[4].strip().startswith("Ref No.")]
        if text_blocks:
            min_y0 = min(b[1] for b in text_blocks)
            assert min_y0 >= 147.0, f"Page {i+1} text starts too high (y0={min_y0:.1f} pt), overlapping header artwork"


def test_long_quotation_section_isolation(tmp_path: Path):
    items = [
        QuotationItem(product="hardware", description="GPS Tracking Device", quantity=10, unit_price=270.0),
        QuotationItem(product="subscription", description="Annual Subscription", quantity=10, unit_price=320.0),
    ] + [
        QuotationItem(product=f"extra_item_{i+1}", description=f"Extra Accessory #{i+1}", quantity=10, unit_price=50.0 + i * 10)
        for i in range(8)
    ]

    proposal = ProposalData(
        category="lite",
        implementation_type="locator",
        customer=CustomerInfo(name="LONG QUOTATION CORP", contact_name="Mr. Big Client"),
        sales_person="Ajmal Roshan",
        quantity=10,
        reference_no="CARA_8888/09/2026",
        items=items,
        renewal=RenewalInfo(amount=320.0),
    )

    docx_path = generate_document(proposal)
    pdf_path = convert_to_pdf(docx_path, reference_no=proposal.reference_no)
    assert pdf_path.exists()

    doc = pymupdf.open(pdf_path)
    page_texts = [page.get_text() for page in doc]

    # Find page containing Quotation completion (Total with VAT)
    total_page_idx = -1
    for idx, text in enumerate(page_texts):
        if "Total with VAT" in text:
            total_page_idx = idx
            break

    assert total_page_idx != -1, "Total with VAT page should exist"
    quotation_end_page_text = page_texts[total_page_idx]

    # NOTE is part of quotation flow and stays on the same page when it fits
    assert "NOTE: Annual Subscription charges" in quotation_end_page_text, (
        "NOTE must be placed on the same page following quotation totals when space is available!"
    )

    # Software Specifications MUST start on a clean new page after NOTE
    software_page_text = page_texts[total_page_idx + 1]
    assert "Software Specifications" in software_page_text, (
        "Software Specifications must begin on a new page after NOTE completes!"
    )
    assert "Software Specifications" not in quotation_end_page_text, (
        "Software Specifications must never share a page with NOTE!"
    )

    # Verify Header safe area alignment (y0 >= 147.0 pt) for all body text paragraphs
    for i in range(1, len(doc) - 1):
        blocks = doc[i].get_text("blocks")
        text_blocks = [b for b in blocks if b[4].strip() and not b[4].strip().startswith("Ref No.")]
        if text_blocks:
            min_y0 = min(b[1] for b in text_blocks)
            assert min_y0 >= 147.0, f"Page {i+1} text starts too high (y0={min_y0:.1f} pt), overlapping header artwork"
