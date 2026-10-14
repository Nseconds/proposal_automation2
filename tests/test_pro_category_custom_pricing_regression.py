from __future__ import annotations

import pytest
from app.parser import parse_quotation, _parse_raw_blocks
from app.calculator import calculate
from app.template_selector import select_template


USER_EXACT_INPUT = """Client name : al Namous general transport

Date: 13/10/2026

Region : AUH

Sales Person :Deepak

Lead Source COMPANY LEAD

Implementation Type :LOCATOR PRO

DEVICE 300

SUBSCRIPTION CHARGE 320
Quantity :605

ASATEEL CERTIFICATION 60

CAN ADAPTER 250

Name: MEHER

Number:Mobile: 971 553464477
"""


# ==============================================================================
# 1. USER TEST CASE REGRESSION
# ==============================================================================

def test_al_namous_quotation_parses_successfully():
    """Verify that the exact user quotation input parses completely without errors."""
    proposal = parse_quotation(USER_EXACT_INPUT)

    assert proposal.customer.name == "al Namous general transport"
    assert proposal.category == "pro"
    assert proposal.implementation_type == "locator"
    assert proposal.quantity == 605
    assert proposal.customer.contact_name == "MEHER"
    assert proposal.customer.contact_number == "971 553464477"
    assert proposal.customer.region == "AUH"
    assert proposal.sales_person == "Deepak"
    assert proposal.lead_source == "COMPANY LEAD"
    assert proposal.proposal_date == "13 October 2026"
    assert proposal.reference_no == "ANGT_4813/10/2026"

    # Verify 4 parsed items
    assert len(proposal.items) == 4
    items_by_prod = {item.product: item for item in proposal.items}

    # 1. Device (Hardware)
    hw = items_by_prod["hardware"]
    assert hw.quantity == 605
    assert hw.unit_price == 300.0
    assert hw.item_type == "product"

    # 2. Subscription Charge
    sub = items_by_prod["subscription"]
    assert sub.quantity == 605
    assert sub.unit_price == 320.0
    assert sub.item_type == "subscription"

    # 3. Asateel Certification
    asateel_cert = items_by_prod["asateel_certification"]
    assert asateel_cert.quantity == 605
    assert asateel_cert.unit_price == 60.0
    assert asateel_cert.item_type == "product"
    assert asateel_cert.description == "ASATEEL Certification"

    # 4. CAN Adapter
    can = items_by_prod["can_adapter"]
    assert can.quantity == 605
    assert can.unit_price == 250.0
    assert can.item_type == "product"
    assert can.description == "CAN Adapter"

    # Financial calculations
    calc = calculate(proposal.items)
    # HW: 605 * 300 = 181,500
    # Sub: 605 * 320 = 193,600
    # Asateel: 605 * 60 = 36,300
    # CAN: 605 * 250 = 151,250
    # Subtotal: 562,650.00
    # VAT (5%): 28,132.50
    # Total: 590,782.50
    assert calc.subtotal == 562650.00
    assert calc.vat == 28132.50
    assert calc.total == 590782.50

    # Template selection
    template_key, _ = select_template(proposal.category, proposal.implementation_type)
    assert template_key == "LOCATOR Pro"


# ==============================================================================
# 2. CATEGORY DETECTION AND INFERENCE
# ==============================================================================

def test_category_inferred_from_locator_pro():
    raw = """Client name : Test Corp
Implementation Type : LOCATOR PRO
Quantity : 10
Hw : 300
Subs : 320
"""
    p = parse_quotation(raw)
    assert p.category == "pro"
    assert p.implementation_type == "locator"
    tmpl, _ = select_template(p.category, p.implementation_type)
    assert tmpl == "LOCATOR Pro"


def test_category_inferred_from_locator_pro_rental():
    raw = """Client name : Rental Fleet
Implementation Type : LOCATOR PRO RENTAL
Quantity : 5
Subs : 45 x 12
"""
    p = parse_quotation(raw)
    assert p.category == "pro rental"
    assert p.implementation_type == "rental"
    tmpl, _ = select_template(p.category, p.implementation_type)
    assert tmpl == "LOCATOR Pro Rental"


def test_category_inferred_from_locator_lite_rental():
    raw = """Client name : Rental Lite
Implementation Type : LOCATOR LITE RENTAL
Quantity : 3
Subs : 37 x 12
"""
    p = parse_quotation(raw)
    assert p.category == "lite rental"
    assert p.implementation_type == "rental"
    tmpl, _ = select_template(p.category, p.implementation_type)
    assert tmpl == "LOCATOR Lite Rental"


def test_category_inferred_from_asateel():
    raw = """Client name : Asateel Client
Implementation Type : ASATEEL
Quantity : 2
ASATEEL : 460
"""
    p = parse_quotation(raw)
    assert p.category == "asateel"
    assert p.implementation_type == "asateel"
    tmpl, _ = select_template(p.category, p.implementation_type)
    assert tmpl == "ASATEEL"


def test_missing_and_ambiguous_category_raises_validation_error():
    """Ambiguous implementation types like 'locator' or 'rental' alone cannot infer category."""
    raw_locator = """Client name : Ambiguous Corp
Implementation Type : locator
Quantity : 5
Hw : 270
Subs : 320
"""
    with pytest.raises(ValueError, match="Missing category"):
        parse_quotation(raw_locator)

    raw_rental = """Client name : Ambiguous Rental
Implementation Type : rental
Quantity : 5
Subs : 37 x 12
"""
    with pytest.raises(ValueError, match="Missing category"):
        parse_quotation(raw_rental)

    raw_arbitrary = """Client name : Unknown Impl
Implementation Type : custom express delivery
Quantity : 1
Hw : 300
"""
    with pytest.raises(ValueError, match="Missing category"):
        parse_quotation(raw_arbitrary)


# ==============================================================================
# 3. CUSTOM PRICING LABELS AND SYNTAX VARIATIONS
# ==============================================================================

@pytest.mark.parametrize("hw_label", ["DEVICE 300", "Device 300", "device: 300", "DEVICE = 300", "GPS DEVICE 300"])
@pytest.mark.parametrize("sub_label", ["SUBSCRIPTION CHARGE 320", "Subscription Charge 320", "subscription charge: 320", "annual subscription charge 320"])
def test_pricing_label_variations_and_case_insensitivity(hw_label: str, sub_label: str):
    raw = f"""Client name : Flex Labels LLC
Category : Pro
Implementation Type : locator
Quantity : 10
{hw_label}
{sub_label}
"""
    p = parse_quotation(raw)
    assert len(p.items) == 2
    items_by_prod = {item.product: item for item in p.items}
    assert items_by_prod["hardware"].unit_price == 300.0
    assert items_by_prod["hardware"].quantity == 10
    assert items_by_prod["subscription"].unit_price == 320.0
    assert items_by_prod["subscription"].quantity == 10


def test_asateel_certification_and_can_adapter_labels():
    raw = """Client name : Accessories Test
Category : Pro
Implementation Type : locator
Quantity : 5
Hw : 300
Subs : 320
ASATEEL CERTIFICATION 60
CAN ADAPTER 250
"""
    p = parse_quotation(raw)
    items = {item.product: item for item in p.items}
    assert "asateel_certification" in items
    assert items["asateel_certification"].unit_price == 60.0
    assert items["asateel_certification"].quantity == 5
    assert items["asateel_certification"].description == "ASATEEL Certification"

    assert "can_adapter" in items
    assert items["can_adapter"].unit_price == 250.0
    assert items["can_adapter"].quantity == 5
    assert items["can_adapter"].description == "CAN Adapter"


def test_quantity_immediately_following_price_line():
    """Ensure Quantity: 605 between price lines is cleanly extracted without swallowing prices."""
    raw = """Client name : Split Line Corp
Category : Pro
Implementation Type : locator
DEVICE 300
SUBSCRIPTION CHARGE 320
Quantity : 605
ASATEEL CERTIFICATION 60
CAN ADAPTER 250
"""
    p = parse_quotation(raw)
    assert p.quantity == 605
    assert len(p.items) == 4
    for item in p.items:
        assert item.quantity == 605


# ==============================================================================
# 4. CONTACT ALIASES AND CLEANING
# ==============================================================================

def test_contact_name_and_number_aliases():
    raw = """Client name : Contact Test Company
Category : Lite
Implementation Type : locator
Quantity : 1
Price :
Hw : 270
Subs : 320
Name: MEHER
Number:Mobile: 971 553464477
"""
    p = parse_quotation(raw)
    assert p.customer.contact_name == "MEHER"
    assert p.customer.contact_number == "971 553464477"
    assert p.customer.name == "Contact Test Company"


def test_contact_number_variations_cleaned():
    variations = [
        ("Number:Mobile: 971 553464477", "971 553464477"),
        ("Phone:Mobile: +971 553464477", "+971 553464477"),
        ("Mobile: 0553464477", "0553464477"),
        ("Contact Number: 971553464477", "971553464477"),
    ]
    for raw_phone, expected_clean in variations:
        raw = f"""Client name : Phone Clean Co
Category : Lite
Implementation Type : locator
Quantity : 1
Hw : 270
Subs : 320
{raw_phone}
"""
        p = parse_quotation(raw)
        assert p.customer.contact_number == expected_clean


# ==============================================================================
# 5. AMBIGUOUS UNIT-VERSUS-ONE-TIME PRICING VALIDATION
# ==============================================================================

def test_ambiguous_unit_versus_one_time_pricing_raises_error():
    raw_lump_sum = """Client name : Ambiguous Pricing Corp
Category : Pro
Implementation Type : locator
Quantity : 100
Hw : 300
Subs : 320
Installation : 500 lump sum
"""
    with pytest.raises(ValueError, match="Ambiguous unit-versus-one-time pricing"):
        parse_quotation(raw_lump_sum)

    raw_flat_fee = """Client name : Ambiguous Flat Fee
Category : Pro
Implementation Type : locator
Quantity : 50
Hw : 300
Subs : 320
Setup : 1000 flat fee
"""
    with pytest.raises(ValueError, match="Ambiguous unit-versus-one-time pricing"):
        parse_quotation(raw_flat_fee)


def test_explicit_quantity_resolves_ambiguous_basis():
    raw_explicit = """Client name : Explicit Pricing Corp
Category : Pro
Implementation Type : locator
Quantity : 100
Hw : 300
Subs : 320
Installation : 500 lump sum x 01 nos
"""
    p = parse_quotation(raw_explicit)
    inst = [item for item in p.items if item.product == "installation"][0]
    assert inst.unit_price == 500.0
    assert inst.quantity == 1
