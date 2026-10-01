from pathlib import Path
import zipfile
from lxml import etree

from app.models import ProposalData, CustomerInfo, RenewalInfo, QuotationItem
from app.document_engine import generate_document

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}


def _create_proposal(dynamic_count: int) -> ProposalData:
    customer = CustomerInfo(name="DYNAMIC ROW TEST CUSTOMER", contact_name="Mr. Test")
    renewal = RenewalInfo(amount=320.0)

    items = [
        QuotationItem(product="hardware", quantity=10, unit_price=270.0),
        QuotationItem(product="subscription", quantity=10, unit_price=320.0),
    ]

    extra_pool = [
        QuotationItem(product="canbus", quantity=10, unit_price=150.0, description="LV-CAN 200"),
        QuotationItem(product="immobilizer", quantity=10, unit_price=100.0),
        QuotationItem(product="driver_id", quantity=10, unit_price=80.0),
        QuotationItem(product="dashcam", quantity=10, unit_price=250.0, description="Smart Dashcam"),
        QuotationItem(product="special_discount", quantity=1, unit_price=200.0, item_type="discount"),
    ]

    for i in range(dynamic_count):
        items.append(extra_pool[i % len(extra_pool)])

    return ProposalData(
        reference_no="CARA_4763/04/2025",
        sales_person="Ajmal Roshan",
        proposal_date="25 September 2026",
        category="lite",
        implementation_type="locator",
        customer=customer,
        renewal=renewal,
        quantity=10,
        items=items,
    )


def _get_table_rows_shading(docx_path: Path) -> list[list[str]]:
    with zipfile.ZipFile(docx_path, "r") as z:
        doc_xml = z.read("word/document.xml")
    root = etree.fromstring(doc_xml)
    tbls = root.xpath("//w:tbl", namespaces=NS)
    assert tbls, "Quotation table not found in generated DOCX!"
    tbl = tbls[0]

    rows_shd = []
    for r in tbl.xpath("./w:tr", namespaces=NS):
        cell_fills = []
        for cell in r.xpath("./w:tc", namespaces=NS):
            shds = cell.xpath(".//w:shd/@w:fill", namespaces=NS)
            if shds:
                cell_fills.append(shds[0])
            else:
                cell_fills.append("none")
        rows_shd.append(cell_fills)
    return rows_shd


def test_dynamic_row_background_shading_1_row():
    proposal = _create_proposal(dynamic_count=1)
    out_docx = generate_document(proposal)
    assert out_docx.exists()

    shd_by_row = _get_table_rows_shading(out_docx)

    # 2 template items + 1 dynamic item + 3 summary rows + 1 header row = 7 total rows
    assert len(shd_by_row) == 7

    # Header row (Row 0): original blue shading
    assert all(fill == "8DB3E2" for fill in shd_by_row[0])

    # Template product row 1 (Hardware): original light blue shading
    assert all(fill == "DDEBF7" for fill in shd_by_row[1])

    # Template product row 2 (Subscription): original template shading (auto)
    assert all(fill == "auto" for fill in shd_by_row[2])

    # Dynamic row 1 (Row 3): MUST BE FFFFFF (WHITE) ONLY
    assert all(fill == "FFFFFF" for fill in shd_by_row[3])

    # Summary rows (Subtotal, VAT, Total): original light blue shading
    assert all(fill == "DDEBF7" for fill in shd_by_row[4])  # Subtotal
    assert all(fill == "DDEBF7" for fill in shd_by_row[5])  # VAT 5%
    assert all(fill == "DDEBF7" for fill in shd_by_row[6])  # Total with VAT


def test_dynamic_row_background_shading_3_rows():
    proposal = _create_proposal(dynamic_count=3)
    out_docx = generate_document(proposal)
    assert out_docx.exists()

    shd_by_row = _get_table_rows_shading(out_docx)

    # 2 template items + 3 dynamic items + 3 summary rows + 1 header row = 9 total rows
    assert len(shd_by_row) == 9

    # Header row (Row 0): original blue shading
    assert all(fill == "8DB3E2" for fill in shd_by_row[0])

    # Template product row 1 (Hardware): original light blue shading
    assert all(fill == "DDEBF7" for fill in shd_by_row[1])

    # Template product row 2 (Subscription): original template shading (auto)
    assert all(fill == "auto" for fill in shd_by_row[2])

    # Dynamic rows 1, 2, 3 (Rows 3, 4, 5): MUST BE FFFFFF (WHITE) ONLY
    for r_idx in (3, 4, 5):
        assert all(fill == "FFFFFF" for fill in shd_by_row[r_idx]), f"Dynamic row {r_idx} shading is not white: {shd_by_row[r_idx]}"

    # Summary rows (Subtotal, VAT, Total): original light blue shading
    assert all(fill == "DDEBF7" for fill in shd_by_row[6])  # Subtotal
    assert all(fill == "DDEBF7" for fill in shd_by_row[7])  # VAT 5%
    assert all(fill == "DDEBF7" for fill in shd_by_row[8])  # Total with VAT


def test_dynamic_row_background_shading_5_rows():
    proposal = _create_proposal(dynamic_count=5)
    out_docx = generate_document(proposal)
    assert out_docx.exists()

    shd_by_row = _get_table_rows_shading(out_docx)

    # 2 template items + 5 dynamic items + 3 summary rows + 1 header row = 11 total rows
    assert len(shd_by_row) == 11

    # Header row (Row 0): original blue shading
    assert all(fill == "8DB3E2" for fill in shd_by_row[0])

    # Template product row 1 (Hardware): original light blue shading
    assert all(fill == "DDEBF7" for fill in shd_by_row[1])

    # Template product row 2 (Subscription): original template shading (auto)
    assert all(fill == "auto" for fill in shd_by_row[2])

    # Dynamic rows 1..5 (Rows 3..7): MUST BE FFFFFF (WHITE) ONLY
    for r_idx in range(3, 8):
        assert all(fill == "FFFFFF" for fill in shd_by_row[r_idx]), f"Dynamic row {r_idx} shading is not white: {shd_by_row[r_idx]}"

    # Summary rows (Subtotal, VAT, Total): original light blue shading
    assert all(fill == "DDEBF7" for fill in shd_by_row[8])  # Subtotal
    assert all(fill == "DDEBF7" for fill in shd_by_row[9])  # VAT 5%
    assert all(fill == "DDEBF7" for fill in shd_by_row[10]) # Total with VAT
