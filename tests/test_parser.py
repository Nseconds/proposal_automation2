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
