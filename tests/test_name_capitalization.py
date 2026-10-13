from __future__ import annotations

import zipfile
from pathlib import Path
from lxml import etree
import pytest

from app.formatter import (
    normalize_person_name,
    normalize_company_name,
    normalize_name,
)
from app.models import CustomerInfo, ProposalData, QuotationItem
from app.document_engine import generate_document


# ============================================================================
# 1. UNIT TESTS: normalize_person_name
# ============================================================================

def test_person_name_lowercase():
    assert normalize_person_name("ajmal roshan") == "Ajmal Roshan"
    assert normalize_person_name("sergey savarotzko") == "Sergey Savarotzko"
    assert normalize_person_name("walid") == "Walid"


def test_person_name_uppercase():
    assert normalize_person_name("AJMAL ROSHAN") == "Ajmal Roshan"
    assert normalize_person_name("SERGEY SAVAROTZKO") == "Sergey Savarotzko"
    assert normalize_person_name("WALID") == "Walid"


def test_person_name_mixed_case():
    assert normalize_person_name("aJmAl rOsHaN") == "Ajmal Roshan"
    assert normalize_person_name("sErGeY sAvArOtZkO") == "Sergey Savarotzko"


def test_person_name_with_titles():
    # Preserves title and capitalizes name after it
    assert normalize_person_name("mr. test") == "Mr. Test"
    assert normalize_person_name("MR. TEST") == "Mr. Test"
    assert normalize_person_name("ms. jane doe") == "Ms. Jane Doe"
    assert normalize_person_name("mrs. smith") == "Mrs. Smith"
    assert normalize_person_name("dr. ahmed") == "Dr. Ahmed"
    assert normalize_person_name("eng. kareem") == "Eng. Kareem"
    assert normalize_person_name("prof. john") == "Prof. John"
    assert normalize_person_name("Mr.Moby") == "Mr.Moby"


def test_person_name_without_title_does_not_add_one():
    # walid should become Walid, NOT Mr. Walid
    assert normalize_person_name("walid") == "Walid"
    assert normalize_person_name("ajmal") == "Ajmal"
    assert normalize_person_name("vishnu") == "Vishnu"


def test_person_name_initials():
    assert normalize_person_name("umarmukthadh n") == "Umarmukthadh N"
    assert normalize_person_name("UMARMUKTHADH N") == "Umarmukthadh N"
    assert normalize_person_name("j.k. rowling") == "J.K. Rowling"


def test_person_name_hyphenated():
    assert normalize_person_name("jean-pierre") == "Jean-Pierre"
    assert normalize_person_name("JEAN-PIERRE") == "Jean-Pierre"
    assert normalize_person_name("mary-jane watson") == "Mary-Jane Watson"


def test_person_name_multiple_spaces():
    assert normalize_person_name("   ajmal     roshan   ") == "Ajmal Roshan"


def test_person_name_empty_and_none():
    assert normalize_person_name("") == ""
    assert normalize_person_name(None) == ""
    assert normalize_person_name("   ") == ""


# ============================================================================
# 2. UNIT TESTS: normalize_company_name
# ============================================================================

def test_company_name_acronym_preservation():
    # Baden BPO must remain Baden BPO, NOT Baden Bpo
    assert normalize_company_name("Baden BPO") == "Baden BPO"
    assert normalize_company_name("baden bpo") == "Baden BPO"
    assert normalize_company_name("BADEN BPO") == "BADEN BPO"


def test_company_name_legal_suffixes_preserved():
    # Legal suffixes must not be lowercased or lost
    assert normalize_company_name("ALPHASTEEL G R P - L.L.C - S.P.C") == "ALPHASTEEL G R P - L.L.C - S.P.C"
    assert normalize_company_name("alphasteel g r p - l.l.c - s.p.c") == "Alphasteel G R P - L.L.C - S.P.C"
    assert normalize_company_name("eastern international llc") == "Eastern International LLC"
    assert normalize_company_name("Eastern International LLC") == "Eastern International LLC"
    assert normalize_company_name("CARA JEWELLERS FZC") == "CARA JEWELLERS FZC"
    assert normalize_company_name("cara jewellers fzc") == "Cara Jewellers FZC"
    assert normalize_company_name("Gulf Trading FZE") == "Gulf Trading FZE"
    assert normalize_company_name("gulf trading fze") == "Gulf Trading FZE"


def test_company_name_standard_words():
    # Zee Stores international -> Zee Stores International
    assert normalize_company_name("Zee Stores international") == "Zee Stores International"
    assert normalize_company_name("zee stores international") == "Zee Stores International"
    assert normalize_company_name("prestige regency car wash services") == "Prestige Regency Car Wash Services"


def test_company_name_multiple_spaces():
    assert normalize_company_name("   Baden     BPO   ") == "Baden BPO"


def test_company_name_empty_and_none():
    assert normalize_company_name("") == ""
    assert normalize_company_name(None) == ""
    assert normalize_company_name("   ") == ""


def test_unified_normalize_name():
    assert normalize_name("walid", is_company=False) == "Walid"
    assert normalize_name("zee stores international", is_company=True) == "Zee Stores International"


# ============================================================================
# 3. END-TO-END TEMPLATE VERIFICATION: ALL 5 TEMPLATES
# ============================================================================

NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def _get_docx_cover_texts(docx_path: Path) -> str:
    with zipfile.ZipFile(docx_path, "r") as z:
        root = etree.fromstring(z.read("word/document.xml"))
        # Read the first section/cover paragraph or all cover text
        texts = root.xpath("//w:t/text()", namespaces=NS)
        return " ".join(texts)


def _build_test_proposal(category: str, impl_type: str, cust_name: str, contact_name: str, sales_person: str) -> ProposalData:
    return ProposalData(
        category=category,
        implementation_type=impl_type,
        customer=CustomerInfo(
            name=cust_name,
            contact_name=contact_name,
            region="Dubai",
            contact_number="050 123 4567",
            contact_email="test@example.com",
        ),
        sales_person=sales_person,
        quantity=5,
        items=[
            QuotationItem(product="hardware", description="GPS Device", unit_price=300.0, quantity=5),
            QuotationItem(product="subscription", description="Annual Software", unit_price=320.0, quantity=5),
        ],
        proposal_date="12 October 2026",
    )


@pytest.mark.parametrize("category,impl_type,expected_template", [
    ("lite", "locator", "LOCATOR Lite"),
    ("lite rental", "locator rental", "LOCATOR Lite Rental"),
    ("pro", "locator", "LOCATOR Pro"),
    ("pro rental", "locator rental", "LOCATOR Pro Rental"),
    ("asateel", "locator", "ASATEEL"),
])
def test_all_five_templates_name_capitalization_lowercase_inputs(category, impl_type, expected_template, tmp_path):
    """Test lowercase inputs are properly normalized across all 5 templates."""
    proposal = _build_test_proposal(
        category=category,
        impl_type=impl_type,
        cust_name="zee stores international",
        contact_name="ajmal roshan",
        sales_person="sergey savarotzko",
    )

    docx_path = generate_document(proposal)
    assert docx_path.exists()

    all_text = _get_docx_cover_texts(docx_path)

    # To: normalized company name
    assert "Zee Stores International" in all_text
    # Attn: normalized contact name
    assert "Ajmal Roshan" in all_text

    # Prepared by (where applicable: Lite, Lite Rental, Pro Rental, Asateel)
    if expected_template != "LOCATOR Pro":
        assert "Sergey Savarotzko" in all_text


@pytest.mark.parametrize("category,impl_type,expected_template", [
    ("lite", "locator", "LOCATOR Lite"),
    ("lite rental", "locator rental", "LOCATOR Lite Rental"),
    ("pro", "locator", "LOCATOR Pro"),
    ("pro rental", "locator rental", "LOCATOR Pro Rental"),
    ("asateel", "locator", "ASATEEL"),
])
def test_all_five_templates_acronyms_and_legal_suffixes(category, impl_type, expected_template, tmp_path):
    """Test company acronyms (BPO) and legal suffixes (L.L.C, S.P.C) preserved across all 5 templates."""
    proposal = _build_test_proposal(
        category=category,
        impl_type=impl_type,
        cust_name="ALPHASTEEL G R P - L.L.C - S.P.C",
        contact_name="mr. test",
        sales_person="umarmukthadh n",
    )

    docx_path = generate_document(proposal)
    assert docx_path.exists()

    all_text = _get_docx_cover_texts(docx_path)

    # Legal suffixes preserved
    assert "L.L.C" in all_text
    assert "S.P.C" in all_text
    # Title preserved and capitalized
    assert "Mr. Test" in all_text

    if expected_template != "LOCATOR Pro":
        assert "Umarmukthadh N" in all_text


@pytest.mark.parametrize("category,impl_type,expected_template", [
    ("lite", "locator", "LOCATOR Lite"),
    ("lite rental", "locator rental", "LOCATOR Lite Rental"),
    ("pro", "locator", "LOCATOR Pro"),
    ("pro rental", "locator rental", "LOCATOR Pro Rental"),
    ("asateel", "locator", "ASATEEL"),
])
def test_all_five_templates_single_word_contact_no_added_title(category, impl_type, expected_template, tmp_path):
    """Test that single-word name 'walid' becomes 'Walid', NOT 'Mr. Walid'."""
    proposal = _build_test_proposal(
        category=category,
        impl_type=impl_type,
        cust_name="Baden BPO",
        contact_name="walid",
        sales_person="ajmal roshan",
    )

    docx_path = generate_document(proposal)
    assert docx_path.exists()

    all_text = _get_docx_cover_texts(docx_path)

    # Baden BPO remains Baden BPO
    assert "Baden BPO" in all_text
    assert "Baden Bpo" not in all_text

    # walid becomes Walid, NOT Mr. Walid
    assert "Walid" in all_text
    assert "Mr. Walid" not in all_text


@pytest.mark.parametrize("category,impl_type,expected_template", [
    ("lite", "locator", "LOCATOR Lite"),
    ("lite rental", "locator rental", "LOCATOR Lite Rental"),
    ("pro", "locator", "LOCATOR Pro"),
    ("pro rental", "locator rental", "LOCATOR Pro Rental"),
    ("asateel", "locator", "ASATEEL"),
])
def test_all_five_templates_empty_optional_contact_name(category, impl_type, expected_template, tmp_path):
    """Test empty contact name does not crash and produces clean output."""
    proposal = _build_test_proposal(
        category=category,
        impl_type=impl_type,
        cust_name="Global Logistics LLC",
        contact_name="",
        sales_person="Ajmal Roshan",
    )

    docx_path = generate_document(proposal)
    assert docx_path.exists()
    assert docx_path.stat().st_size > 0
