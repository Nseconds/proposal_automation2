from __future__ import annotations

from pathlib import Path
import pytest
import pymupdf

from app.calculator import calculate
from app.document_engine import generate_document
from app.models import ProposalData
from app.parser import parse_quotation
from app.pdf_engine import convert_to_pdf
from app.template_selector import select_template

AL_KHABSH_INPUT = """Quotation
Category: ASATEEL
Client Name: AL KHABSH BUTCHERY
Region: Abudhabi
Source: Referral
Sales person: Umarmukthadh N
Implementation Type: Locator
Quantity: 1 (FMC 130)
ASATEEL hardware price: AED 500
Renewal pricing: AED 300
Contact Name: Walid
Contact Number: 054 787 5743
Contact Email: ba4541311@gmail.com
Note: None provided.
"""


@pytest.fixture(scope="module")
def parsed_al_khabsh() -> ProposalData:
    return parse_quotation(AL_KHABSH_INPUT)


@pytest.fixture(scope="module")
def generated_al_khabsh_outputs(parsed_al_khabsh: ProposalData, tmp_path_factory) -> tuple[Path, Path]:
    tmp_dir = tmp_path_factory.mktemp("al_khabsh_test")
    docx_path = generate_document(parsed_al_khabsh)
    test_docx = tmp_dir / "al_khabsh_butchery_asateel.docx"
    test_docx.write_bytes(docx_path.read_bytes())
    pdf_path = convert_to_pdf(test_docx, reference_no=parsed_al_khabsh.reference_no, template_key="ASATEEL")
    return test_docx, pdf_path


def test_01_template_selection():
    key, path = select_template("ASATEEL", "Locator")
    assert key == "ASATEEL"
    assert path.exists()


def test_02_parser_al_khabsh(parsed_al_khabsh: ProposalData):
    assert parsed_al_khabsh.customer_name == "AL KHABSH BUTCHERY"
    assert parsed_al_khabsh.customer.contact_name == "Walid"
    assert parsed_al_khabsh.sales_person == "Umarmukthadh N"
    assert parsed_al_khabsh.quantity == 1


def test_03_calculations_al_khabsh(parsed_al_khabsh: ProposalData):
    calc = calculate(parsed_al_khabsh.items)
    assert calc.subtotal == 500.00
    assert calc.vat == 25.00
    assert calc.total == 525.00


def test_04_cover_fields_no_duplication_or_leakage(generated_al_khabsh_outputs: tuple[Path, Path]):
    _, pdf_path = generated_al_khabsh_outputs
    doc = pymupdf.open(pdf_path)
    page1_text = doc[0].get_text()

    # Check correct customer and contact
    assert "AL KHABSH BUTCHERY" in page1_text
    assert "Walid" in page1_text
    assert "Umarmukthadh N" in page1_text
    assert "Reference No:" in page1_text
    assert "Date:" in page1_text
    assert "To:" in page1_text
    assert "Attn:" in page1_text
    assert "Prepared by:" in page1_text

    # No old LOGIVERSE or Aman leaking
    assert "LOGIVERSE" not in page1_text
    assert "Aman" not in page1_text
    assert "Ajmal Roshan" not in page1_text


def test_05_quotation_page_pricing_and_renewal(generated_al_khabsh_outputs: tuple[Path, Path]):
    _, pdf_path = generated_al_khabsh_outputs
    doc = pymupdf.open(pdf_path)
    page2_text = doc[1].get_text()

    # Greeting and Intro
    assert "Dear Walid" in page2_text
    assert "M/S AL KHABSH BUTCHERY" in page2_text

    # Table numbers
    assert "500.00" in page2_text
    assert "25.00" in page2_text
    assert "525.00" in page2_text

    # Verify no duplicate hardware row text
    # In table text, 500.00 appears twice for subtotal line (unit cost and total cost)
    # Ensure there is no separate second product line row inserted
    lines = [line.strip() for line in page2_text.splitlines() if line.strip()]
    assert "ASATEEL hardware price" not in page2_text

    # Renewal note
    assert "300.00" in page2_text
    assert "AEDxx.00" not in page2_text


def test_06_hardware_specification_page(generated_al_khabsh_outputs: tuple[Path, Path]):
    _, pdf_path = generated_al_khabsh_outputs
    doc = pymupdf.open(pdf_path)
    page3_text = doc[2].get_text()
    assert "Hardware specification (FMC130):" in page3_text
    assert "FMC130 is integrated with LTE" in page3_text
    assert "Integrated Li-Ion back-up battery" in page3_text


def test_07_terms_and_confirmation_pages(generated_al_khabsh_outputs: tuple[Path, Path]):
    _, pdf_path = generated_al_khabsh_outputs
    doc = pymupdf.open(pdf_path)
    page4_text = doc[3].get_text()
    assert "Terms and Conditions:" in page4_text
    assert "Delivery Time" in page4_text
    assert "Confirmation and Acceptance:" in page4_text
    assert "For Synosys Technologies LLC" in page4_text


def test_08_benefits_page_sections(generated_al_khabsh_outputs: tuple[Path, Path]):
    _, pdf_path = generated_al_khabsh_outputs
    doc = pymupdf.open(pdf_path)
    assert len(doc) in {7, 8}
    page_idx = 4 if len(doc) == 7 else 5
    page_text = doc[page_idx].get_text()
    assert "Benefits of GPS Tracking System" in page_text
    assert "Improve Customer Service:" in page_text
    assert "Reduce Fuel Costs:" in page_text
    assert "Reduce Labor Costs:" in page_text
    assert "Improve Supervision and Safety:" in page_text
    assert "Increase Revenue:" in page_text


def test_09_how_locator_page(generated_al_khabsh_outputs: tuple[Path, Path]):
    _, pdf_path = generated_al_khabsh_outputs
    doc = pymupdf.open(pdf_path)
    page_idx = 5 if len(doc) == 7 else 6
    page_text = doc[page_idx].get_text()
    assert "How the LOCATOR makes a difference to you?" in page_text
    assert "The only UAE company providing a wide range of tracking products" in page_text
    assert "annual software licensing costing." in page_text


def test_10_clientele_page_intact(generated_al_khabsh_outputs: tuple[Path, Path]):
    _, pdf_path = generated_al_khabsh_outputs
    doc = pymupdf.open(pdf_path)
    assert len(doc) in {7, 8}
    page_rect = doc[len(doc) - 1].rect
    assert abs(page_rect.width - 595.32) < 2.0
    assert abs(page_rect.height - 841.92) < 2.0
