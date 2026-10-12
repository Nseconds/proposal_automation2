import pytest
from app.parser import parse_quotation
from app.template_selector import select_template


def _make_input(client_line: str, heading: str = "*Quotation*") -> str:
    return f"""{heading}
Category : Pro
{client_line}
Region: Dubai
Sales Person: Ajmal Roshan
Implementation Type: Locator
Quantity: 2
Price:
Hw: 270
Subs: 320
Renewal:
320
Contact Name: Mr. Test
"""


def test_01_all_required_client_name_separator_formats():
    cases = [
        "Client Name: Baden BPO",
        "Client Name : Baden BPO",
        "Client Name - Baden BPO",
        "Client Name – Baden BPO",  # en-dash (U+2013)
        "Client Name — Baden BPO",  # em-dash (U+2014)
        "Client name = Baden BPO",
    ]
    for client_line in cases:
        raw = _make_input(client_line)
        proposal = parse_quotation(raw)
        assert proposal.customer.name == "Baden BPO", f"Failed for format: {client_line!r}"


def test_02_case_insensitivity_and_spacing_variations():
    cases = [
        ("client name: Baden BPO", "Baden BPO"),
        ("CLIENT NAME - Baden BPO", "Baden BPO"),
        ("Client Name-Baden BPO", "Baden BPO"),
        ("Client Name  -  Baden BPO", "Baden BPO"),
        ("client name=Baden BPO", "Baden BPO"),
        ("CLIENT NAME = Baden BPO", "Baden BPO"),
        ("Client Name –Baden BPO", "Baden BPO"),
        ("Client Name—Baden BPO", "Baden BPO"),
        ("customer name - Baden BPO", "Baden BPO"),
        ("CUSTOMER NAME : Baden BPO", "Baden BPO"),
        ("Company Name = Baden BPO", "Baden BPO"),
    ]
    for client_line, expected in cases:
        raw = _make_input(client_line)
        proposal = parse_quotation(raw)
        assert proposal.customer.name == expected, f"Failed for format: {client_line!r}"


def test_03_customer_name_with_internal_hyphens_intact():
    cases = [
        "Client Name: ALPHASTEEL G R P - L.L.C - S.P.C",
        "Client Name : ALPHASTEEL G R P - L.L.C - S.P.C",
        "Client Name - ALPHASTEEL G R P - L.L.C - S.P.C",
        "Client Name – ALPHASTEEL G R P - L.L.C - S.P.C",
        "Client Name — ALPHASTEEL G R P - L.L.C - S.P.C",
        "Client name = ALPHASTEEL G R P - L.L.C - S.P.C",
        "Client Name - Baden - BPO - Middle East - L.L.C",
    ]
    for client_line in cases:
        raw = _make_input(client_line)
        proposal = parse_quotation(raw)
        expected = client_line.split(":", 1)[-1] if ":" in client_line else client_line[client_line.index(next(c for c in client_line if c in "-–—=")) + 1:]
        expected = expected.strip()
        assert proposal.customer.name == expected, f"Failed for: {client_line!r}\n  Expected: {expected!r}\n  Got: {proposal.customer.name!r}"


def test_04_multiline_customer_name_with_internal_hyphens():
    cases = [
        ("Client Name -\nALPHASTEEL G R P - L.L.C - S.P.C", "ALPHASTEEL G R P - L.L.C - S.P.C"),
        ("Client Name :\nALPHASTEEL G R P\n- L.L.C - S.P.C", "ALPHASTEEL G R P - L.L.C - S.P.C"),
        ("Client Name -\nALPHASTEEL G R P\n- L.L.C - S.P.C", "ALPHASTEEL G R P - L.L.C - S.P.C"),
        ("Client Name =\nALPHASTEEL G R P\n- L.L.C - S.P.C", "ALPHASTEEL G R P - L.L.C - S.P.C"),
    ]
    for client_block, expected in cases:
        raw = _make_input(client_block)
        proposal = parse_quotation(raw)
        assert proposal.customer.name == expected, f"Failed for multiline: {client_block!r}"


def test_05_job_heading_alias_for_quotation():
    headings = ["*JOB*", "JOB", "*job*", "*Quotation*", "Quotation", "*PROPOSAL*", "Proposal"]
    for heading in headings:
        raw = _make_input("Client Name - Baden BPO", heading=heading)
        proposal = parse_quotation(raw)
        assert proposal.customer.name == "Baden BPO"
        assert proposal.category == "pro"
        assert proposal.implementation_type == "locator"


def test_06_exact_user_failing_case():
    user_input = """*JOB*

Category : Pro

Client Name - Baden BPO

Region: Dubai

Sales Person: Ajmal Roshan

Implementation Type: Locator

Quantity: 2

Price:
Hw: 270
Subs: 320

Renewal:
320

Contact Name: Mr. Test
"""
    proposal = parse_quotation(user_input)
    assert proposal.customer.name == "Baden BPO"
    assert proposal.category == "pro"
    assert proposal.implementation_type == "locator"
    assert proposal.quantity == 2
    assert proposal.renewal.amount == 320

    # Ensure template selection is unaffected
    tmpl_key, tmpl_path = select_template(proposal.category, proposal.implementation_type)
    assert tmpl_key == "LOCATOR Pro"
    assert tmpl_path.exists()

    # Ensure reference number generation is unaffected
    assert proposal.reference_no.startswith("BB_")


def test_07_other_metadata_fields_with_various_separators():
    raw = """*JOB*
Category - Pro
Client Name = Baden BPO
Region – Dubai
Sales Person — Ajmal Roshan
Implementation Type - Locator
Quantity = 5
Renewal – 320
Contact Name - Mr. Test
Contact Number = 050 123 4567
Contact Email – info@badenbpo.com
"""
    proposal = parse_quotation(raw)
    assert proposal.category == "pro"
    assert proposal.customer.name == "Baden BPO"
    assert proposal.region == "Dubai"
    assert proposal.sales_person == "Ajmal Roshan"
    assert proposal.implementation_type == "locator"
    assert proposal.quantity == 5
    assert proposal.renewal.amount == 320
    assert proposal.customer.contact_name == "Mr. Test"
    assert proposal.customer.contact_number == "050 123 4567"
    assert proposal.customer.contact_email == "info@badenbpo.com"
