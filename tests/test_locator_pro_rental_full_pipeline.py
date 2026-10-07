from __future__ import annotations

from pathlib import Path
import pytest
import fitz

from app.calculator import calculate
from app.document_engine import generate_document
from app.models import ProposalData
from app.parser import parse_quotation
from app.pdf_engine import convert_to_pdf
from app.template_selector import select_template

TEST_INPUT = """*Quotation*

Category : PRO ( rental )

Client Name : Perfect technical works and landscaping

Region: Dubai

Source: Door to door

Sales person: Umarmukthadh N

Implemantation Type: Locator

Qty : 22 ( FMC 130)

Pricing : 37 × 12

Renewal pricing : 37 × 12

Contact name: vishnu

Contact Number: 050 750 6250

Contact email: transport@perfectdxb.ae

Note :
"""


@pytest.fixture(scope="module")
def parsed_proposal() -> ProposalData:
    return parse_quotation(TEST_INPUT)


@pytest.fixture(scope="module")
def generated_outputs(parsed_proposal: ProposalData, tmp_path_factory) -> tuple[Path, Path]:
    tmp_dir = tmp_path_factory.mktemp("pro_rental_test")
    docx_path = generate_document(parsed_proposal)
    # Move/copy to tmp_dir to isolate test conversions
    test_docx = tmp_dir / f"test_{parsed_proposal.reference_no.replace('/', '-')}.docx"
    test_docx.write_bytes(docx_path.read_bytes())
    pdf_path = convert_to_pdf(test_docx, reference_no=parsed_proposal.reference_no, template_key="LOCATOR Pro Rental")
    return test_docx, pdf_path


def test_01_parser_recognizes_pro_rental(parsed_proposal: ProposalData):
    assert "pro" in parsed_proposal.category.lower()
    assert "rental" in parsed_proposal.category.lower()


def test_02_correct_template_selected():
    key, path = select_template("PRO ( rental )", "Locator")
    assert key == "LOCATOR Pro Rental"
    assert path.exists()


def test_03_customer_parsed(parsed_proposal: ProposalData):
    assert parsed_proposal.customer_name == "Perfect technical works and landscaping"


def test_04_region_parsed(parsed_proposal: ProposalData):
    assert parsed_proposal.region == "Dubai"


def test_05_source_parsed(parsed_proposal: ProposalData):
    assert parsed_proposal.source == "Door to door"


def test_06_sales_person_parsed(parsed_proposal: ProposalData):
    assert parsed_proposal.sales_person == "Umarmukthadh N"


def test_07_implementation_type_parsed(parsed_proposal: ProposalData):
    assert parsed_proposal.implementation_type == "locator"


def test_08_quantity_is_22(parsed_proposal: ProposalData):
    assert parsed_proposal.quantity == 22


def test_09_fmc130_recognized(parsed_proposal: ProposalData):
    assert parsed_proposal.hardware == "FMC130"


def test_10_monthly_price_is_37(parsed_proposal: ProposalData):
    assert parsed_proposal.monthly_rental == 37.00


def test_11_months_is_12(parsed_proposal: ProposalData):
    assert parsed_proposal.rental_months == 12


def test_12_annual_price_is_444(parsed_proposal: ProposalData):
    assert parsed_proposal.annual_subscription == 444.00


def test_13_renewal_is_444(parsed_proposal: ProposalData):
    assert parsed_proposal.renewal_annual == 444.00


def test_14_hardware_annual_total_is_9768(parsed_proposal: ProposalData):
    calc = calculate(parsed_proposal.items)
    assert calc.subtotal == 9768.00


def test_15_vat_is_488_40(parsed_proposal: ProposalData):
    calc = calculate(parsed_proposal.items)
    assert calc.vat == 488.40


def test_16_total_is_10256_40(parsed_proposal: ProposalData):
    calc = calculate(parsed_proposal.items)
    assert calc.total == 10256.40


def test_17_contact_name_is_vishnu(parsed_proposal: ProposalData):
    assert parsed_proposal.contact_name == "vishnu"


def test_18_contact_number_correct(parsed_proposal: ProposalData):
    assert parsed_proposal.contact_number == "050 750 6250"


def test_19_contact_email_correct(parsed_proposal: ProposalData):
    assert parsed_proposal.contact_email == "transport@perfectdxb.ae"


def test_20_docx_generated(generated_outputs: tuple[Path, Path]):
    docx_path, _ = generated_outputs
    assert docx_path.exists()
    assert docx_path.stat().st_size > 0


def test_21_pdf_generated(generated_outputs: tuple[Path, Path]):
    _, pdf_path = generated_outputs
    assert pdf_path.exists()
    assert pdf_path.stat().st_size > 0


def test_22_page_count_matches_expected_reference(generated_outputs: tuple[Path, Path]):
    _, pdf_path = generated_outputs
    doc = fitz.open(pdf_path)
    assert len(doc) == 9


def test_23_cover_fields_populated(generated_outputs: tuple[Path, Path]):
    _, pdf_path = generated_outputs
    doc = fitz.open(pdf_path)
    page1_text = " ".join(doc[0].get_text().lower().split())
    assert "technical works" in page1_text
    assert "vishnu" in page1_text
    assert "umarmukthadh" in page1_text


def test_24_quotation_table_correct(generated_outputs: tuple[Path, Path]):
    _, pdf_path = generated_outputs
    doc = fitz.open(pdf_path)
    page2_text = doc[1].get_text()
    assert "22" in page2_text
    assert "444.00" in page2_text
    assert "9,768.00" in page2_text
    assert "488.40" in page2_text
    assert "10,256.40" in page2_text


def test_25_renewal_note_correct(generated_outputs: tuple[Path, Path]):
    _, pdf_path = generated_outputs
    doc = fitz.open(pdf_path)
    page2_text = doc[1].get_text()
    assert "AED444.00" in page2_text or "444.00" in page2_text
    assert "AED444.00.00" not in page2_text


def test_26_no_duplicate_numeric_runs(generated_outputs: tuple[Path, Path]):
    _, pdf_path = generated_outputs
    doc = fitz.open(pdf_path)
    page2_text = doc[1].get_text()
    assert "220" not in page2_text
    assert "444444" not in page2_text


def test_27_no_unintended_page_shifts(generated_outputs: tuple[Path, Path]):
    _, pdf_path = generated_outputs
    doc = fitz.open(pdf_path)
    
    # Software Specs on Page 3
    page3_text = doc[2].get_text()
    assert "Software Specifications" in page3_text
    
    # Hardware Specs on Page 4
    page4_text = doc[3].get_text()
    assert "Hardware specification" in page4_text
    
    # Terms on Page 5
    page5_text = doc[4].get_text()
    assert "Terms and Conditions" in page5_text

    # Rental Terms on Page 6
    page6_text = doc[5].get_text()
    assert "Rental Terms" in page6_text

    # Benefits on Page 7
    page7_text = doc[6].get_text()
    assert "Benefits of GPS" in page7_text

    # How LOCATOR on Page 8
    page8_text = doc[7].get_text()
    assert "How the LOCATOR" in page8_text


def test_28_page9_clientele_artwork_and_no_white_rectangle(generated_outputs: tuple[Path, Path]):
    _, pdf_path = generated_outputs
    doc = fitz.open(pdf_path)
    assert len(doc) == 9
    p9 = doc[8]
    pix = p9.get_pixmap(dpi=150)
    scale = 150 / 72.0
    px = int(480 * scale)
    py = int(825 * scale)
    c_rgb = pix.pixel(px, py)
    # Ensure background is original blue footer (Blue > 150, Red < 50) and zero vector drawings exist
    assert c_rgb[2] > 150 and c_rgb[0] < 50
    assert len(p9.get_drawings()) == 0



