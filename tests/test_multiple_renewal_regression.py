from __future__ import annotations

import json
import re
from pathlib import Path
import pytest

from app.models import ProposalData, CustomerInfo, QuotationItem, RenewalInfo, RenewalItem, RenewalAmbiguity
from app.parser import parse_quotation, AmbiguousRenewalError
from app.calculator import calculate
from app.template_selector import select_template
from app.document_engine import generate_document
from app.note_filter import classify_note, get_customer_facing_notes, NoteClassification
from app.main import analyze, apply_renewal_assignment, generate_outputs, STATE


EFC_EXACT_QUOTATION = """*Quotation*

*category* : lite

Client name : Efc fitout contracting

Region : Dubai

Sales Person : ajmal

Lead Source : company

Implementation Type : locator ( existing )

Quantity : 4

Price :

Hw : 300 x 01 nos
Subs : 330 x 01 nos
Dash cam ( 1+1) : 850 aed x 4 nos
Cloud : 150 x 4 nos
Data card : 280 x 04 nos
Installation: 150x 4 nos

Renewal:
330 aed
150 aed

Contact Name : Mr. Rizwan
Contact Number : +971 50 451 2540
Contact Email :

Note :
ols share
"""

EFC_EXPLICIT_RENEWAL_QUOTATION = """*Quotation*

*category* : lite

Client name : Efc fitout contracting

Region : Dubai

Sales Person : ajmal

Lead Source : company

Implementation Type : locator ( existing )

Quantity : 4

Price :

Hw : 300 x 01 nos
Subs : 330 x 01 nos
Dash cam ( 1+1) : 850 aed x 4 nos
Cloud : 150 x 4 nos
Data card : 280 x 04 nos
Installation: 150x 4 nos

Renewal:
Subs : 330 AED
Cloud : 150 AED

Contact Name : Mr. Rizwan
Contact Number : +971 50 451 2540
Contact Email :

Note :
ols share
"""


def test_1_exact_efc_quotation_ambiguous_renewal_raises_clear_error():
    """Requirement 1 & 5: Exact EFC quotation has unlabelled 150 AED which matches both
    Cloud and Installation. Must not guess; must raise clear, actionable validation error.
    """
    with pytest.raises(ValueError) as excinfo:
        parse_quotation(EFC_EXACT_QUOTATION)

    error_msg = str(excinfo.value)
    assert "Ambiguous renewal price" in error_msg
    assert "150 aed" in error_msg
    # Must identify the multiple candidate quotation items
    assert "Cloud" in error_msg or "cloud" in error_msg
    assert "Installation" in error_msg or "installation" in error_msg
    # Must offer actionable guidance with explicit charge labels
    assert "explicit charge labels" in error_msg

    # Verify that the exception is AmbiguousRenewalError and carries partial_proposal
    assert isinstance(excinfo.value, AmbiguousRenewalError)
    assert excinfo.value.amount == 150.0
    assert excinfo.value.partial_proposal is not None
    assert len(excinfo.value.partial_proposal.items) == 6


def test_2_multiple_explicitly_labelled_renewals():
    """Requirement 2: When explicit charge labels are supplied under Renewal,
    parse and associate them cleanly without guessing or error.
    """
    proposal = parse_quotation(EFC_EXPLICIT_RENEWAL_QUOTATION)

    assert proposal.category == "lite"
    assert proposal.customer.display_name == "Efc Fitout Contracting"
    assert proposal.region == "Dubai"
    assert proposal.sales_person.lower() == "ajmal"
    assert proposal.lead_source == "company"
    assert proposal.implementation_type == "locator"
    assert proposal.quantity == 4
    assert proposal.customer.contact_name == "Mr. Rizwan"
    assert proposal.customer.contact_number == "+971 50 451 2540"

    # Verify all 6 quotation items and charge distinctions
    assert len(proposal.items) == 6
    hw = next(i for i in proposal.items if i.product == "hardware")
    assert hw.unit_price == 300.0
    assert hw.quantity == 1

    subs = next(i for i in proposal.items if i.product == "subscription")
    assert subs.unit_price == 330.0
    assert subs.quantity == 1

    dashcam = next(i for i in proposal.items if i.product == "dashcam")
    assert dashcam.unit_price == 850.0
    assert dashcam.quantity == 4

    cloud = next(i for i in proposal.items if i.product == "cloud_subscription")
    assert cloud.unit_price == 150.0
    assert cloud.quantity == 4

    datacard = next(i for i in proposal.items if i.product == "data_card_512gb")
    assert datacard.unit_price == 280.0
    assert datacard.quantity == 4

    inst = next(i for i in proposal.items if i.product == "installation")
    assert inst.unit_price == 150.0
    assert inst.quantity == 4

    # Financial calculation
    calc = calculate(proposal.items)
    assert calc.subtotal == 6350.0  # 300*1 + 330*1 + 850*4 + 150*4 + 280*4 + 150*4 = 6350
    assert calc.vat == 317.50
    assert calc.total == 6667.50

    # Renewal items verification
    assert proposal.renewal.amount == 330.0
    assert len(proposal.renewal.items) == 2
    assert proposal.renewal.items[0].product == "subscription"
    assert proposal.renewal.items[0].amount == 330.0
    assert proposal.renewal.items[1].product == "cloud_subscription"
    assert proposal.renewal.items[1].amount == 150.0


def test_3_two_unlabeled_renewal_prices_with_documented_unambiguous_mapping():
    """Requirement 3: When multiple unlabelled renewal prices uniquely match distinct
    quotation items (or when explicit renewal_mapping is supplied), they are safely
    associated without ambiguity.
    """
    # Case A: Distinct unit prices allow unambiguous unique matching
    raw_quote = """*category* : lite
Client name : Unique Match Test LLC
Implementation Type : locator
Quantity : 5

Price :
Subs : 330 x 05 nos
Data card : 280 x 05 nos

Renewal:
330 aed
280 aed
"""
    proposal = parse_quotation(raw_quote)
    assert len(proposal.renewal.items) == 2
    assert proposal.renewal.items[0].product == "subscription"
    assert proposal.renewal.items[0].amount == 330.0
    assert proposal.renewal.items[1].product == "data_card_512gb"
    assert proposal.renewal.items[1].amount == 280.0

    # Case B: Programmatic renewal_mapping documents unambiguous mapping for duplicate prices
    proposal_mapped = parse_quotation(EFC_EXACT_QUOTATION, renewal_mapping={"150 aed": "Cloud"})
    assert len(proposal_mapped.renewal.items) == 2
    assert proposal_mapped.renewal.items[0].product == "subscription"
    assert proposal_mapped.renewal.items[0].amount == 330.0
    assert proposal_mapped.renewal.items[1].product == "cloud_subscription"
    assert proposal_mapped.renewal.items[1].amount == 150.0
    assert not proposal_mapped.has_unresolved_renewal


def test_4_two_items_with_the_same_price_remain_distinct():
    """Requirement 4 & 5: Cloud and Installation both have unit price 150 AED.
    They must remain separate items in proposal.items and not be merged or overwritten.
    """
    proposal = parse_quotation(EFC_EXPLICIT_RENEWAL_QUOTATION)
    cloud_items = [i for i in proposal.items if i.product == "cloud_subscription"]
    inst_items = [i for i in proposal.items if i.product == "installation"]

    assert len(cloud_items) == 1
    assert len(inst_items) == 1
    assert cloud_items[0].unit_price == 150.0
    assert inst_items[0].unit_price == 150.0
    assert cloud_items[0].product != inst_items[0].product
    assert cloud_items[0].description != inst_items[0].description


def test_5_ambiguous_renewal_amount_produces_clear_error():
    """Requirement 5: Ambiguous renewal amounts that match multiple items or no items
    must fail validation safely with descriptive errors identifying the ambiguous price.
    """
    # Case A: Matches no item
    raw_quote_no_match = """*category* : lite
Client name : No Match Test LLC
Implementation Type : locator
Quantity : 1

Price :
Subs : 320

Renewal:
320
999
"""
    with pytest.raises(ValueError) as exc:
        parse_quotation(raw_quote_no_match)
    assert "Ambiguous renewal price" in str(exc.value)
    assert "999" in str(exc.value)

    # Case B: Matches multiple items
    raw_quote_duplicate = """*category* : lite
Client name : Multi Match Test LLC
Implementation Type : locator
Quantity : 1

Price :
Subs : 320
Item A : 100
Item B : 100

Renewal:
320
100
"""
    with pytest.raises(ValueError) as exc:
        parse_quotation(raw_quote_duplicate)
    assert "Ambiguous renewal price" in str(exc.value)
    assert "100" in str(exc.value)


def test_6_resolving_ambiguity_in_review_ui_allows_generation(tmp_path: Path):
    """Requirement 6: In the Gradio parsed-proposal review UI:
    1. analyze() preserves all parsed items and calculations on ambiguous renewal.
    2. generate_outputs() blocks document generation while ambiguity is unresolved.
    3. apply_renewal_assignment() assigns the renewal amount to the selected candidate.
    4. generate_outputs() successfully generates proposal outputs once resolved.
    """
    STATE.clear()

    # Step 1: Analyze exact quotation with ambiguous 150 AED renewal
    parsed_json_str, subtotal_txt, vat_txt, total_txt, status_txt, gr_group, gr_drop, gr_info = analyze(EFC_EXACT_QUOTATION)

    # Verify parsed details and calculations are preserved
    summary = json.loads(parsed_json_str)
    assert summary["customer"].lower() == "efc fitout contracting"
    assert len(summary["items"]) == 6
    assert subtotal_txt == "AED 6,350.00"
    assert vat_txt == "AED 317.50"
    assert total_txt == "AED 6,667.50"
    assert "ACTION REQUIRED" in status_txt
    assert "150 aed" in status_txt

    # Verify dropdown options contain the candidate items
    choices = gr_drop.get("choices", [])
    assert len(choices) == 2
    assert any("cloud" in c.lower() for c in choices)
    assert any("installation" in c.lower() for c in choices)

    # Step 2: Ensure document generation is blocked while ambiguity is unresolved
    docx_out, pdf_out, gen_status = generate_outputs(EFC_EXACT_QUOTATION)
    assert docx_out is None
    assert pdf_out is None
    assert "Ambiguous renewal price '150 aed' has not been assigned" in gen_status

    # Step 3: User resolves ambiguity in UI by selecting Cloud charges
    cloud_choice = next(c for c in choices if "cloud" in c.lower())
    upd_json_str, upd_status, upd_group, upd_drop, upd_info = apply_renewal_assignment(cloud_choice)

    assert "successfully assigned" in upd_status
    upd_summary = json.loads(upd_json_str)
    assert len(upd_summary["renewal"]["items"]) == 2
    assert upd_summary["renewal"]["items"][0]["amount"] == 330.0
    assert upd_summary["renewal"]["items"][1]["amount"] == 150.0
    assert upd_summary["renewal"]["items"][1]["product"] == "cloud_subscription"

    # Step 4: Now document generation proceeds cleanly without forcing quotation rewrite
    docx_out, pdf_out, gen_status = generate_outputs(EFC_EXACT_QUOTATION)
    assert docx_out is not None
    assert Path(docx_out).exists()
    assert Path(docx_out).stat().st_size > 0
    assert "SUCCESS" in gen_status


def test_7_existing_single_renewal_quotations_continue_to_work():
    """Requirement 7: Existing single-price renewal inputs continue to set
    proposal.renewal.amount and work transparently with float comparisons.
    """
    raw_quote = """*category* : lite
Client name : Single Renewal Test LLC
Implementation Type : locator
Quantity : 10

Price :
Hw : 280
Subs : 320

Renewal:
320 AED
"""
    proposal = parse_quotation(raw_quote)
    assert proposal.renewal.amount == 320.0
    assert proposal.renewal == 320.0
    assert len(proposal.renewal.items) == 1
    assert proposal.renewal.items[0].amount == 320.0


def test_8_all_supported_templates_remain_unaffected(tmp_path: Path):
    """Requirement 8: Test proposal generation with multiple renewals across all
    supported templates: LOCATOR Lite, LOCATOR Lite Rental, LOCATOR Pro, LOCATOR Pro Rental, ASATEEL.
    """
    templates_to_test = [
        ("lite", "locator", "LOCATOR Lite"),
        ("lite rental", "rental", "LOCATOR Lite Rental"),
        ("pro", "locator", "LOCATOR Pro"),
        ("pro rental", "rental", "LOCATOR Pro Rental"),
        ("asateel", "asateel", "ASATEEL"),
    ]

    for cat, impl, expected_key in templates_to_test:
        key, tpath = select_template(cat, impl)
        assert key == expected_key
        assert tpath.exists()

        quote_text = f"""*category* : {cat}
Client name : Test Multi Renewal Enterprise
Implementation Type : {impl}
Quantity : 2

Price :
Hw : 300
Subs : 330
Cloud : 150

Renewal:
Subs : 330 AED
Cloud : 150 AED

Note :
Delivery within 5 business days.
"""
        proposal = parse_quotation(quote_text)
        assert len(proposal.renewal.items) == 2

        docx_path = generate_document(proposal)
        assert docx_path.exists()
        assert docx_path.stat().st_size > 0


def test_9_financial_calculations_remain_unchanged():
    """Financial integrity:
    1. Subtotal, VAT, and Total are calculated solely from quotation items.
    2. Renewal charges are NOT added into initial quotation subtotal.
    3. One-time charges (Installation, Hardware, Data Card) remain separate from renewals.
    """
    proposal = parse_quotation(EFC_EXPLICIT_RENEWAL_QUOTATION)
    calc = calculate(proposal.items)

    expected_subtotal = (300.0 * 1) + (330.0 * 1) + (850.0 * 4) + (150.0 * 4) + (280.0 * 4) + (150.0 * 4)
    expected_vat = round(expected_subtotal * 0.05, 2)
    expected_total = expected_subtotal + expected_vat

    assert calc.subtotal == expected_subtotal == 6350.0
    assert calc.vat == expected_vat == 317.50
    assert calc.total == expected_total == 6667.50

    # Ensure one-time charges are NOT included in renewal items
    renewal_products = {item.product for item in proposal.renewal.items}
    assert "installation" not in renewal_products
    assert "hardware" not in renewal_products
    assert "dashcam" not in renewal_products


def test_10_note_filtering_excludes_ols_share_and_preserves_genuine_notes():
    """Internal workflow note 'ols share' is filtered out.
    Legitimate commercial/operational notes are preserved.
    """
    # Standalone 'ols share'
    assert classify_note("ols share") == NoteClassification.INTERNAL_INSTRUCTION
    assert get_customer_facing_notes("ols share") == []

    # Mixed note with genuine commercial requirement
    mixed_note = "Warranty: 3-year replacement guarantee on hardware.\nols share"
    filtered = get_customer_facing_notes(mixed_note)
    assert len(filtered) == 1
    assert "Warranty: 3-year replacement guarantee on hardware." in filtered[0]
    assert "ols share" not in filtered[0]
