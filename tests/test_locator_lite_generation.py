from pathlib import Path
import zipfile
from lxml import etree

from app.parser import parse_quotation
from app.document_engine import generate_document

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}


def _get_docx_text_nodes(docx_path: Path) -> dict[str, str]:
    with zipfile.ZipFile(docx_path, "r") as z:
        xml_bytes = z.read("word/document.xml")
    root = etree.fromstring(xml_bytes)
    
    ps = root.xpath("//w:p", namespaces=NS)
    texts = [ "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip() for p in ps ]
    return {
        "raw_text": " \n ".join(texts),
        "paragraphs": texts
    }


def test_locator_lite_case_1():
    raw = '''
*Quotation*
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
'''
    proposal = parse_quotation(raw)
    docx_path = generate_document(proposal)
    assert docx_path.exists()

    info = _get_docx_text_nodes(docx_path)
    full_text = info["raw_text"]

    # Verify Cover Values
    assert "TEST CUSTOMER" in full_text
    assert "Mr. Test" in full_text
    assert "Ajmal Roshan" in full_text

    # Verify Page 2 Greeting & Intro
    assert "Dear Mr. Test," in full_text
    assert "M/S TEST CUSTOMER" in full_text
    assert "02 vehicles" in full_text

    # Verify Quotation Table Totals
    assert "540.00" in full_text
    assert "640.00" in full_text
    assert "1,180.00" in full_text
    assert "59.00" in full_text
    assert "1,239.00" in full_text

    # Verify Renewal Note
    assert "AED320 (plus VAT)" in full_text or "AED320.00" in full_text or "320" in full_text


def test_locator_lite_case_2_short_customer():
    raw = '''
*Quotation*
*category* : lite
Client name : ABC COMPANY
Region : Dubai
Sales Person : Ajmal
Implementation Type : locator
Quantity : 2
Price :
Hw : 270
Subs : 320
Renewal:
320
Contact Name : Mr. Test
'''
    proposal = parse_quotation(raw)
    docx_path = generate_document(proposal)
    assert docx_path.exists()

    info = _get_docx_text_nodes(docx_path)
    full_text = info["raw_text"]

    assert "ABC COMPANY" in full_text
    assert "Dear Mr. Test," in full_text
    assert "M/S ABC COMPANY" in full_text


def test_locator_lite_case_3_long_customer():
    raw = '''
*Quotation*
*category* : lite
Client name : XTRA HYGIENIC PAPER MANUFACTURING
Region : Dubai
Sales Person : Ajmal Roshan
Implementation Type : locator
Quantity : 5
Price :
Hw : 270
Subs : 320
Renewal:
320
Contact Name : Mr. Moby
'''
    proposal = parse_quotation(raw)
    docx_path = generate_document(proposal)
    assert docx_path.exists()

    info = _get_docx_text_nodes(docx_path)
    full_text = info["raw_text"]

    assert "XTRA HYGIENIC PAPER MANUFACTURING" in full_text
    assert "Dear Mr. Moby," in full_text
    assert "M/S XTRA HYGIENIC PAPER MANUFACTURING" in full_text
    assert "05 vehicles" in full_text


def test_locator_lite_case_4_long_customer_2():
    raw = '''
*Quotation*
*category* : lite
Client name : AL MARJAN ELECTRO MECHANICAL WORKS
Region : Dubai
Sales Person : Umarmukthadh N
Implementation Type : locator
Quantity : 1
Price :
Hw : 300
Subs : 350
Renewal:
350
Contact Name : venugopal
'''
    proposal = parse_quotation(raw)
    docx_path = generate_document(proposal)
    assert docx_path.exists()

    info = _get_docx_text_nodes(docx_path)
    full_text = info["raw_text"]

    assert "AL MARJAN ELECTRO MECHANICAL WORKS" in full_text
    assert "Dear Venugopal," in full_text
    assert "M/S AL MARJAN ELECTRO MECHANICAL WORKS" in full_text
    assert "Umarmukthadh N" in full_text


def test_no_duplicate_visible_footer_reference():
    raw = '''
*Quotation*
*category* : lite
Client name : TEST rajan
Region : Dubai
Sales Person : Ajmal Roshan
Implementation Type : locator
Quantity : 7
Price :
Hw : 270
Subs : 320
Renewal:
320
Contact Name : Mr. parthip
'''
    proposal = parse_quotation(raw)
    docx_path = generate_document(proposal)
    assert docx_path.exists()

    with zipfile.ZipFile(docx_path, "r") as z:
        footer_xml = z.read("word/footer1.xml")
        root = etree.fromstring(footer_xml)

        ps = root.xpath("//w:p", namespaces=NS)
        direct_ref_count = 0
        for idx, p in enumerate(ps):
            direct_text = "".join(p.xpath("./w:r/w:t/text()", namespaces=NS)).strip()
            if proposal.reference_no in direct_text:
                direct_ref_count += 1
                assert "Ref No." not in direct_text, f"Footer must not contain 'Ref No.' prefix: {direct_text}"
            else:
                full_text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
                if proposal.reference_no in full_text:
                    assert direct_text == "", f"Container paragraph #{idx} should have empty direct text"

        assert direct_ref_count == 2, f"Expected exactly 2 direct ref paragraphs in footer XML, got {direct_ref_count}"


def test_cover_page_customer_name_wrapping():
    test_cases = [
        ("TEST CUSTOMER", "Mr. Test", "Ajmal Roshan"),
        ("XTRA HYGIENIC PAPER MANUFACTURING", "Mr.Moby", "Ajmal Roshan"),
        ("AL MARJAN ELECTRO MECHANICAL WORKS", "venugopal", "Umarmukthadh N"),
        ("TESTCUSTOMERqwertyuiopasdfghjklzxcvbnm1234567890ABCDEFGHIJKLMN", "Mr. Test", "uyf"),
    ]

    for customer, contact, sales in test_cases:
        raw = f'''
*Quotation*
*category* : lite
Client name : {customer}
Region : Dubai
Sales Person : {sales}
Implementation Type : locator
Quantity : 2
Price :
Hw : 270
Subs : 320
Renewal:
320
Contact Name : {contact}
'''
        proposal = parse_quotation(raw)
        docx_path = generate_document(proposal)
        assert docx_path.exists()
        info = _get_docx_text_nodes(docx_path)
        full_text = info["raw_text"]
        
        # Verify single customer field integrity
        assert customer.replace(" ", "") in full_text.replace(" ", "")
        assert (proposal.display_contact_name or contact) in full_text
        assert (proposal.display_sales_person or sales) in full_text


