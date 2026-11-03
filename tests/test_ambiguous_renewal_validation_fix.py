from __future__ import annotations

import json
from pathlib import Path
import pytest

from app.models import ProposalData, CustomerInfo, QuotationItem, RenewalInfo, RenewalItem, RenewalAmbiguity
from app.parser import parse_quotation, AmbiguousRenewalError, _normalize_product
from app.calculator import calculate
from app.template_selector import select_template
from app.document_engine import generate_document
from app.pdf_engine import convert_to_pdf
from app.note_filter import format_renewal_note_text
from app.main import analyze, generate_outputs, STATE


# Test quotations representing business cases
DASHCAM_UNLABELED_330_150_QUOTATION = """*Quotation*
Category: pro
Implementation Type: LOCATOR Pro + DASHCAM
Client: Business Rules Test LLC
Region: Dubai
Sales Person: Ajmal
Quantity: 2
Price:
Hw: 300 AED
Subs: 330 AED
Dashcam (1+1): 850 AED
Cloud: 150 AED
Installation: 150 AED
Renewal:
330 AED
150 AED
Contact: Mr. Rizwan
"""

DASHCAM_SAME_PRICE_CLOUD_AND_INSTALL_QUOTATION = """*Quotation*
Category: lite
Implementation Type: Locator + Dash cam
Client: Same Price Test LLC
Region: Dubai
Sales Person: Ajmal
Quantity: 1
Price:
Hw: 260 AED
Subs: 300 AED
Dashcam (1+1): 780 AED
Memory card: 320 AED
Cloud: 150 AED
Installation: 150 AED
Renewal:
300 AED
150 AED
Contact: Mr. Falah
"""

NON_DASHCAM_QUOTATION_WITH_UNLABELED_150 = """*Quotation*
Category: lite
Implementation Type: Locator
Client: Standard GPS Without Dashcam LLC
Region: Dubai
Sales Person: Ajmal
Quantity: 1
Price:
Hw: 260 AED
Subs: 300 AED
Installation: 150 AED
Renewal:
300 AED
150 AED
Contact: Mr. Ahmed
"""

EXPLICIT_LABELS_QUOTATION = """*Quotation*
Category: pro
Implementation Type: LOCATOR Pro + DASHCAM
Client: Explicit Labels LLC
Region: Dubai
Sales Person: Ajmal
Quantity: 1
Price:
Hw: 300 AED
Subs: 330 AED
Dashcam (1+1): 850 AED
Cloud: 150 AED
Installation: 150 AED
Renewal:
Software: 330 AED
Dashcam: 150 AED
Contact: Mr. Ali
"""


def test_1_locator_software_330_and_dashcam_150_unlabeled():
    """Requirement: LOCATOR software renewal of 330 AED plus dashcam renewal of 150 AED (unlabeled).
    Classifies 330 AED as subscription and 150 AED as dashcam renewal (cloud_subscription).
    """
    proposal = parse_quotation(DASHCAM_UNLABELED_330_150_QUOTATION)

    assert len(proposal.renewal.items) == 2
    sub_ren = proposal.renewal.items[0]
    dash_ren = proposal.renewal.items[1]

    assert sub_ren.product == "subscription"
    assert sub_ren.amount == 330.0

    assert dash_ren.product == "cloud_subscription"
    assert dash_ren.amount == 150.0

    # Ensure renewal note text formats the standard contract clause
    note_text = format_renewal_note_text(proposal, default_amount=330.0, template_type="locator")
    assert "Annual Subscription charges from Second year onwards will be AED330.00 (plus VAT)" in note_text
    assert "Cloud Subscription renewal charges will be AED150.00 (plus VAT)" in note_text
    assert "Installation" not in note_text


def test_2_cloud_and_installation_both_unit_price_150():
    """Requirement: Cloud and installation both having a unit price of 150 AED.
    The 150 AED renewal amount is classified as dashcam renewal and is NEVER assigned to installation.
    """
    proposal = parse_quotation(DASHCAM_SAME_PRICE_CLOUD_AND_INSTALL_QUOTATION)

    # First-year quotation items contain both cloud (150) and installation (150)
    cloud_item = next(i for i in proposal.items if i.product == "cloud_subscription")
    inst_item = next(i for i in proposal.items if i.product == "installation")
    assert cloud_item.unit_price == 150.0
    assert inst_item.unit_price == 150.0

    # Renewal items MUST NOT include installation
    renewal_products = [r.product for r in proposal.renewal.items]
    assert "installation" not in renewal_products
    assert renewal_products == ["subscription", "cloud_subscription"]
    assert proposal.renewal.items[1].amount == 150.0
    assert proposal.renewal.items[1].product == "cloud_subscription"


def test_3_dashcam_quotation_with_unlabeled_renewal_amounts():
    """Requirement: A dashcam quotation with unlabeled renewal amounts.
    Verifies that unlabeled renewals parse cleanly, do not raise ambiguity error,
    and first-year calculation remains completely untouched.
    """
    proposal = parse_quotation(DASHCAM_SAME_PRICE_CLOUD_AND_INSTALL_QUOTATION)
    assert not proposal.has_unresolved_renewal

    # Verify first-year calculation does NOT include renewal prices
    calc = calculate(proposal.items)
    # First year items: 260 + 300 + 780 + 320 + 150 + 150 = 1960.0
    assert calc.subtotal == 1960.0
    assert calc.vat == 98.0
    assert calc.total == 2058.0


def test_4_quotation_without_dashcam_raises_validation_error():
    """Requirement: A quotation without a dashcam.
    When a non-dashcam quotation receives an unlabeled 150 AED renewal that matches only
    a one-time installation charge, the parser must refuse to assign it to installation or
    invent a dashcam renewal, and must raise a clear validation error.
    """
    with pytest.raises(ValueError) as excinfo:
        parse_quotation(NON_DASHCAM_QUOTATION_WITH_UNLABELED_150)

    err = str(excinfo.value)
    assert "Ambiguous renewal price" in err
    assert "150 AED" in err or "150 aed" in err
    assert "explicit charge labels" in err


def test_5_explicit_labels_overriding_default_matching():
    """Requirement: Explicit labels overriding default matching.
    Support labels such as 'Software: 330 AED', 'Subs: 330 AED', 'Dashcam: 150 AED', 'Cloud: 150 AED'.
    """
    proposal = parse_quotation(EXPLICIT_LABELS_QUOTATION)
    assert len(proposal.renewal.items) == 2
    assert proposal.renewal.items[0].product == "subscription"
    assert proposal.renewal.items[0].amount == 330.0
    assert proposal.renewal.items[1].product == "cloud_subscription"
    assert proposal.renewal.items[1].amount == 150.0

    # Test reverse order with Subs and Cloud
    reverse_quote = EXPLICIT_LABELS_QUOTATION.replace(
        "Software: 330 AED\nDashcam: 150 AED",
        "Dashcam: 150 AED\nSubs: 330 AED",
    )
    rev_proposal = parse_quotation(reverse_quote)
    ren_map = {r.product: r.amount for r in rev_proposal.renewal.items}
    assert ren_map["subscription"] == 330.0
    assert ren_map["cloud_subscription"] == 150.0


def test_6_different_renewal_prices_for_different_customers():
    """Requirement: Different renewal prices for different customers.
    Confirms prices are not hardcoded to 330 or 150 AED.
    """
    # Customer A: Negotiated 360 AED software renewal and 180 AED dashcam renewal
    quote_customer_a = """*Quotation*
Category: pro
Implementation Type: LOCATOR Pro + DASHCAM
Client: Customer A Corp
Region: Abu Dhabi
Sales Person: Ajmal
Quantity: 5
Price:
Hw: 300 AED
Subs: 360 AED
Dashcam (1+1): 900 AED
Cloud: 180 AED
Installation: 150 AED
Renewal:
360 AED
180 AED
"""
    prop_a = parse_quotation(quote_customer_a)
    assert prop_a.renewal.items[0].product == "subscription"
    assert prop_a.renewal.items[0].amount == 360.0
    assert prop_a.renewal.items[1].product == "cloud_subscription"
    assert prop_a.renewal.items[1].amount == 180.0

    # Customer B: Discounted 280 AED software renewal and 120 AED dashcam renewal
    quote_customer_b = """*Quotation*
Category: lite
Implementation Type: Locator + Dash cam
Client: Customer B Logistics
Region: Sharjah
Sales Person: Ajmal
Quantity: 10
Price:
Hw: 250 AED
Subs: 280 AED
Dashcam (1+1): 750 AED
Cloud: 120 AED
Installation: 150 AED
Renewal:
280 AED
120 AED
"""
    prop_b = parse_quotation(quote_customer_b)
    assert prop_b.renewal.items[0].product == "subscription"
    assert prop_b.renewal.items[0].amount == 280.0
    assert prop_b.renewal.items[1].product == "cloud_subscription"
    assert prop_b.renewal.items[1].amount == 120.0


def test_7_ambiguous_or_unsupported_cases_producing_clear_validation_error():
    """Requirement: Ambiguous or unsupported cases producing a clear validation error.
    - Multiple dashcam renewal candidates.
    - Unfamiliar renewal pattern (e.g. 3 unlabeled renewal lines).
    """
    # Case A: Unfamiliar renewal pattern: 3 unlabeled renewal lines
    quote_3_renewals = """*Quotation*
Category: pro
Implementation Type: LOCATOR Pro + DASHCAM
Client: Unfamiliar Pattern LLC
Quantity: 1
Price:
Subs: 330 AED
Dashcam (1+1): 850 AED
Cloud: 150 AED
Installation: 150 AED
Renewal:
330 AED
150 AED
80 AED
"""
    with pytest.raises(ValueError) as exc_pattern:
        parse_quotation(quote_3_renewals)
    assert "Ambiguous renewal price" in str(exc_pattern.value)

    # Case B: Multiple dashcam renewal candidates (2 different cloud subscriptions)
    quote_multiple_cloud = """*Quotation*
Category: pro
Implementation Type: Locator + Dash cam
Client: Multiple Dashcam Candidates LLC
Quantity: 1
Price:
Subs: 330 AED
Dashcam (1+1): 850 AED
Cloud Basic: 150 AED
Cloud Premium: 250 AED
Installation: 150 AED
Renewal:
330 AED
150 AED
"""
    # Because there are multiple cloud subscription items, it must not guess
    with pytest.raises(ValueError) as exc_multi:
        parse_quotation(quote_multiple_cloud)
    assert "Ambiguous renewal price" in str(exc_multi.value)

    # Case C: Conflicting explicit labels
    quote_conflicting = """*Quotation*
Category: lite
Implementation Type: Locator
Client: Conflicting Labels LLC
Quantity: 1
Price:
Subs: 300 AED
Installation: 150 AED
Renewal:
Subs: 300 AED
Subs: 330 AED
"""
    with pytest.raises(ValueError) as exc_conflict:
        parse_quotation(quote_conflicting)
    assert "Conflicting renewal labels" in str(exc_conflict.value)


def test_8_existing_templates_continuing_to_work(tmp_path: Path):
    """Requirement: Existing templates continuing to work across all 6 templates."""
    templates = [
        ("lite", "locator", "LOCATOR Lite"),
        ("lite rental", "rental", "LOCATOR Lite Rental"),
        ("pro", "locator", "LOCATOR Pro"),
        ("pro rental", "rental", "LOCATOR Pro Rental"),
        ("asateel", "asateel", "ASATEEL"),
        ("pro", "Locator + Dash cam", "LOCATOR Pro + DASHCAM"),
    ]

    for cat, impl, expected_template in templates:
        t_key, t_path = select_template(cat, impl)
        assert t_key == expected_template
        assert t_path.exists()

        quote = f"""*Quotation*
Category: {cat}
Implementation Type: {impl}
Client: Template Verification {expected_template} LLC
Region: Dubai
Sales Person: Ajmal
Quantity: 2
Price:
Hw: 300 AED
Subs: 330 AED
Renewal:
330 AED
"""
        proposal = parse_quotation(quote)
        assert proposal.renewal.amount == 330.0
        docx_path = generate_document(proposal)
        assert docx_path.exists()
        assert docx_path.stat().st_size > 0
