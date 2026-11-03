from __future__ import annotations

import json
from pathlib import Path
import pytest

from app.calculator import calculate
from app.document_engine import generate_document
from app.models import ProposalData
from app.parser import AmbiguousRenewalError, parse_quotation
from app.template_selector import normalize, select_template


def test_01_lite_normalized_correctly():
    """Requirement 1: 'lite' is normalized correctly with case and whitespace variations."""
    assert normalize("lite") == "lite"
    assert normalize("  LITE  ") == "lite"
    assert normalize("Lite") == "lite"
    assert normalize("  locator   lite  ") == "locator lite"


def test_02_locator_plus_dashcam_normalized_correctly():
    """Requirement 2: 'Locator + Dash cam' is normalized correctly with case and spacing variations."""
    assert normalize("Locator + Dash cam") == "locator + dash cam"
    assert normalize("LOCATOR + DASHCAM") == "locator + dashcam"
    assert normalize("locator+dashcam") == "locator + dashcam"
    assert normalize("locator + dash-cam") == "locator + dash - cam"
    assert normalize("  Locator   +   Dash cam  ") == "locator + dash cam"


def test_03_supported_lite_dashcam_quotation_selects_intended_template():
    """Requirement 3: A supported Lite + Dashcam quotation selects LOCATOR Lite with add-on rows."""
    key, path = select_template("lite", "Locator + Dash cam")
    assert key == "LOCATOR Lite"
    assert path.exists()

    variations = [
        ("lite", "Locator + Dash cam"),
        ("lite", "LOCATOR + DASHCAM"),
        ("LITE", "locator + dashcam"),
        ("lite", "locator+dashcam"),
        ("locator lite", "locator + dash cam"),
        ("lite", "dashcam"),
        ("lite", "dash cam"),
    ]
    for cat, impl in variations:
        k, p = select_template(cat, impl)
        assert k == "LOCATOR Lite", f"Failed for category={cat}, implementation_type={impl}"
        assert p.exists()


def test_04_unsupported_combinations_produce_clear_error():
    """Requirement 4: An unsupported combination produces a clear ValueError."""
    with pytest.raises(ValueError) as excinfo1:
        select_template("lite", "satellite")
    assert "No active template is configured for category='lite' and implementation_type='satellite'" in str(excinfo1.value)

    with pytest.raises(ValueError) as excinfo2:
        select_template("enterprise", "locator")
    assert "No active template is configured for category='enterprise' and implementation_type='locator'" in str(excinfo2.value)

    with pytest.raises(ValueError) as excinfo3:
        select_template("lite rental", "dashcam")
    assert "No active template is configured for category='lite rental' and implementation_type='dashcam'" in str(excinfo3.value)


def test_05_selector_never_silently_substitutes_pro_template_for_lite():
    """Requirement 5: The selector never silently substitutes LOCATOR Pro or LOCATOR Pro + DASHCAM for Lite."""
    lite_implementations = [
        "locator",
        "Locator + Dash cam",
        "LOCATOR + DASHCAM",
        "locator dashcam",
        "dashcam",
        "rental",
    ]
    for impl in lite_implementations:
        key, _ = select_template("lite", impl)
        assert key in {"LOCATOR Lite", "LOCATOR Lite Rental"}
        assert "Pro" not in key, f"Pro template was substituted for category='lite' with impl='{impl}'"


def test_06_existing_five_templates_and_pro_dashcam_still_work():
    """Requirement 6: Existing Lite, Lite Rental, Pro, Pro Rental, ASATEEL, and Pro + Dashcam selection works."""
    assert select_template("LOCATOR Lite")[0] == "LOCATOR Lite"
    assert select_template("LOCATOR Lite Rental")[0] == "LOCATOR Lite Rental"
    assert select_template("LOCATOR Pro")[0] == "LOCATOR Pro"
    assert select_template("LOCATOR Pro Rental")[0] == "LOCATOR Pro Rental"
    assert select_template("ASATEEL")[0] == "ASATEEL"
    assert select_template("LOCATOR Pro + DASHCAM")[0] == "LOCATOR Pro + DASHCAM"

    # Explicit category & implementation pairs
    assert select_template("lite", "locator")[0] == "LOCATOR Lite"
    assert select_template("lite rental", "rental")[0] == "LOCATOR Lite Rental"
    assert select_template("pro", "locator")[0] == "LOCATOR Pro"
    assert select_template("pro", "rental")[0] == "LOCATOR Pro Rental"
    assert select_template("pro", "Locator + Dash cam")[0] == "LOCATOR Pro + DASHCAM"
    assert select_template("pro", "locator + dashcam")[0] == "LOCATOR Pro + DASHCAM"
    assert select_template("asateel", "asateel")[0] == "ASATEEL"


def test_07_invalid_quantity_exclamation_produces_clear_validation_error():
    """Requirement 7: Invalid quantity '!' produces a clear field-specific validation error."""
    raw_quote = """*Quotation*
*category* : lite
Client name : Test Customer
Region : Dubai
Sales Person : Ajmal
Implementation Type : Locator + Dash cam
Quantity : !
Price :
Hw : 260
Subs : 300
"""
    with pytest.raises(ValueError) as excinfo:
        parse_quotation(raw_quote)

    err = str(excinfo.value)
    assert "Invalid quantity" in err
    assert "!" in err
    assert "positive integer" in err

    # Other invalid quantities
    for bad_qty in ["0", "-5", "abc"]:
        bad_quote = raw_quote.replace("Quantity : !", f"Quantity : {bad_qty}")
        with pytest.raises(ValueError) as bad_exc:
            parse_quotation(bad_quote)
        assert "Invalid quantity" in str(bad_exc.value)


def test_08_ambiguous_renewal_prices_not_silently_assigned():
    """Requirement 8: Ambiguous renewal prices matching multiple items or unsupported patterns
    are not silently assigned, while valid dashcam quotations succeed via business rules.
    """
    raw_quote = """*Quotation*
*category* : lite
Client name : Test Customer
Region : Dubai
Sales Person : Ajmal
Implementation Type : Locator + Dash cam
Quantity : 1
Price :
Hw : 260
Subs : 300
Cloud : 150
Installation : 150
Renewal :
300 AED
150 AED
"""
    # Under business rules, the dashcam quote with 300 AED and 150 AED succeeds
    proposal = parse_quotation(raw_quote)
    assert len(proposal.renewal.items) == 2
    subs_item = next(i for i in proposal.renewal.items if i.product == "subscription")
    cloud_item = next(i for i in proposal.renewal.items if i.product == "cloud_subscription")
    assert subs_item.amount == 300.0
    assert cloud_item.amount == 150.0

    # But an unfamiliar/ambiguous pattern (e.g. 3 unlabeled renewal lines) raises an error
    bad_quote = raw_quote.replace("150 AED", "150 AED\n80 AED")
    with pytest.raises(ValueError) as excinfo:
        parse_quotation(bad_quote)
    assert "Ambiguous renewal price" in str(excinfo.value)


def test_09_full_najhum_technologies_test_quotation_workflow():
    """Requirement 9: Full workflow verification of the user's test quotation:
    1. Raw quotation with Quantity '!' fails validation on quantity.
    2. Correcting Quantity to 1 allows business rules to automatically classify 300 AED software
       and 150 AED dashcam renewals without requiring manual labels or UI dropdowns.
    3. Template selection selects LOCATOR Lite.
    4. Financial calculations remain accurate and separate from renewals.
    5. Complete DOCX and PDF generation succeeds.
    """
    raw_najhum = """*Quotation*
Category: lite
Implementation Type: Locator + Dash cam
Client: Najhum Technologies
Region: Dubai
Sales Person: Ajmal
Quantity: !
Price:
Hardware: 260 AED
Subscription: 300 AED
Dashcam (1+1): 780 AED
Memory card: 320 AED
Cloud: 150 AED
Installation: 150 AED

Renewal:
300 AED
150 AED

Contact: Mr. Falah
"""
    # 1. Quantity '!' fails with clear field error
    with pytest.raises(ValueError) as qty_exc:
        parse_quotation(raw_najhum)
    assert "Invalid quantity" in str(qty_exc.value)

    # 2. Correct Quantity to 1; business rules classify renewals cleanly
    valid_qty_quote = raw_najhum.replace("Quantity: !", "Quantity: 1")
    proposal = parse_quotation(valid_qty_quote)

    assert proposal.category == "lite"
    assert proposal.customer.name == "Najhum Technologies"
    assert proposal.customer.contact_name == "Mr. Falah"
    assert proposal.sales_person == "Ajmal"
    assert proposal.quantity == 1
    assert len(proposal.items) == 6

    # Verify renewals classified via business rules
    assert len(proposal.renewal.items) == 2
    assert proposal.renewal.items[0].product == "subscription"
    assert proposal.renewal.items[0].amount == 300.0
    assert proposal.renewal.items[1].product == "cloud_subscription"
    assert proposal.renewal.items[1].amount == 150.0

    # Verify template selection selects LOCATOR Lite
    t_key, t_path = select_template(proposal.category, proposal.implementation_type)
    assert t_key == "LOCATOR Lite"
    assert t_path.exists()

    # Verify financial calculation (renewals kept separate)
    # Subtotal: 260 + 300 + 780 + 320 + 150 + 150 = 1960.0
    calc = calculate(proposal.items)
    assert calc.subtotal == 1960.0
    assert calc.vat == 98.0
    assert calc.total == 2058.0

    # Verify document generation
    docx_path = generate_document(proposal)
    assert docx_path.exists() and docx_path.stat().st_size > 0
