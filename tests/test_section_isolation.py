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

    # 7. Verify Header safe area alignment (y0 >= 147.0 pt) for all standard body text paragraphs (and >= 100.0 pt for Benefits page)
    for i in range(1, total_pages - 1):
        page_text = doc[i].get_text()
        blocks = doc[i].get_text("blocks")
        text_blocks = [b for b in blocks if b[4].strip() and not b[4].strip().startswith("Ref No.")]
        if text_blocks:
            min_y0 = min(b[1] for b in text_blocks)
            if "Benefits of GPS Tracking System" in page_text:
                assert min_y0 >= 100.0, f"Benefits Page {i+1} text starts too high (y0={min_y0:.1f} pt)"
            else:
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

    # Verify Header safe area alignment (y0 >= 147.0 pt) for standard body text paragraphs
    for i in range(1, len(doc) - 1):
        page_text = doc[i].get_text()
        blocks = doc[i].get_text("blocks")
        text_blocks = [b for b in blocks if b[4].strip() and not b[4].strip().startswith("Ref No.")]
        if text_blocks:
            min_y0 = min(b[1] for b in text_blocks)
            if "Benefits of GPS Tracking System" in page_text:
                assert min_y0 >= 100.0, f"Benefits Page {i+1} text starts too high (y0={min_y0:.1f} pt)"
            else:
                assert min_y0 >= 147.0, f"Page {i+1} text starts too high (y0={min_y0:.1f} pt), overlapping header artwork"


def test_benefits_section_top_margin_xml(tmp_path: Path):
    import zipfile
    import xml.etree.ElementTree as ET

    proposal = ProposalData(
        category="lite",
        implementation_type="locator",
        customer=CustomerInfo(name="XML REGRESSION CORP", contact_name="Mr. Tester"),
        sales_person="Ajmal Roshan",
        quantity=5,
        reference_no="XML_REG_100/2026",
        items=[QuotationItem(product="hardware", description="FMC130 GPS Tracker", quantity=5, unit_price=250.0)],
        renewal=RenewalInfo(amount=160.0)
    )

    docx_path = generate_document(proposal)
    assert docx_path.exists()

    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    with zipfile.ZipFile(docx_path, 'r') as z:
        tree = ET.fromstring(z.read('word/document.xml'))

    paras = tree.findall('.//w:p', ns)
    
    # 1. Section 1 (Cover): top=1440
    cover_sectPr = paras[0].find('.//w:sectPr', ns)
    assert cover_sectPr is not None, "Cover paragraph P#000 must contain sectPr for Section 1"
    cover_top = cover_sectPr.find('w:pgMar', ns).attrib.get(f'{{{ns["w"]}}}top')
    assert cover_top == "1440", f"Expected Cover section top margin 1440, got {cover_top}"

    # 2. Section 2 (Body before Benefits): top=2960
    benefits_idx = None
    for idx, p in enumerate(paras):
        txt = "".join(p.itertext()).strip()
        if "benefits of gps tracking system" in txt.lower():
            benefits_idx = idx
            break

    assert benefits_idx is not None, "Benefits paragraph must exist"
    prev_benefits_p = paras[benefits_idx - 1]
    sect2_sectPr = prev_benefits_p.find('.//w:sectPr', ns)
    assert sect2_sectPr is not None, "Paragraph preceding Benefits must contain sectPr for Section 2"
    sect2_top = sect2_sectPr.find('w:pgMar', ns).attrib.get(f'{{{ns["w"]}}}top')
    assert sect2_top == "2960", f"Expected Section 2 top margin 2960, got {sect2_top}"

    # 3. Section 3 (Benefits section): top=2019
    how_idx = None
    for idx, p in enumerate(paras):
        txt = "".join(p.itertext()).strip()
        if "how the locator makes a difference" in txt.lower():
            how_idx = idx
            break

    assert how_idx is not None, "How Locator paragraph must exist"
    
    # Section 3 sectPr is attached to the last paragraph of Benefits (preceding How Locator)
    sect3_top = None
    for idx in range(benefits_idx, how_idx):
        s = paras[idx].find('.//w:sectPr', ns)
        if s is not None:
            sect3_top = s.find('w:pgMar', ns).attrib.get(f'{{{ns["w"]}}}top')
            break

    assert sect3_top == "2019", f"Expected Benefits section top margin 2019, got {sect3_top}"

    # 4. Section 4 (Final Body Section): top=2960
    body_sectPr = tree.find('.//w:body/w:sectPr', ns)
    assert body_sectPr is not None, "Body element must contain root sectPr for Section 4"
    sect4_top = body_sectPr.find('w:pgMar', ns).attrib.get(f'{{{ns["w"]}}}top')
    assert sect4_top == "2960", f"Expected Section 4 top margin 2960, got {sect4_top}"

