from app.parser import parse_quotation
from app.calculator import calculate


def test_lite_quote():
    raw = '''
*Quotation*
*category* : lite
Client name : TEST CUSTOMER
Region : Dubai
Sales Person : Ajmal
Lead Source : company
Implementation Type : locator
Quantity : 2
Price :
Hw : 270
Subs : 320
Renewal:
320
Contact Name : Mr. Test
Contact Number :
Contact Email :
Note :
'''
    proposal = parse_quotation(raw)
    result = calculate(proposal.items)

    assert proposal.customer.name == "TEST CUSTOMER"
    assert proposal.customer.contact_name == "Mr. Test"
    assert proposal.quantity == 2
    assert result.subtotal == 1180
    assert result.vat == 59
    assert result.total == 1239


def test_extra_rows():
    raw = '''
*Quotation*
*category* : lite
Client name : TEST CUSTOMER
Region : Dubai
Sales Person : Ajmal
Implementation Type : locator
Quantity : 10
Price :
Hw : 270
Subs : 330
Driver id : 55 aed x 10 nos
Immobilizer : 30 x 01 ( optional )
Special discount : 300 aed
Renewal:
330
Contact Name : Mr. Test
'''
    proposal = parse_quotation(raw)
    assert any(i.product == "driver_id" and i.quantity == 10 for i in proposal.items)
    assert any(i.product == "immobilizer" and i.optional for i in proposal.items)
    assert any(i.product == "special_discount" and i.item_type == "discount" for i in proposal.items)


def test_multiline_customer_name_user_case():
    raw = """*Quotation*
*category* : lite

Client name : TEST CUSTOMERasdftasdfghjkgfdssdfgf sdgae
fv kgfc

Region : Dubai

Sales Person : Ajmal Roshan

Implementation Type : locator

Quantity : 2

Price :
Hw : 270
Subs : 320

Renewal:
320

Contact Name : Mr. Test
"""
    proposal = parse_quotation(raw)
    assert proposal.customer.name == "TEST CUSTOMERasdftasdfghjkgfdssdfgf sdgae fv kgfc"
    assert proposal.customer.contact_name == "Mr. Test"
    assert proposal.sales_person == "Ajmal Roshan"
    assert proposal.quantity == 2
    hw = next(i for i in proposal.items if i.product == "hardware")
    sub = next(i for i in proposal.items if i.product == "subscription")
    assert hw.unit_price == 270
    assert sub.unit_price == 320
    assert proposal.renewal.amount == 320


def test_multiline_customer_variations():
    cases = [
        ("Client name : TEST CUSTOMER", "TEST CUSTOMER"),
        ("Client name : XTRA HYGIENIC PAPER MANUFACTURING", "XTRA HYGIENIC PAPER MANUFACTURING"),
        ("Client name : TESTCUSTOMER1234567890ABCDEFGHIJKLMN", "TESTCUSTOMER1234567890ABCDEFGHIJKLMN"),
        ("Client name : TEST CUSTOMER\nSECOND LINE\nTHIRD LINE", "TEST CUSTOMER SECOND LINE THIRD LINE"),
        ("Client name :\nTEST CUSTOMER\nSECOND LINE", "TEST CUSTOMER SECOND LINE"),
    ]
    for client_input, expected in cases:
        raw = f"*category* : lite\n{client_input}\nImplementation Type : locator"
        proposal = parse_quotation(raw)
        assert proposal.customer.name == expected, f"Failed for input: {repr(client_input)}"


def test_field_isolation_and_boundaries():
    raw = """*category* : lite
Client name : ABC COMPANY
Region : Dubai
Sales Person : Ajmal
Contact Name : Mr. Test
Implementation Type : locator
"""
    proposal = parse_quotation(raw)
    assert proposal.customer.name == "ABC COMPANY"
    assert proposal.customer.region == "Dubai"
    assert proposal.sales_person == "Ajmal"
    assert proposal.customer.contact_name == "Mr. Test"


def test_al_faz_new_format():
    raw = """*Quotation*

Category :  Lite

Client Name : AL FAZ GOODS WHOLESALERS L.L.C

Region: Dubai

Source: Company Lead

Sales person: Umarmukthadh N

Implemantation Type: Locator

Qty : 2  ( FMC 130)
Hw : 280
Sw: 290

Renewal pricing : 290

Contact Number: 054 500 4797
Contact Name: Faisal
Contact Email: info@alfaz.ae

Note :
"""
    proposal = parse_quotation(raw)
    result = calculate(proposal.items)

    print("\n========== PARSED QUOTATION ==========")
    print(f"CATEGORY: {proposal.category}")
    print(f"CUSTOMER: {proposal.customer_name}")
    print(f"REGION: {proposal.region}")
    print(f"SOURCE: {proposal.lead_source}")
    print(f"SALES PERSON: {proposal.sales_person}")
    print(f"IMPLEMENTATION: {proposal.implementation_type}")
    print(f"QUANTITY: {proposal.quantity}")
    print(f"HARDWARE: {proposal.hardware_price}")
    print(f"SUBSCRIPTION: {proposal.subscription_price}")
    print(f"RENEWAL: {proposal.renewal.amount}")
    print(f"CONTACT: {proposal.contact_name}")
    print("======================================\n")

    # Section 15 Assertions
    assert proposal.category == "lite"
    assert proposal.customer_name == "AL FAZ GOODS WHOLESALERS L.L.C"
    assert proposal.region == "Dubai"
    assert proposal.lead_source == "Company Lead"
    assert proposal.sales_person == "Umarmukthadh N"
    assert proposal.implementation_type == "locator"
    assert proposal.quantity == 2
    assert proposal.hardware_price == 280
    assert proposal.subscription_price == 290
    assert proposal.renewal == 290
    assert proposal.contact_name == "Faisal"
    assert proposal.contact_number == "054 500 4797"
    assert proposal.contact_email == "info@alfaz.ae"
    assert len(proposal.items) > 0

    # Section 16 Calculations Assertions
    hw_item = next(i for i in proposal.items if i.product == "hardware")
    sub_item = next(i for i in proposal.items if i.product == "subscription")
    assert hw_item.quantity * hw_item.unit_price == 560
    assert sub_item.quantity * sub_item.unit_price == 580
    assert result.subtotal == 1140
    assert result.vat == 57
    assert result.total == 1197


