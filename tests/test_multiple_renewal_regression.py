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


def test_1_exact_efc_quotation_classified_by_business_rules():
    """Requirement: Exact EFC quotation with unlabelled '330 aed' and '150 aed' in a dashcam
    quotation is classified via business rules into normal subscription (330) and dashcam renewal (150).
    Installation (150) is never matched.
    """
    proposal = parse_quotation(EFC_EXACT_QUOTATION)
    assert len(proposal.renewal.items) == 2
    assert proposal.renewal.items[0].product == "subscription"
    assert proposal.renewal.items[0].amount == 330.0
    assert proposal.renewal.items[1].product == "cloud_subscription"
    assert proposal.renewal.items[1].amount == 150.0

    # Non-dashcam quotation with unlabelled 150 AED raises clear validation error
    non_dashcam_quote = EFC_EXACT_QUOTATION.replace("Dash cam ( 1+1) : 850 aed x 4 nos\nCloud : 150 x 4 nos\n", "")
    with pytest.raises(ValueError) as excinfo:
        parse_quotation(non_dashcam_quote)
    assert "Ambiguous renewal price" in str(excinfo.value)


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
Cloud : 200 x 05 nos

Renewal:
330 aed
200 aed
"""
    proposal = parse_quotation(raw_quote)
    assert len(proposal.renewal.items) == 2
    assert proposal.renewal.items[0].product == "subscription"
    assert proposal.renewal.items[0].amount == 330.0
    assert proposal.renewal.items[1].product == "cloud_subscription"
    assert proposal.renewal.items[1].amount == 200.0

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


def test_6_ambiguous_renewal_not_silently_assigned(tmp_path: Path):
    """Requirement 6 & 8: In the review UI:
    1. analyze() refuses to silently guess ambiguous renewal prices (e.g. unlabelled 150 AED on non-dashcam matching installation).
    2. analyze() returns a clear [ERROR] Validation Error status instructing explicit charge labels.
    3. generate_outputs() blocks document generation while renewal is ambiguous.
    4. When valid dashcam quotation or explicit labels are provided, analyze() and generate_outputs() proceed cleanly with [SUCCESS].
    """
    STATE.clear()

    non_dashcam_ambiguous = """*Quotation*
Category: lite
Implementation Type: Locator
Client: Ambiguous Renewal LLC
Quantity: 1
Price:
Subs: 300 AED
Installation: 150 AED
Renewal:
300 AED
150 AED
"""

    # Step 1: Analyze non-dashcam quotation with unlabelled 150 AED renewal
    parsed_json_str, subtotal_txt, vat_txt, total_txt, status_txt = analyze(non_dashcam_ambiguous)

    # Must produce a clear validation error rather than silently guessing
    assert "ERROR" in status_txt
    assert "Ambiguous renewal price" in status_txt
    assert "150 AED" in status_txt or "150 aed" in status_txt

    # Step 2: Generation is safely blocked
    docx_out, pdf_out, gen_status = generate_outputs(non_dashcam_ambiguous)
    assert docx_out is None
    assert pdf_out is None
    assert "ERROR" in gen_status

    # Step 3: Analyze exact dashcam quotation (EFC_EXACT_QUOTATION) classified cleanly via business rules
    parsed_json_str, subtotal_txt, vat_txt, total_txt, status_txt = analyze(EFC_EXACT_QUOTATION)
    assert "SUCCESS" in status_txt
    summary = json.loads(parsed_json_str)
    assert len(summary["renewal"]["items"]) == 2
    assert summary["renewal"]["items"][0]["amount"] == 330.0
    assert summary["renewal"]["items"][1]["amount"] == 150.0

    # Step 4: Document generation succeeds for exact quotation
    docx_out, pdf_out, gen_status = generate_outputs(EFC_EXACT_QUOTATION)
    assert docx_out is not None
    assert Path(docx_out).exists()
    assert Path(docx_out).stat().st_size > 0
    assert "SUCCESS" in gen_status or "DOCX generated successfully" in gen_status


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
