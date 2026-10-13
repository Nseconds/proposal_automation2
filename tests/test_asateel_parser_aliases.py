from __future__ import annotations

import pytest

from app.calculator import calculate
from app.parser import parse_quotation
from app.template_selector import select_template


def test_01_explicit_asateel_category():
    raw = """Quotation
Category: ASATEEL
Client Name: AL KHABSH BUTCHERY
Region: Abudhabi
Source: Referral
Sales person: Umarmukthadh N
Implementation Type: Locator
Quantity: 1
ASATEEL: 500 AED
Renewal: 300
Contact Name: Walid
Contact Number: 054 787 5743
"""
    proposal = parse_quotation(raw)
    assert proposal.category == "asateel"
    assert proposal.implementation_type == "locator"
    assert proposal.customer_name == "AL KHABSH BUTCHERY"
    assert proposal.contact_name == "Walid"
    assert proposal.sales_person == "Umarmukthadh N"
    assert proposal.quantity == 1
    assert proposal.renewal.amount == 300.0
    assert len(proposal.items) == 1
    assert proposal.items[0].product == "asateel"
    assert proposal.items[0].unit_price == 500.0

    template_key, _ = select_template(proposal.category, proposal.implementation_type)
    assert template_key == "ASATEEL"


def test_02_asateel_inferred_from_implementation_type():
    raw = """Client name : ANWAA AL SHAY SPECIALTY TEA
Date: 13/10/2026
Region : AUH
Sales Person :Deepak
Lead Source  refference
Implementation Type :asateel
ASATEEL : 460+vat
Quantity :1
Name: muhammad
Number:Mobile: 971 52 887 2224
"""
    proposal = parse_quotation(raw)
    assert proposal.category == "asateel"
    assert proposal.implementation_type == "asateel"
    assert proposal.customer_name == "ANWAA AL SHAY SPECIALTY TEA"
    assert proposal.proposal_date == "13 October 2026"
    assert proposal.region == "AUH"
    assert proposal.sales_person == "Deepak"
    assert proposal.lead_source == "refference"
    assert proposal.quantity == 1
    assert proposal.contact_name == "muhammad"
    assert proposal.contact_number == "971 52 887 2224"

    # Price item and single-VAT verification
    assert len(proposal.items) == 1
    assert proposal.items[0].product == "asateel"
    assert proposal.items[0].unit_price == 460.0
    calc = calculate(proposal.items)
    assert calc.subtotal == 460.0
    assert calc.vat == 23.0
    assert calc.total == 483.0

    # No invented renewal
    assert proposal.renewal.amount is None

    template_key, _ = select_template(proposal.category, proposal.implementation_type)
    assert template_key == "ASATEEL"


def test_03_missing_and_ambiguous_categories():
    # Ambiguous implementation type 'locator' cannot infer category
    missing_cat_locator = """Client name : TEST COMPANY
Region : Dubai
Sales Person : Ajmal
Implementation Type : locator
Quantity : 1
Hw : 200
Subs : 200
"""
    with pytest.raises(ValueError, match="Missing category"):
        parse_quotation(missing_cat_locator)

    # Missing both category and implementation type
    missing_both = """Client name : TEST COMPANY
Region : Dubai
Sales Person : Ajmal
Quantity : 1
"""
    with pytest.raises(ValueError, match="Missing category"):
        parse_quotation(missing_both)

    # Unknown category should fail template selection
    with pytest.raises(ValueError, match="No active template is configured"):
        select_template("unknown_category", "locator")


def test_04_labels_with_missing_spaces():
    raw = """Category: ASATEEL
Client name:TEST COMPANY
Region:Dubai
Sales Person :Deepak
Lead Source:Company
Implementation Type :asateel
ASATEEL:460 AED
Quantity :1
Name:muhammad
Contact Number:0501234567
"""
    proposal = parse_quotation(raw)
    assert proposal.customer_name == "TEST COMPANY"
    assert proposal.region == "Dubai"
    assert proposal.sales_person == "Deepak"
    assert proposal.lead_source == "Company"
    assert proposal.implementation_type == "asateel"
    assert proposal.quantity == 1
    assert proposal.contact_name == "muhammad"
    assert proposal.items[0].unit_price == 460.0


def test_05_known_label_misspellings_and_whitespace():
    # 'Lead Source  refference' without colon and with misspelling
    # 'implemantation type'
    raw = """Category : ASATEEL
Client Name : MISSPELLED TEST LLC
Region : AUH
Sales Preson : Deepak
Lead Source  refference
Implemantation Type : asateel
ASATEEL : 460
Quntity : 2
Name : muhammad
Number:Mobile: 971 52 887 2224
"""
    proposal = parse_quotation(raw)
    assert proposal.customer_name == "MISSPELLED TEST LLC"
    assert proposal.sales_person == "Deepak"
    assert proposal.lead_source == "refference"
    assert proposal.implementation_type == "asateel"
    assert proposal.quantity == 2
    assert proposal.contact_name == "muhammad"
    assert proposal.contact_number == "971 52 887 2224"


def test_06_name_and_number_mobile_aliases():
    # Compound Number:Mobile should not contain 'Mobile:' or colon in value
    raw = """Category: Lite
Client name: TEST LOGISTICS
Region: Dubai
Sales Person: Ajmal
Implementation Type: Locator
Quantity: 1
Name: muhammad
Number:Mobile: 971 52 887 2224
Price:
Hw: 250
Subs: 300
"""
    proposal = parse_quotation(raw)
    assert proposal.contact_name == "muhammad"
    assert proposal.contact_number == "971 52 887 2224"
    assert "mobile" not in proposal.contact_number.lower()
    assert ":" not in proposal.contact_number

    # Name must not be mistaken for customer name when client name is missing
    missing_client_raw = """Category: Lite
Implementation Type: Locator
Quantity: 1
Name: muhammad
Number:Mobile: 971 52 887 2224
"""
    with pytest.raises(ValueError, match="Missing Client name"):
        parse_quotation(missing_client_raw)


def test_07_exact_asateel_input_with_unlabelled_price():
    # Exactly matching user's input with unlabelled '460+vat' immediately after implementation type
    raw_input = """Client name : ANWAA AL SHAY SPECIALTY TEA

Date: 13/10/2026

Region : AUH

Sales Person :Deepak

Lead Source  refference

Implementation Type :asateel

460+vat

Quantity :1

Name: muhammad

Number:Mobile: 971 52 887 2224
"""
    proposal = parse_quotation(raw_input)
    assert proposal.category == "asateel"
    assert proposal.implementation_type == "asateel"
    assert proposal.customer_name == "ANWAA AL SHAY SPECIALTY TEA"
    assert proposal.proposal_date == "13 October 2026"
    assert proposal.region == "AUH"
    assert proposal.sales_person == "Deepak"
    assert proposal.lead_source == "refference"
    assert proposal.quantity == 1
    assert proposal.contact_name == "muhammad"
    assert proposal.contact_number == "971 52 887 2224"
    assert proposal.renewal.amount is None

    # Pricing item and VAT verification
    assert len(proposal.items) == 1
    assert proposal.items[0].product == "asateel"
    assert proposal.items[0].unit_price == 460.0
    assert proposal.items[0].quantity == 1

    calc = calculate(proposal.items)
    assert calc.subtotal == 460.0
    assert calc.vat == 23.0
    assert calc.total == 483.0

    template_key, _ = select_template(proposal.category, proposal.implementation_type)
    assert template_key == "ASATEEL"


def test_07b_explicit_asateel_labeled_price():
    raw = """Client name : ANWAA AL SHAY SPECIALTY TEA
Date: 13/10/2026
Region : AUH
Sales Person : Deepak
Implementation Type : asateel
ASATEEL : 460+VAT
Quantity : 1
Name: muhammad
Number:Mobile: 971 52 887 2224
"""
    proposal = parse_quotation(raw)
    assert proposal.category == "asateel"
    assert len(proposal.items) == 1
    assert proposal.items[0].product == "asateel"
    assert proposal.items[0].unit_price == 460.0
    calc = calculate(proposal.items)
    assert calc.subtotal == 460.0
    assert calc.vat == 23.0
    assert calc.total == 483.0


def test_07c_other_categories_unlabelled_price_rejected():
    # Category Lite with unlabelled price immediately after implementation type
    raw_lite = """Category : Lite
Client name : ABC LOGISTICS
Region : Dubai
Sales Person : Ajmal
Implementation Type : locator
460+vat
Quantity : 1
"""
    with pytest.raises(ValueError, match=r"Ambiguous pricing item: '460\+vat'"):
        parse_quotation(raw_lite)

    # Category Pro with unlabelled price
    raw_pro = """Category : Pro
Client name : XYZ TRADING
Region : Sharjah
Sales Person : Ajmal
Implementation Type : locator
300
Quantity : 1
"""
    with pytest.raises(ValueError, match="Ambiguous pricing item: '300'"):
        parse_quotation(raw_pro)

    # Category Lite Rental with unlabelled price
    raw_lite_rental = """Category : Lite Rental
Client name : RENTAL FLEET
Region : Dubai
Sales Person : Ajmal
Implementation Type : rental
37 x 12
Quantity : 1
"""
    with pytest.raises(ValueError, match="Ambiguous pricing item"):
        parse_quotation(raw_lite_rental)


def test_07d_asateel_arbitrary_unlabelled_price_rejected():
    # Unlabelled price appearing after Quantity instead of Implementation Type
    raw_after_quantity = """Client name : ANWAA AL SHAY SPECIALTY TEA
Date: 13/10/2026
Region : AUH
Sales Person : Deepak
Implementation Type : asateel
Quantity : 1
460+vat
Name: muhammad
"""
    with pytest.raises(ValueError, match=r"Ambiguous pricing item: '460\+vat'"):
        parse_quotation(raw_after_quantity)

    # Multiple unlabelled numbers following implementation type
    raw_multiple = """Client name : TEST CO
Implementation Type : asateel
460+vat
250
Quantity : 1
"""
    with pytest.raises(ValueError, match="Ambiguous pricing item: '250'"):
        parse_quotation(raw_multiple)



def test_08_correct_template_selection():
    # Explicit ASATEEL
    key1, path1 = select_template("ASATEEL", "asateel")
    assert key1 == "ASATEEL"
    assert path1.exists()

    key2, path2 = select_template("asateel", "locator")
    assert key2 == "ASATEEL"
    assert path2.exists()

    # Inferred ASATEEL
    raw_inferred = """Client name : ANWAA AL SHAY SPECIALTY TEA
Date: 13/10/2026
Region : AUH
Sales Person :Deepak
Lead Source  refference
Implementation Type :asateel
ASATEEL : 460 AED
Quantity :1
Name: muhammad
Number:Mobile: 971 52 887 2224
"""
    prop = parse_quotation(raw_inferred)
    key3, path3 = select_template(prop.category, prop.implementation_type)
    assert key3 == "ASATEEL"
    assert path3.exists()


def test_09_existing_quotation_formats_regression():
    # 1. Lite
    lite_raw = """*Quotation*
Category : Lite
Client name : LITE CLIENT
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
"""
    lite_prop = parse_quotation(lite_raw)
    assert lite_prop.category == "lite"
    assert select_template(lite_prop.category, lite_prop.implementation_type)[0] == "LOCATOR Lite"

    # 2. Lite Rental
    lite_rental_raw = """*Quotation*
Category : Lite Rental
Client name : LITE RENTAL CLIENT
Region : Dubai
Sales Person : Ajmal
Implementation Type : Rental
Quantity : 5
Price :
Subs : 37 x 12
Contact Name : Mr. Test
"""
    lr_prop = parse_quotation(lite_rental_raw)
    assert lr_prop.category == "lite rental"
    assert select_template(lr_prop.category, lr_prop.implementation_type)[0] == "LOCATOR Lite Rental"

    # 3. Pro
    pro_raw = """*Quotation*
Category : Pro
Client name : PRO CLIENT
Region : Sharjah
Sales Person : Ajmal
Implementation Type : locator
Quantity : 6
Price :
Hw : 300
Subs : 360
Renewal:
360
Contact Name : Mr. Vivek
"""
    pro_prop = parse_quotation(pro_raw)
    assert pro_prop.category == "pro"
    assert select_template(pro_prop.category, pro_prop.implementation_type)[0] == "LOCATOR Pro"

    # 4. Pro Rental
    pro_rental_raw = """*Quotation*
Category : Pro Rental
Client name : PRO RENTAL CLIENT
Region : Dubai
Sales Person : Ajmal
Implementation Type : rental
Quantity : 4
Price :
Subs : 45 x 12
Contact Name : Mr. Test
"""
    pr_prop = parse_quotation(pro_rental_raw)
    assert pr_prop.category == "pro rental"
    assert select_template(pr_prop.category, pr_prop.implementation_type)[0] == "LOCATOR Pro Rental"


def test_10_end_to_end_docx_generation_for_inferred_asateel(tmp_path):
    from app.document_engine import generate_document
    import docx

    raw = """Client name : ANWAA AL SHAY SPECIALTY TEA
Date: 13/10/2026
Region : AUH
Sales Person :Deepak
Lead Source  refference
Implementation Type :asateel
ASATEEL : 460+vat
Quantity :1
Name: muhammad
Number:Mobile: 971 52 887 2224
"""
    proposal = parse_quotation(raw)
    out_docx = generate_document(proposal)
    assert out_docx.exists()

    doc = docx.Document(str(out_docx))
    full_xml = doc._part._element.xml

    assert "ANWAA AL SHAY SPECIALTY TEA" in full_xml
    assert "Deepak" in full_xml
    assert "13 October 2026" in full_xml
    assert "Muhammad" in full_xml or "muhammad" in full_xml
    assert "AASST_4813/10/2026" in full_xml


def test_11_asateel_cover_prepared_by_no_clipping():
    from app.document_engine import generate_document
    from app.pdf_engine import convert_to_pdf
    import fitz
    import zipfile
    from lxml import etree

    raw = """Client name : ANWAA AL SHAY SPECIALTY TEA

Date: 13/10/2026

Region : AUH

Sales Person :Deepak

Lead Source  refference

Implementation Type :asateel

460+vat

Quantity :1

Name: muhammad

Number:Mobile: 971 52 887 2224
"""
    proposal = parse_quotation(raw)
    out_docx = generate_document(proposal)
    assert out_docx.exists()

    # Verify DrawingML XML settings
    with zipfile.ZipFile(out_docx) as z:
        xml = z.read("word/document.xml")
    root = etree.fromstring(xml)
    NS = {
        "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
        "wps": "http://schemas.microsoft.com/office/word/2010/wordprocessingShape",
        "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    }
    p1 = root.xpath("//w:body/w:p[1]", namespaces=NS)[0]
    for wsp in p1.xpath(".//wps:wsp", namespaces=NS):
        t = " ".join(wsp.xpath(".//w:t/text()", namespaces=NS))
        if "Deepak" in t:
            bodyPr = wsp.xpath(".//wps:bodyPr", namespaces=NS)[0]
            assert bodyPr.get("anchor") == "t"
            assert bodyPr.get("tIns") == "0"
            assert bodyPr.get("bIns") == "0"

    # Convert to PDF and verify text box bottom position
    out_pdf = convert_to_pdf(out_docx)
    assert out_pdf.exists()

    doc = fitz.open(str(out_pdf))
    page = doc[0]
    blocks = [b for b in page.get_text("blocks") if b[1] > 650]
    deepak_block = None
    for b in blocks:
        if "Deepak" in b[4]:
            deepak_block = b
            break
    assert deepak_block is not None, "Deepak text block not found on cover page"
    # Deepak block bottom coordinate should be > 805 pt (approx 811.7 pt), demonstrating unclipped height
    assert deepak_block[3] > 805.0, f"Expected deepak block bottom > 805.0 pt, got {deepak_block[3]}"


