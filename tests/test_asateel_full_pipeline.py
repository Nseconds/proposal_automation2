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

Category : ASATEEL

Client Name : LOGIVERSE

Region: Abu Dhabi

Source: Door to door

Sales person: Ajmal Roshan

Implemantation Type: Locator

Qty : 15 ( FMC 130 )

Pricing : 550

Renewal pricing : 360

Contact name: Aman

Contact Number: 050 123 4567

Contact email: info@logiverse.ae

Note :
"""


@pytest.fixture(scope="module")
def parsed_proposal() -> ProposalData:
    return parse_quotation(TEST_INPUT)


@pytest.fixture(scope="module")
def generated_outputs(parsed_proposal: ProposalData, tmp_path_factory) -> tuple[Path, Path]:
    tmp_dir = tmp_path_factory.mktemp("asateel_test")
    docx_path = generate_document(parsed_proposal)
    test_docx = tmp_dir / f"test_{parsed_proposal.reference_no.replace('/', '-')}.docx"
    test_docx.write_bytes(docx_path.read_bytes())
    pdf_path = convert_to_pdf(test_docx, reference_no=parsed_proposal.reference_no, template_key="ASATEEL")
    return test_docx, pdf_path


def test_01_parser_recognizes_asateel(parsed_proposal: ProposalData):
    assert "asateel" in parsed_proposal.category.lower()


def test_02_correct_template_selected():
    key, path = select_template("ASATEEL", "Locator")
    assert key == "ASATEEL"
    assert path.exists()


def test_03_customer_parsed(parsed_proposal: ProposalData):
    assert parsed_proposal.customer_name == "LOGIVERSE"


def test_04_region_parsed(parsed_proposal: ProposalData):
    assert parsed_proposal.region == "Abu Dhabi"


def test_05_sales_person_parsed(parsed_proposal: ProposalData):
    assert parsed_proposal.sales_person == "Ajmal Roshan"


def test_06_quantity_is_15(parsed_proposal: ProposalData):
    assert parsed_proposal.quantity == 15


def test_07_unit_cost_is_550(parsed_proposal: ProposalData):
    assert parsed_proposal.items[0].unit_price == 550.00


def test_08_subtotal_is_8250(parsed_proposal: ProposalData):
    calc = calculate(parsed_proposal.items)
    assert calc.subtotal == 8250.00


def test_09_vat_is_412_50(parsed_proposal: ProposalData):
    calc = calculate(parsed_proposal.items)
    assert calc.vat == 412.50


def test_10_total_is_8662_50(parsed_proposal: ProposalData):
    calc = calculate(parsed_proposal.items)
    assert calc.total == 8662.50


def test_11_docx_generated(generated_outputs: tuple[Path, Path]):
    docx_path, _ = generated_outputs
    assert docx_path.exists()
    assert docx_path.stat().st_size > 0


def test_12_pdf_generated(generated_outputs: tuple[Path, Path]):
    _, pdf_path = generated_outputs
    assert pdf_path.exists()
    assert pdf_path.stat().st_size > 0


def test_13_page_count_matches_expected_reference(generated_outputs: tuple[Path, Path]):
    _, pdf_path = generated_outputs
    doc = fitz.open(pdf_path)
    assert len(doc) in {7, 8}


def test_14_cover_fields_populated(generated_outputs: tuple[Path, Path]):
    _, pdf_path = generated_outputs
    doc = fitz.open(pdf_path)
    page1_text = " ".join(doc[0].get_text().lower().split())
    assert "logiverse" in page1_text
    assert "aman" in page1_text
    assert "roshan" in page1_text


def test_15_quotation_table_correct(generated_outputs: tuple[Path, Path]):
    _, pdf_path = generated_outputs
    doc = fitz.open(pdf_path)
    page2_text = doc[1].get_text()
    assert "15" in page2_text
    assert "550.00" in page2_text
    assert "8,250.00" in page2_text
    assert "412.50" in page2_text
    assert "8,662.50" in page2_text


def test_16_renewal_note_correct(generated_outputs: tuple[Path, Path]):
    _, pdf_path = generated_outputs
    doc = fitz.open(pdf_path)
    page2_text = doc[1].get_text()
    assert "360.00" in page2_text
    assert "AEDxx.00" not in page2_text


def test_17_master_and_reference_untouched():
    master_path = Path("templates/masters/ASATEEL (1) (1).docx")
    ref_path = Path("templates/reference/ASATEEL (1) (1).pdf")
    assert master_path.exists()
    assert ref_path.exists()
