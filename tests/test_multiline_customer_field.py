import zipfile
from lxml import etree
from app.parser import parse_quotation
from app.document_engine import generate_document

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}


def test_multiline_customer_field_user_case():
    raw = """*Quotation*
*category* : lite

Client name : TEST CUSTOMERasdftasdfghjkgfdssdfgf sdgae
fv kgfc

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
"""
    proposal = parse_quotation(raw)
    assert proposal.customer_name == "TEST CUSTOMERasdftasdfghjkgfdssdfgf sdgae fv kgfc"
    assert proposal.contact_name == "Mr. Test"
    assert proposal.sales_person == "Ajmal Roshan"

    docx_path = generate_document(proposal)
    assert docx_path.exists()

    with zipfile.ZipFile(docx_path, "r") as z:
        xml_bytes = z.read("word/document.xml")
    root = etree.fromstring(xml_bytes)

    all_ps = root.xpath("//w:p", namespaces=NS)
    to_text = "".join(all_ps[48].xpath(".//w:t/text()", namespaces=NS)).strip()
    attn_text = "".join(all_ps[49].xpath(".//w:t/text()", namespaces=NS)).strip()
    prep_text = "".join(all_ps[50].xpath(".//w:t/text()", namespaces=NS)).strip()

    assert to_text.replace(" ", "") == "TEST CUSTOMERasdftasdfghjkgfdssdfgf sdgae fv kgfc".replace(" ", "")
    assert attn_text == "Mr. Test"
    assert prep_text == "Ajmal Roshan"


def test_xtra_hygienic_paper_manufacturing():
    raw = """*Quotation*
*category* : lite

Client name : XTRA HYGIENIC PAPER MANUFACTURING
Region : Dubai
Sales Person : Ajmal Roshan
Implementation Type : locator
Quantity : 2
Price :
Hw : 270
Subs : 320
Renewal:
320
Contact Name : Mr.Moby
"""
    proposal = parse_quotation(raw)
    assert proposal.customer_name == "XTRA HYGIENIC PAPER MANUFACTURING"
    assert proposal.contact_name == "Mr.Moby"
    assert proposal.sales_person == "Ajmal Roshan"

    docx_path = generate_document(proposal)
    assert docx_path.exists()

    with zipfile.ZipFile(docx_path, "r") as z:
        xml_bytes = z.read("word/document.xml")
    root = etree.fromstring(xml_bytes)

    all_ps = root.xpath("//w:p", namespaces=NS)
    to_text = "".join(all_ps[48].xpath(".//w:t/text()", namespaces=NS)).strip()
    attn_text = "".join(all_ps[49].xpath(".//w:t/text()", namespaces=NS)).strip()
    prep_text = "".join(all_ps[50].xpath(".//w:t/text()", namespaces=NS)).strip()

    assert to_text.replace(" ", "") == "XTRA HYGIENIC PAPER MANUFACTURING".replace(" ", "")
    assert attn_text == "Mr.Moby"
    assert prep_text == "Ajmal Roshan"


def test_unbroken_long_customer_string():
    raw = """*Quotation*
*category* : lite

Client name :
TESTCUSTOMERqwertyuiopasdfghjklzxcvbnm1234567890ABCDEFGHIJKLMN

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
"""
    proposal = parse_quotation(raw)
    assert proposal.customer_name == "TESTCUSTOMERqwertyuiopasdfghjklzxcvbnm1234567890ABCDEFGHIJKLMN"
    assert proposal.contact_name == "Mr. Test"
    assert proposal.sales_person == "Ajmal Roshan"

    docx_path = generate_document(proposal)
    assert docx_path.exists()

    with zipfile.ZipFile(docx_path, "r") as z:
        xml_bytes = z.read("word/document.xml")
    root = etree.fromstring(xml_bytes)

    all_ps = root.xpath("//w:p", namespaces=NS)
    to_text = "".join(all_ps[48].xpath(".//w:t/text()", namespaces=NS)).strip()
    attn_text = "".join(all_ps[49].xpath(".//w:t/text()", namespaces=NS)).strip()
    prep_text = "".join(all_ps[50].xpath(".//w:t/text()", namespaces=NS)).strip()

    assert to_text == "TESTCUSTOMERqwertyuiopasdfghjklzxcvbnm1234567890ABCDEFGHIJKLMN"
    assert attn_text == "Mr. Test"
    assert prep_text == "Ajmal Roshan"
