import pytest
import json
from app.parser import parse_quotation
from app.calculator import calculate
from app.template_selector import select_template
from app.document_engine import generate_document
from app.pdf_engine import convert_to_pdf
from app.main import process_proposal_api

QUOTATION_INPUT = """*Quotation*

*category* : lite rental 

Client name : eastern international llc 

Region : Sharjah 

Sales Person : Ajmal 

Lead Source : company 

Implementation Type : locator rental 

Quantity : 90 nos 

Price :
360 x 12 : 360 aed 

Renewal:
400

Contact Name : Mr. Satheesh kumar 
Contact Number : 0565056785
Contact Email : sathesh.k@easternllc.ae

Note :
Pls share here and on their email pls"""


def test_exact_quotation_pipeline_and_json_response():
    # 1. Parse quotation
    proposal = parse_quotation(QUOTATION_INPUT)
    assert proposal.customer.name == "eastern international llc"
    assert proposal.customer.region == "Sharjah"
    assert proposal.sales_person == "Ajmal"
    assert proposal.lead_source == "company"
    assert proposal.implementation_type == "locator rental"
    assert proposal.quantity == 90
    assert len(proposal.items) == 1
    assert proposal.items[0].unit_price == 360.0
    assert proposal.renewal.amount == 400.0
    assert proposal.customer.contact_name == "Mr. Satheesh kumar"
    assert proposal.customer.contact_number == "0565056785"
    assert proposal.customer.contact_email == "sathesh.k@easternllc.ae"

    # 2. Template selection
    template_key, template_path = select_template(proposal.category, proposal.implementation_type)
    assert template_key == "LOCATOR Lite Rental"
    assert template_path.name == "LOCATOR Lite - Rental.docx"

    # 3. Financial Calculation
    calc = calculate(proposal.items)
    assert calc.subtotal == 32400.0
    assert calc.vat == 1620.0
    assert calc.total == 34020.0

    # 4. Document Generation (DOCX)
    docx_path = generate_document(proposal)
    assert docx_path.exists()
    assert docx_path.suffix == ".docx"

    # 5. PDF Conversion
    pdf_path = convert_to_pdf(docx_path, reference_no=proposal.reference_no)
    assert pdf_path.exists()
    assert pdf_path.suffix == ".pdf"

    # 6. JSON API Handler Response
    api_res = process_proposal_api(QUOTATION_INPUT)
    assert api_res["success"] is True
    assert api_res["customer"] == "eastern international llc"
    assert api_res["template"] == "LOCATOR Lite Rental"
    assert api_res["calculation"]["subtotal"] == 32400.0
    assert api_res["calculation"]["vat"] == 1620.0
    assert api_res["calculation"]["total"] == 34020.0
    assert "docx" in api_res["files"]
    assert "pdf" in api_res["files"]

    # Verify JSON serialization works without error
    json_str = json.dumps(api_res)
    parsed = json.loads(json_str)
    assert parsed["success"] is True
