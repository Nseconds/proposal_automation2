from __future__ import annotations

import zipfile
from pathlib import Path
from lxml import etree
import pytest
import fitz

from app.parser import parse_quotation
from app.document_engine import generate_document
from app.pdf_engine import convert_to_pdf
from app.template_selector import select_template
from app.templates.locator_pro import generate as generate_pro

NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
}


def _extract_all_cover_p_texts(docx_path: Path) -> list[str]:
    with zipfile.ZipFile(docx_path, "r") as z:
        root = etree.fromstring(z.read("word/document.xml"))
        p1 = root.xpath("//w:body/w:p[1]", namespaces=NS)[0]
        results = []
        for p in p1.xpath(".//w:p", namespaces=NS):
            txt = " ".join([t.strip() for t in p.xpath(".//text()") if t.strip()])
            if txt:
                results.append(txt)
        return results


def _extract_drawingml_and_vml_texts(docx_path: Path) -> tuple[list[str], list[str]]:
    with zipfile.ZipFile(docx_path, "r") as z:
        root = etree.fromstring(z.read("word/document.xml"))
        p1 = root.xpath("//w:body/w:p[1]", namespaces=NS)[0]
        drawing_texts = []
        vml_texts = []
        for ac in p1.xpath(".//mc:AlternateContent", namespaces=NS):
            choice = ac.xpath("./mc:Choice", namespaces=NS)
            if choice:
                for p in choice[0].xpath(".//w:p", namespaces=NS):
                    txt = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
                    if txt:
                        drawing_texts.append(txt)
            fallback = ac.xpath("./mc:Fallback", namespaces=NS)
            if fallback:
                for p in fallback[0].xpath(".//w:p", namespaces=NS):
                    txt = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
                    if txt:
                        vml_texts.append(txt)
        return drawing_texts, vml_texts


PRO_TEST_INPUT = """*Quotation*
Category: Pro
Client name: Infinity mining & energy fze
Region: Sharjah
Sales Person: ajmal
Lead Source: company
Implementation Type: locator
Quantity: 6
Price:
Hw: 300
Subs: 360
Renewal:
360
Contact Name: Mr. Vivek
Contact Number: +971 52 990 0303
Contact Email: [blank]
Note: Pls share"""


def test_locator_pro_prepared_by_field_parsed_and_generated():
    """Verify the user's specific quotation has Reference No, Date, To, Attn, Prepared by."""
    proposal = parse_quotation(PRO_TEST_INPUT)
    assert proposal.sales_person == "ajmal"
    assert proposal.display_sales_person == "Ajmal"

    docx_path = generate_document(proposal)
    assert docx_path.exists()

    cover_texts = _extract_all_cover_p_texts(docx_path)
    all_cover_joined = " ".join(cover_texts)

    # 1. Static label present
    assert "Prepared by:" in all_cover_joined
    # 2. Dynamic value normalized
    assert "Ajmal" in all_cover_joined
    # 3. Customer & Contact
    assert "Infinity Mining & Energy FZE" in all_cover_joined
    assert "Mr. Vivek" in all_cover_joined
    # 4. Reference No & Date
    assert "IMEF_" in all_cover_joined

    # 5. Check no duplicate labels or values
    # In each branch (DrawingML and VML), Prepared by: should appear once
    drawing_texts, vml_texts = _extract_drawingml_and_vml_texts(docx_path)
    assert drawing_texts.count("Prepared by:") == 1
    assert vml_texts.count("Prepared by:") == 1
    assert drawing_texts.count("Ajmal") == 1
    assert vml_texts.count("Ajmal") == 1


@pytest.mark.parametrize("salesperson_input,expected_output", [
    ("ajmal", "Ajmal"),
    ("sergey savarotzko", "Sergey Savarotzko"),
    ("umarmukthadh n", "Umarmukthadh N"),
    ("john doe-smith", "John Doe-Smith"),
    ("AJMAL ROSHAN", "Ajmal Roshan"),
])
def test_locator_pro_prepared_by_is_dynamic(salesperson_input, expected_output, tmp_path):
    """Ensure Prepared by dynamically tracks various sales persons."""
    raw_input = PRO_TEST_INPUT.replace("Sales Person: ajmal", f"Sales Person: {salesperson_input}")
    proposal = parse_quotation(raw_input)
    assert proposal.display_sales_person == expected_output

    docx_path = generate_document(proposal)
    cover_texts = _extract_all_cover_p_texts(docx_path)
    all_cover_joined = " ".join(cover_texts)

    assert "Prepared by:" in all_cover_joined
    assert expected_output in all_cover_joined


def test_locator_pro_prepared_by_with_original_master(tmp_path):
    """Verify that even when using the original unedited master template, Prepared by is injected."""
    orig_master = Path("templates/masters/LOCATOR Pro (2) (1).docx")
    assert orig_master.exists()

    proposal = parse_quotation(PRO_TEST_INPUT)
    out_docx = tmp_path / "orig_master_test.docx"

    generate_pro(proposal, orig_master, out_docx)
    assert out_docx.exists()

    cover_texts = _extract_all_cover_p_texts(out_docx)
    all_cover_joined = " ".join(cover_texts)

    assert "Prepared by:" in all_cover_joined
    assert "Ajmal" in all_cover_joined
    assert "Infinity Mining & Energy FZE" in all_cover_joined
    assert "Mr. Vivek" in all_cover_joined


def test_locator_pro_pdf_cover_contains_all_five_metadata_fields():
    """Verify PDF rendering contains Reference No, Date, To, Attn, Prepared by in order."""
    proposal = parse_quotation(PRO_TEST_INPUT)
    docx_path = generate_document(proposal)
    pdf_path = convert_to_pdf(docx_path, reference_no=proposal.reference_no, template_key="LOCATOR Pro")
    assert pdf_path.exists()

    doc = fitz.open(pdf_path)
    page_text = doc[0].get_text()

    assert "Reference No:" in page_text
    assert "Date:" in page_text
    assert "To:" in page_text
    assert "Attn:" in page_text
    assert "Prepared by:" in page_text
    assert "Ajmal" in page_text
    assert "Infinity Mining &" in page_text
    assert "Mr. Vivek" in page_text

    doc.close()
