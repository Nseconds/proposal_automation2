from __future__ import annotations

from pathlib import Path
import pytest
import pymupdf

from app.document_engine import generate_document
from app.models import ProposalData
from app.parser import parse_quotation
from app.pdf_engine import convert_to_pdf
from app.template_selector import select_template

TEST_LOGIVERSE_INPUT = """*Quotation*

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

TEST_AL_KHABSH_INPUT = """Quotation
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
def logiverse_pdf(tmp_path_factory) -> Path:
    proposal = parse_quotation(TEST_LOGIVERSE_INPUT)
    tmp_dir = tmp_path_factory.mktemp("asateel_logiverse")
    docx_path = generate_document(proposal)
    test_docx = tmp_dir / f"test_{proposal.reference_no.replace('/', '-')}.docx"
    test_docx.write_bytes(docx_path.read_bytes())
    pdf_path = convert_to_pdf(test_docx, reference_no=proposal.reference_no, template_key="ASATEEL")
    return pdf_path


@pytest.fixture(scope="module")
def al_khabsh_pdf(tmp_path_factory) -> Path:
    proposal = parse_quotation(TEST_AL_KHABSH_INPUT)
    tmp_dir = tmp_path_factory.mktemp("asateel_alkhabsh")
    docx_path = generate_document(proposal)
    test_docx = tmp_dir / f"test_{proposal.reference_no.replace('/', '-')}.docx"
    test_docx.write_bytes(docx_path.read_bytes())
    pdf_path = convert_to_pdf(test_docx, reference_no=proposal.reference_no, template_key="ASATEEL")
    return pdf_path


def test_01_template_selection_resolves_edited_master():
    key, path = select_template("ASATEEL", "Locator")
    assert key == "ASATEEL"
    assert path.exists()
    assert "ASATEEL (1) _edited.docx" in path.name


def test_02_total_page_count_matches_new_edited_reference(logiverse_pdf: Path, al_khabsh_pdf: Path):
    doc_logi = pymupdf.open(logiverse_pdf)
    assert len(doc_logi) == 7, f"Expected 7 pages, got {len(doc_logi)}"
    doc_logi.close()

    doc_akb = pymupdf.open(al_khabsh_pdf)
    assert len(doc_akb) == 7, f"Expected 7 pages, got {len(doc_akb)}"
    doc_akb.close()


def test_03_page4_contains_all_terms_and_confirmation_elements(logiverse_pdf: Path):
    doc = pymupdf.open(logiverse_pdf)
    page4_text = doc[3].get_text()
    norm_text = " ".join(page4_text.lower().split())

    # 1. Terms and Conditions heading
    assert "terms and conditions:" in norm_text

    # 2. Terms and Conditions table content
    assert "delivery time" in norm_text
    assert "payment terms" in norm_text
    assert "payment options" in norm_text
    assert "warranty" in norm_text
    assert "customer support" in norm_text
    assert "validity" in norm_text

    # 3. Associated terms and bullet points
    assert "hardware modules" in norm_text
    assert "free and unrestricted access must be provided" in norm_text
    assert "estimated installation time is approximately 30 minutes" in norm_text
    assert "in the event that the approved" in norm_text
    assert "no objection certificate" in norm_text
    assert "quoted prices are exclusive of any additional charges" in norm_text

    # 4. Concluding paragraph
    assert "we trust that this offer meets your requirements" in norm_text

    # 5. Horizontal separator
    assert "_____" in page4_text

    # 6. Confirmation and Acceptance heading
    assert "confirmation and acceptance:" in norm_text

    # 7. Confirmation and acceptance paragraph
    assert "we hereby confirm and accept the prices, terms, and conditions" in norm_text

    # 8. Both company signature labels
    assert "for the customer:" in norm_text
    assert "for synosys technologies llc" in norm_text

    # 9. Name and Signature
    assert "name and signature:" in norm_text

    # 10. Date
    assert "date:" in norm_text

    doc.close()


def test_04_confirmation_not_stranded_on_page5(logiverse_pdf: Path, al_khabsh_pdf: Path):
    for pdf_path in [logiverse_pdf, al_khabsh_pdf]:
        doc = pymupdf.open(pdf_path)
        page5_text = doc[4].get_text().lower()
        assert "confirmation and acceptance" not in page5_text
        assert "for synosys technologies llc" not in page5_text
        doc.close()


def test_05_page5_is_benefits_of_gps_tracking_system(logiverse_pdf: Path):
    doc = pymupdf.open(logiverse_pdf)
    page5_text = doc[4].get_text()
    assert "Benefits of GPS Tracking System" in page5_text
    assert "Reduce Fuel Costs:" in page5_text
    assert "Improve Customer Service:" in page5_text
    doc.close()


def test_06_page6_is_how_locator_makes_difference(logiverse_pdf: Path):
    doc = pymupdf.open(logiverse_pdf)
    page6_text = doc[5].get_text()
    assert "How the LOCATOR makes a difference" in page6_text
    doc.close()


def test_07_page7_is_clean_clientele_page(logiverse_pdf: Path):
    doc = pymupdf.open(logiverse_pdf)
    page7 = doc[6]
    assert abs(page7.rect.width - 595.32) < 2.0
    assert abs(page7.rect.height - 841.92) < 2.0
    # No body text leaking onto clientele page
    page7_text = page7.get_text().strip().lower()
    assert "how the locator" not in page7_text
    assert "benefits of gps" not in page7_text
    doc.close()


def test_08_cover_and_quotation_pages_intact(logiverse_pdf: Path):
    doc = pymupdf.open(logiverse_pdf)

    # Page 1 Cover
    page1_text = doc[0].get_text()
    assert "LOGIVERSE" in page1_text
    assert "Aman" in page1_text
    assert "Ajmal Roshan" in page1_text

    # Page 2 Quotation
    page2_text = doc[1].get_text()
    assert "15" in page2_text
    assert "550.00" in page2_text
    assert "8,250.00" in page2_text
    assert "412.50" in page2_text
    assert "8,662.50" in page2_text
    assert "360.00" in page2_text

    # Page 3 Hardware
    page3_text = doc[2].get_text()
    assert "Hardware specification (FMC130):" in page3_text

    doc.close()
