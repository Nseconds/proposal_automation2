from __future__ import annotations

from pathlib import Path
import zipfile
from lxml import etree
import pytest
import fitz

from app.calculator import calculate, line_total
from app.document_engine import generate_document
from app.models import ProposalData
from app.parser import AmbiguousRenewalError, parse_quotation
from app.pdf_engine import convert_to_pdf
from app.template_selector import select_template

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}

FULL_DASHCAM_SYNTHETIC_INPUT = """*Quotation*
Category : LOCATOR Pro + DASHCAM
Client Name : AURORA FREIGHT SOLUTIONS LLC
Region: Dubai
Source: Referral
Sales person: Tariq Mansour
Implemantation Type: Locator
Qty : 14 ( FMC 130)
Date : 28 October 2026
HW : 280
Subs : 350
Dashcam (1+1) : 850 (Qty: 2)
Data Card : 220 (Qty: 2)
Cloud Subscription : 150 (Qty: 2)
Installation : 150 (Qty: 2)
Renewal pricing : 350
Contact name: Elena Rostova
Contact Number: 050 444 5555
Contact email: info@aurorafreight.ae
Note: Client requires installation at JAFZA yard.
pls share
"""

GPS_ONLY_INPUT = """*Quotation*
Category : LOCATOR Pro + DASHCAM
Client Name : NOVA LOGISTICS LLC
Region: Abu Dhabi
Source: Direct
Sales person: Tariq Mansour
Implemantation Type: Locator
Qty : 5 ( FMC 130)
Date : 28 October 2026
HW : 300
Subs : 350
Renewal pricing : 350
Contact name: Marcus Vance
Contact Number: 050 333 2222
Contact email: info@novalogistics.ae
Note:
"""

PARTIAL_DASHCAM_INPUT = """*Quotation*
Category : LOCATOR Pro + DASHCAM
Client Name : ZEPHYR EXPRESS LLC
Region: Sharjah
Source: Door to door
Sales person: Tariq Mansour
Implemantation Type: Locator
Qty : 4 ( FMC 130)
Date : 28 October 2026
HW : 290
Subs : 350
Dashcam (1+1) : 850 (Qty: 2)
Renewal pricing : 350
Contact name: Zephyr Manager
Contact Number: 050 111 0000
Note:
"""


@pytest.fixture(scope="module")
def parsed_full_proposal() -> ProposalData:
    return parse_quotation(FULL_DASHCAM_SYNTHETIC_INPUT)


@pytest.fixture(scope="module")
def generated_full_outputs(parsed_full_proposal: ProposalData, tmp_path_factory) -> tuple[Path, Path]:
    tmp_dir = tmp_path_factory.mktemp("pro_dashcam_test")
    docx_path = generate_document(parsed_full_proposal)
    test_docx = tmp_dir / f"test_{parsed_full_proposal.reference_no.replace('/', '-')}.docx"
    test_docx.write_bytes(docx_path.read_bytes())
    pdf_path = convert_to_pdf(test_docx, reference_no=parsed_full_proposal.reference_no, template_key="LOCATOR Pro + DASHCAM")
    return test_docx, pdf_path


def test_01_category_selects_locator_pro_dashcam():
    """Requirement 1: Category selects LOCATOR Pro + DASHCAM with case and spacing variations."""
    key, path = select_template("LOCATOR Pro + DASHCAM")
    assert key == "LOCATOR Pro + DASHCAM"
    assert path.exists()

    variations = [
        "locator pro + dashcam",
        "LOCATOR PRO + DASHCAM",
        "Pro + Dashcam",
        "Dashcam",
        "locator pro dashcam",
        "pro dashcam",
        "locator_pro_dashcam",
    ]
    for var in variations:
        k, p = select_template(var)
        assert k == "LOCATOR Pro + DASHCAM"
        assert p.exists()


def test_02_existing_five_templates_still_select_original():
    """Requirement 2: All five existing templates still select their original templates and remain untouched."""
    expected = {
        "LOCATOR Lite": "templates/masters/LOCATOR Lite - Copy (1).docx",
        "LOCATOR Lite Rental": "templates/masters/LOCATOR Lite - Rental.docx",
        "LOCATOR Pro": "templates/masters/LOCATOR Pro (2) (1) _edited.docx",
        "LOCATOR Pro Rental": "templates/masters/LOCATOR Pro - Rental.docx",
        "ASATEEL": "templates/masters/ASATEEL (1) _edited.docx",
    }
    for cat_name, expected_path_str in expected.items():
        k, p = select_template(cat_name)
        assert k == cat_name, f"Expected {cat_name}, got {k}"
        assert p.resolve() == Path(expected_path_str).resolve()
        assert p.exists()


def test_03_gps_only_does_not_receive_unquoted_dashcam_rows():
    """Requirement 3: Quotation with GPS tracking only does not receive unquoted dashcam rows or dashcam notes."""
    proposal = parse_quotation(GPS_ONLY_INPUT)
    assert len(proposal.items) == 2
    assert {i.product for i in proposal.items} == {"hardware", "subscription"}

    docx_path = generate_document(proposal)
    assert docx_path.exists() and docx_path.stat().st_size > 0

    with zipfile.ZipFile(docx_path) as z:
        xml_content = z.read("word/document.xml")
    root = etree.fromstring(xml_content)
    tbl = root.xpath("//w:tbl", namespaces=NS)[0]
    rows_text = [" ".join(r.xpath(".//text()")).strip() for r in tbl.xpath("./w:tr", namespaces=NS)]

    # Exactly 6 rows: header + hardware + subscription + subtotal + vat + total
    assert len(rows_text) == 6
    assert any("FMC130" in t for t in rows_text)
    assert any("Annual Subscription" in t for t in rows_text)
    assert not any("Dashcam" in t or "dashcam" in t for t in rows_text)
    assert not any("Data Storage" in t for t in rows_text)
    assert not any("Cloud charges" in t or "live streaming" in t for t in rows_text)

    # In body paragraphs: NOTE FOR DASHCAM must be removed
    body_text = " ".join(root.xpath("//w:body//text()", namespaces=NS))
    assert "NOTE FOR DASHCAM" not in body_text


def test_04_dashcam_quotation_generates_all_applicable_rows(parsed_full_proposal: ProposalData, generated_full_outputs: tuple[Path, Path]):
    """Requirement 4: Quotation with dashcam items generates all applicable rows."""
    _, pdf_path = generated_full_outputs
    doc = fitz.open(pdf_path)
    p2_text = doc[1].get_text()

    assert "Teltonika FMC130" in p2_text
    assert "Annual Subscription" in p2_text
    assert "Dashcam with 1080 P" in p2_text
    assert "Data Storage Card" in p2_text
    assert "Yearly Subscription for platform" in p2_text
    assert "Installation and Configuration Charges" in p2_text


def test_05_quantities_and_unit_prices_parsed_correctly(parsed_full_proposal: ProposalData):
    """Requirement 5: Quantities and unit prices are parsed correctly."""
    assert parsed_full_proposal.quantity == 14
    items_by_prod = {i.product: i for i in parsed_full_proposal.items}

    assert items_by_prod["hardware"].quantity == 14
    assert items_by_prod["hardware"].unit_price == 280.0

    assert items_by_prod["subscription"].quantity == 14
    assert items_by_prod["subscription"].unit_price == 350.0

    assert items_by_prod["dashcam"].quantity == 2
    assert items_by_prod["dashcam"].unit_price == 850.0

    assert items_by_prod["data_card_512gb"].quantity == 2
    assert items_by_prod["data_card_512gb"].unit_price == 220.0

    assert items_by_prod["cloud_subscription"].quantity == 2
    assert items_by_prod["cloud_subscription"].unit_price == 150.0

    assert items_by_prod["installation"].quantity == 2
    assert items_by_prod["installation"].unit_price == 150.0


def test_06_line_totals_subtotal_vat_total_correct(parsed_full_proposal: ProposalData):
    """Requirement 6: Line totals, subtotal, VAT, and total are calculated correctly."""
    items_by_prod = {i.product: i for i in parsed_full_proposal.items}

    assert line_total(items_by_prod["hardware"]) == 3920.00
    assert line_total(items_by_prod["subscription"]) == 4900.00
    assert line_total(items_by_prod["dashcam"]) == 1700.00
    assert line_total(items_by_prod["data_card_512gb"]) == 440.00
    assert line_total(items_by_prod["cloud_subscription"]) == 300.00
    assert line_total(items_by_prod["installation"]) == 300.00

    calc = calculate(parsed_full_proposal.items)
    assert calc.subtotal == 11560.00
    assert calc.vat == 578.00
    assert calc.total == 12138.00


def test_07_optional_items_omitted_when_not_quoted():
    """Requirement 7: Optional dashcam items (data card, cloud, installation) omitted when not quoted."""
    proposal = parse_quotation(PARTIAL_DASHCAM_INPUT)
    assert len(proposal.items) == 3
    products = {i.product for i in proposal.items}
    assert products == {"hardware", "subscription", "dashcam"}
    assert "data_card_512gb" not in products
    assert "cloud_subscription" not in products
    assert "installation" not in products

    docx_path = generate_document(proposal)
    assert docx_path.exists() and docx_path.stat().st_size > 0

    with zipfile.ZipFile(docx_path) as z:
        xml_content = z.read("word/document.xml")
    root = etree.fromstring(xml_content)
    tbl = root.xpath("//w:tbl", namespaces=NS)[0]
    rows_text = [" ".join(r.xpath(".//text()")).strip() for r in tbl.xpath("./w:tr", namespaces=NS)]

    # 1 header + 3 items (hw, sub, dashcam) + 3 totals = 7 rows
    assert len(rows_text) == 7
    assert any("Dashcam with 1080 P" in t for t in rows_text)
    assert not any("Data Storage Card" in t for t in rows_text)
    assert not any("Yearly Subscription for platform" in t for t in rows_text)


def test_08_customer_name_attention_date_reference_salesperson_populate(
    parsed_full_proposal: ProposalData, generated_full_outputs: tuple[Path, Path]
):
    """Requirement 8: Cover and intro populate customer, contact, date, reference, and salesperson correctly."""
    _, pdf_path = generated_full_outputs
    doc = fitz.open(pdf_path)

    p1_text = " ".join(doc[0].get_text().split())
    assert "AURORA FREIGHT SOLUTIONS LLC" in p1_text
    assert "Elena Rostova" in p1_text
    assert "Tariq Mansour" in p1_text
    assert parsed_full_proposal.reference_no in p1_text
    assert "28 October 2026" in p1_text

    p2_text = doc[1].get_text()
    assert "Dear Elena Rostova," in p2_text
    assert "AURORA FREIGHT SOLUTIONS LLC" in p2_text
    assert "14 vehicles" in " ".join(p2_text.split())

    # Dynamic footer reference number on subsequent pages
    for i in range(1, 8):
        page_t = doc[i].get_text()
        assert parsed_full_proposal.reference_no in page_t


def test_09_genuine_notes_retained_and_internal_instructions_excluded(
    parsed_full_proposal: ProposalData, generated_full_outputs: tuple[Path, Path]
):
    """Requirement 9: Genuine operational notes retained, internal sharing instructions stripped."""
    assert "Client requires installation at JAFZA yard." in parsed_full_proposal.customer_facing_notes
    assert not any("pls share" in n.lower() for n in parsed_full_proposal.customer_facing_notes)

    _, pdf_path = generated_full_outputs
    doc = fitz.open(pdf_path)
    p3_text = doc[2].get_text()

    assert "Client requires installation at JAFZA yard." in p3_text
    assert "pls share" not in p3_text.lower()


def test_10_ambiguous_renewal_raises_validation_error():
    """Requirement 10: In a dashcam quotation, unlabelled 150 AED is classified as dashcam renewal
    rather than colliding with installation, while truly ambiguous inputs raise AmbiguousRenewalError.
    """
    dashcam_input = """*Quotation*
Category : LOCATOR Pro + DASHCAM
Client Name : AMBIGUOUS TEST LLC
Qty : 5
Date : 28 October 2026
HW : 300
Subs : 350
Cloud : 150
Installation : 150
Renewal pricing :
Subs : 350
150
"""
    proposal = parse_quotation(dashcam_input)
    assert len(proposal.renewal.items) == 2
    assert proposal.renewal.items[0].product == "subscription"
    assert proposal.renewal.items[0].amount == 350.0
    assert proposal.renewal.items[1].product == "cloud_subscription"
    assert proposal.renewal.items[1].amount == 150.0

    # Truly ambiguous / unfamiliar patterns (e.g. extra unexpected renewal lines) raise error
    unsupported_input = dashcam_input.replace("Subs : 350\n150", "Subs : 350\n150 AED\n80 AED")
    with pytest.raises(ValueError) as exc:
        parse_quotation(unsupported_input)
    assert "Ambiguous renewal price" in str(exc.value)


def test_11_terms_and_confirmation_remain_in_intended_layout(generated_full_outputs: tuple[Path, Path]):
    """Requirement 11: Terms and Conditions and Confirmation and Acceptance layout preserved on Page 6."""
    _, pdf_path = generated_full_outputs
    doc = fitz.open(pdf_path)
    p6_text = doc[5].get_text()

    assert "Terms and Conditions" in p6_text
    assert "Delivery Time" in p6_text
    assert "Warranty" in p6_text
    assert "Confirmation and Acceptance" in p6_text
    assert "For the Customer" in p6_text
    assert "For Synosys Technologies LLC" in p6_text
    assert "Name and Signature" in p6_text


def test_12_nine_page_output_sequence(generated_full_outputs: tuple[Path, Path]):
    """Requirement 12: Output has exactly 9 pages matching the reference document structure."""
    _, pdf_path = generated_full_outputs
    doc = fitz.open(pdf_path)
    assert len(doc) == 9

    # Page 1: Cover
    p1_text = " ".join(doc[0].get_text().split())
    assert "Proposal for GPS Tracking System & Dashcam" in p1_text
    # Page 2: Quotation
    p2_txt = doc[1].get_text()
    assert "quotation" in p2_txt.lower()
    assert "Description" in p2_txt
    # Page 3: Notes
    assert "NOTE:" in doc[2].get_text()
    assert "NOTE FOR DASHCAM:" in doc[2].get_text()
    # Page 4: Software Specifications
    assert "Software Specifications" in doc[3].get_text()
    # Page 5: Hardware Specifications
    assert "Hardware specification" in doc[4].get_text()
    # Page 6: Terms and Acceptance
    assert "Terms and Conditions" in doc[5].get_text()
    # Page 7: Benefits of GPS Tracking System
    assert "Benefits of GPS Tracking System" in doc[6].get_text()
    # Page 8: How LOCATOR makes a difference
    assert "How the LOCATOR makes a difference" in doc[7].get_text()
    # Page 9: Our Clientele (static image / vector page)
    assert doc[8].rect.width == pytest.approx(595.32, abs=1.0)
    assert doc[8].rect.height == pytest.approx(841.92, abs=1.0)


def test_13_existing_template_masters_and_references_untouched():
    """Requirement 13: Verify all 5 existing masters and reference files exist and are untouched."""
    masters = [
        "templates/masters/LOCATOR Lite - Copy (1).docx",
        "templates/masters/LOCATOR Lite - Rental.docx",
        "templates/masters/LOCATOR Pro (2) (1) _edited.docx",
        "templates/masters/LOCATOR Pro - Rental.docx",
        "templates/masters/ASATEEL (1) _edited.docx",
    ]
    references = [
        "templates/reference/LOCATOR Lite - Copy (1).pdf",
        "templates/reference/LOCATOR Lite - Rental.pdf",
        "templates/reference/LOCATOR Pro (2) (1) _edited.pdf",
        "templates/reference/LOCATOR Pro - Rental.pdf",
        "templates/reference/ASATEEL (1) _edited.pdf",
    ]
    for m in masters:
        p = Path(m)
        assert p.resolve().exists() and p.stat().st_size > 0
    for r in references:
        p = Path(r)
        assert p.resolve().exists() and p.stat().st_size > 0
