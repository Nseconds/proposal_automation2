from __future__ import annotations

import zipfile
from pathlib import Path
from lxml import etree
import pytest
import pymupdf

from app.models import ProposalData, CustomerInfo, QuotationItem, RenewalInfo
from app.parser import parse_quotation
from app.document_engine import generate_document
from app.pdf_engine import convert_to_pdf
from app.note_filter import classify_note, get_customer_facing_notes, NoteClassification

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}

SAMPLE_QUOTATIONS = {
    "LOCATOR Lite": """*Quotation*
*category* : lite
Client name : Test Customer Lite
Region : Dubai
Sales Person : Ajmal Roshan
Implementation Type : locator
Quantity : 2
Price :
Hw : 270
Subs : 320
Renewal:
320
Contact Name : Mr. Test Lite
""",
    "LOCATOR Lite Rental": """*Quotation*
*category* : lite
Client name : Test Customer Lite Rental
Region : Dubai
Sales Person : Ajmal Roshan
Implementation Type : rental
Quantity : 2
Price :
Subs : 37 x 12
Renewal:
444
Contact Name : Mr. Test Lite Rental
""",
    "LOCATOR Pro": """*Quotation*
*category* : pro
Client name : Test Customer Pro
Region : Dubai
Sales Person : Ajmal Roshan
Implementation Type : locator
Quantity : 2
Price :
Hw : 300
Subs : 360
Renewal:
360
Contact Name : Mr. Test Pro
""",
    "LOCATOR Pro Rental": """*Quotation*
*category* : pro
Client name : Test Customer Pro Rental
Region : Dubai
Sales Person : Ajmal Roshan
Implementation Type : rental
Quantity : 2
Price :
Subs : 45 x 12
Renewal:
540
Contact Name : Mr. Test Pro Rental
""",
    "ASATEEL": """*Quotation*
*category* : asateel
Client name : Test Customer Asateel
Region : Abu Dhabi
Sales Person : Ajmal Roshan
Implementation Type : asateel
Quantity : 2
Price :
Hw : 350
Subs : 360
Renewal:
360
Contact Name : Mr. Test Asateel
""",
}


# ==============================================================================
# FIX A: FOOTER REFERENCE FORMAT TESTS (ALL 5 TEMPLATES)
# ==============================================================================

@pytest.mark.parametrize("template_name, raw_input", list(SAMPLE_QUOTATIONS.items()))
def test_footer_reference_format_all_templates(template_name: str, raw_input: str):
    proposal = parse_quotation(raw_input)
    # Ensure a non-empty, distinct reference number
    ref_no = proposal.reference_no
    assert ref_no, f"Reference number must be generated for {template_name}"

    docx_path = generate_document(proposal)
    assert docx_path.exists(), f"DOCX generation failed for {template_name}"

    with zipfile.ZipFile(docx_path, "r") as z:
        # 1. Inspect footer1.xml
        assert "word/footer1.xml" in z.namelist(), f"footer1.xml missing for {template_name}"
        footer_xml = z.read("word/footer1.xml")
        root = etree.fromstring(footer_xml)

        footer_ps = root.xpath("//w:p", namespaces=NS)
        footer_texts = ["".join(p.xpath(".//w:t/text()", namespaces=NS)).strip() for p in footer_ps]
        footer_direct_texts = ["".join(p.xpath("./w:r/w:t/text()", namespaces=NS)).strip() for p in footer_ps]

        # 2. Check dynamic reference number exists without "Ref No."
        matching_refs = [t for t in footer_direct_texts if ref_no in t]
        assert len(matching_refs) > 0, (
            f"[{template_name}] Reference number '{ref_no}' not found in footer runs. Texts: {footer_direct_texts}"
        )

        for ref_text in matching_refs:
            assert not ref_text.startswith("Ref No."), (
                f"[{template_name}] Footer reference must NOT start with 'Ref No.': got '{ref_text}'"
            )
            assert not ref_text.startswith("Ref No"), (
                f"[{template_name}] Footer reference must NOT start with 'Ref No': got '{ref_text}'"
            )
            assert ref_text == ref_no, (
                f"[{template_name}] Footer reference should be exactly '{ref_no}', got '{ref_text}'"
            )

        # 3. Check that "Ref No." prefix does not appear anywhere in footer runs
        for t in footer_texts:
            assert "Ref No." not in t, f"[{template_name}] 'Ref No.' found in footer text: '{t}'"

        # 4. Check Cover-page "Reference No:" label remains intact in word/document.xml
        doc_xml = z.read("word/document.xml")
        doc_root = etree.fromstring(doc_xml)
        doc_texts = ["".join(p.xpath(".//w:t/text()", namespaces=NS)).strip() for p in doc_root.xpath("//w:p", namespaces=NS)]

        ref_labels = [t for t in doc_texts if "Reference No:" in t]
        assert len(ref_labels) > 0, (
            f"[{template_name}] Cover-page 'Reference No:' label must remain intact!"
        )

        # 5. Check other cover-page labels remain intact
        all_doc_text = " ".join(doc_texts)
        assert "Date:" in all_doc_text, f"[{template_name}] 'Date:' label must remain intact"
        assert "To:" in all_doc_text, f"[{template_name}] 'To:' label must remain intact"
        assert "Attn:" in all_doc_text, f"[{template_name}] 'Attn:' label must remain intact"


def test_footer_reference_custom_format_not_hardcoded():
    """Verify that multiple dynamic reference number formats work across templates without hardcoding."""
    custom_refs = [
        "IMEF_4812/10/2026",
        "AASST_4813/10/2026",
        "PTWAL_4808/10/2026",
        "ID_4824/10/2026",
        "STL_4941/08/2026",
    ]

    for custom_ref in custom_refs:
        proposal = parse_quotation(SAMPLE_QUOTATIONS["LOCATOR Pro"])
        proposal.reference_no = custom_ref
        docx_path = generate_document(proposal)

        with zipfile.ZipFile(docx_path, "r") as z:
            footer_root = etree.fromstring(z.read("word/footer1.xml"))
            footer_direct = ["".join(p.xpath("./w:r/w:t/text()", namespaces=NS)).strip() for p in footer_root.xpath("//w:p", namespaces=NS)]
            matching = [t for t in footer_direct if custom_ref in t]
            assert len(matching) > 0, f"Custom ref {custom_ref} not found in footer"
            for t in matching:
                assert t == custom_ref, f"Expected exactly '{custom_ref}', got '{t}'"
                assert "Ref No" not in t


# ==============================================================================
# FIX B: NOTE FILTERING UNIT & INTEGRATION TESTS
# ==============================================================================

def test_note_filtering_case_1_internal_instruction_excluded():
    """Case 1: Note: Pls share it — exclude internal instruction from customer-facing notes."""
    raw = "Note: Pls share it"
    assert classify_note("Pls share it") == NoteClassification.INTERNAL_INSTRUCTION
    assert get_customer_facing_notes("Pls share it") == []


def test_note_filtering_case_2_empty_notes():
    """Case 2: Empty note — do not generate an empty NOTE entry."""
    for empty_input in ["", "   ", "N/A", "NA", "none", "nil", "[blank]", "-", "--"]:
        assert classify_note(empty_input) == NoteClassification.EMPTY
        assert get_customer_facing_notes(empty_input) == []


def test_note_filtering_case_3_genuine_noc_migration():
    """Case 3: Genuine migration/NOC requirement — preserve."""
    note = "Client has to provide NOC for the current devices before migration can be completed."
    assert classify_note(note) == NoteClassification.CUSTOMER_FACING
    assert get_customer_facing_notes(note) == [note]


def test_note_filtering_case_4_genuine_installation_instruction():
    """Case 4: Genuine installation instruction — preserve."""
    note = "Installation must be completed after 6 PM."
    assert classify_note(note) == NoteClassification.CUSTOMER_FACING
    assert get_customer_facing_notes(note) == [note]


def test_note_filtering_case_5_multiple_legitimate_notes():
    """Case 5: Multiple legitimate notes — preserve order and meaning."""
    notes_multiline = (
        "Line 1: Installation requires site access approval.\n"
        "Line 2: Client must provide access permits.\n"
        "Line 3: Technicians available from 9 AM to 5 PM."
    )
    extracted = get_customer_facing_notes(notes_multiline)
    assert len(extracted) == 3
    assert extracted[0] == "Line 1: Installation requires site access approval."
    assert extracted[1] == "Line 2: Client must provide access permits."
    assert extracted[2] == "Line 3: Technicians available from 9 AM to 5 PM."


def test_note_filtering_case_6_renewal_plus_internal_instruction():
    """Case 6: Renewal note plus internal sharing instruction — keep renewal note, exclude instruction."""
    raw = """*Quotation*
*category* : lite
Client name : Test Case 6 Corp
Implementation Type : locator
Quantity : 1
Price :
Subs : 320
Renewal:
320
Note: Pls share it
"""
    proposal = parse_quotation(raw)
    assert proposal.note == "Pls share it" # Preserved on raw model
    assert proposal.customer_facing_notes == [] # Filtered for customer

    docx_path = generate_document(proposal)
    with zipfile.ZipFile(docx_path, "r") as z:
        doc_xml = z.read("word/document.xml")
        root = etree.fromstring(doc_xml)
        all_text = " ".join("".join(p.xpath(".//text()")).strip() for p in root.xpath("//w:p", namespaces=NS))

        # Check renewal note is present
        assert "Annual Subscription charges from Second year onwards" in all_text
        assert "320" in all_text

        # Check internal instruction is NOT present in customer document
        assert "Pls share" not in all_text
        assert "b. Pls share" not in all_text


def test_note_filtering_case_7_renewal_plus_genuine_user_note():
    """Case 7: Renewal note plus genuine user note — keep both without duplication."""
    raw = """*Quotation*
*category* : lite
Client name : Test Case 7 Corp
Implementation Type : locator
Quantity : 1
Price :
Subs : 320
Renewal:
320
Note: Customer must provide access to the installation site.
"""
    proposal = parse_quotation(raw)
    assert len(proposal.customer_facing_notes) == 1
    assert proposal.customer_facing_notes[0] == "Customer must provide access to the installation site."

    docx_path = generate_document(proposal)
    with zipfile.ZipFile(docx_path, "r") as z:
        doc_xml = z.read("word/document.xml")
        root = etree.fromstring(doc_xml)
        all_text = " ".join("".join(p.xpath(".//text()")).strip() for p in root.xpath("//w:p", namespaces=NS))

        # Both entries must be present
        assert "a. Annual Subscription charges from Second year onwards" in all_text
        assert "b. Customer must provide access to the installation site." in all_text

        # Ensure no duplication of renewal note
        assert all_text.count("Annual Subscription charges from Second year onwards") == 1


def test_note_filtering_case_8_ambiguous_note_preserved():
    """Case 8: Ambiguous note — do not silently discard it."""
    ambiguous_note = "Gate pass security clearance required prior to entry."
    classification = classify_note(ambiguous_note)
    assert classification in (NoteClassification.CUSTOMER_FACING, NoteClassification.AMBIGUOUS)
    assert get_customer_facing_notes(ambiguous_note) == [ambiguous_note]


def test_note_filtering_case_9_no_user_provided_note():
    """Case 9: No user-provided note — retain only applicable automatic conditions."""
    raw = """*Quotation*
*category* : lite
Client name : Test Case 9 Corp
Implementation Type : locator
Quantity : 1
Price :
Subs : 320
Renewal:
320
"""
    proposal = parse_quotation(raw)
    assert proposal.note == ""
    assert proposal.customer_facing_notes == []

    docx_path = generate_document(proposal)
    with zipfile.ZipFile(docx_path, "r") as z:
        doc_xml = z.read("word/document.xml")
        root = etree.fromstring(doc_xml)
        all_text = " ".join("".join(p.xpath(".//text()")).strip() for p in root.xpath("//w:p", namespaces=NS))

        assert "Annual Subscription charges from Second year onwards" in all_text
        assert "b." not in all_text # No item b when no user notes exist


@pytest.mark.parametrize("template_name, base_raw", list(SAMPLE_QUOTATIONS.items()))
def test_note_filtering_case_10_all_five_templates(template_name: str, base_raw: str):
    """Case 10: All five templates — verify generated document excludes internal notes and retains renewal condition."""
    # Test A: With internal instruction "Note: Pls share it"
    raw_with_internal = base_raw + "\nNote: Pls share it\n"
    prop_internal = parse_quotation(raw_with_internal)
    docx_internal = generate_document(prop_internal)

    with zipfile.ZipFile(docx_internal, "r") as z:
        root = etree.fromstring(z.read("word/document.xml"))
        all_text = " ".join("".join(p.xpath(".//text()")).strip() for p in root.xpath("//w:p", namespaces=NS))

        # 1. Renewal note exists
        if template_name == "ASATEEL":
            assert "ASATEEL Renewal charges from Second year onwards" in all_text
        else:
            assert "Annual Subscription charges from Second year onwards" in all_text

        # 2. Internal instruction excluded
        assert "Pls share" not in all_text
        assert "b. Pls share" not in all_text

    # Test B: With genuine customer note
    raw_with_genuine = base_raw + "\nNote: Client must provide access permits.\n"
    prop_genuine = parse_quotation(raw_with_genuine)
    docx_genuine = generate_document(prop_genuine)

    with zipfile.ZipFile(docx_genuine, "r") as z:
        root = etree.fromstring(z.read("word/document.xml"))
        all_text = " ".join("".join(p.xpath(".//text()")).strip() for p in root.xpath("//w:p", namespaces=NS))

        # 1. Both entries present
        if template_name == "ASATEEL":
            assert "a. ASATEEL Renewal charges from Second year onwards" in all_text
        else:
            assert "a. Annual Subscription charges from Second year onwards" in all_text

        assert "b. Client must provide access permits." in all_text


# ==============================================================================
# CROSS-TEMPLATE REGRESSION: PRICING, VAT, TOTALS
# ==============================================================================

@pytest.mark.parametrize("template_name, base_raw", list(SAMPLE_QUOTATIONS.items()))
def test_cross_template_pricing_and_totals_unaffected(template_name: str, base_raw: str):
    """Verify that pricing, VAT, and totals calculations remain 100% accurate across all 5 templates."""
    proposal = parse_quotation(base_raw)
    from app.calculator import calculate
    calc = calculate(proposal.items)

    assert calc.subtotal > 0
    assert calc.vat == round(calc.subtotal * 0.05, 2)
    assert calc.total == round(calc.subtotal + calc.vat, 2)

    docx_path = generate_document(proposal)
    assert docx_path.exists()
