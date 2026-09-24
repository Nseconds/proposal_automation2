from pathlib import Path
from app.parser import parse_quotation
from app.document_engine import generate_document


def test_generate_lite(tmp_path: Path):
    raw = '''
*Quotation*
*category* : lite
Client name : TEST CUSTOMER
Region : Dubai
Sales Person : Ajmal
Implementation Type : locator
Quantity : 2
Price :
Hw : 270
Subs : 320
Renewal:
320
Contact Name : Mr. Test
'''
    proposal = parse_quotation(raw)
    out = tmp_path / "proposal.docx"
    template = Path("templates/masters/LOCATOR Lite.docx")
    result = generate_document(proposal)  # generated/ path by design
    assert result.exists()
