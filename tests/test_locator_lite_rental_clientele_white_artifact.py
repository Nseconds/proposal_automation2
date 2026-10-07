import pymupdf
from pathlib import Path
import pytest

from app.models import ProposalData, CustomerInfo, QuotationItem, RenewalInfo
from app.parser import parse_quotation
from app.document_engine import generate_document
from app.pdf_engine import convert_to_pdf

TEST_INPUT_RENTAL = """Quotation

category : lite rental

Client name : eastern international llc

Region : Sharjah

Sales Person : Ajmal

Lead Source : company

Implementation Type : locator rental

Quantity : 80 nos

Price :
360 x 12 : 360 aed

Renewal :
360

Contact Name : Mr. Satheesh kumar

Contact Number : 0565056785

Contact Email : sathesh.k@easternllc.ae"""


def test_locator_lite_rental_clientele_white_artifact_absent():
    """Verify Page 9 (Our Clientele) contains original blue footer background with zero white rectangle / vector drawing artifacts."""
    proposal = parse_quotation(TEST_INPUT_RENTAL)
    proposal.proposal_date = "3 October 2026"
    docx_path = generate_document(proposal)
    pdf_path = convert_to_pdf(docx_path, reference_no=proposal.reference_no, template_key="LOCATOR Lite Rental")

    doc = pymupdf.open(pdf_path)
    assert len(doc) == 9, f"Expected 9 pages in final Rental PDF, got {len(doc)}"

    page9 = doc[8]
    page9_rect = page9.rect
    assert abs(page9_rect.width - 595.32) < 1.0, f"Page 9 width expected ~595.32 pt, got {page9_rect.width}"
    assert abs(page9_rect.height - 841.92) < 1.0, f"Page 9 height expected ~841.92 pt, got {page9_rect.height}"

    # Sample pixel color in former text region at pt (500, 827)
    pix = page9.get_pixmap(dpi=150)
    scale = 150 / 72.0
    px = int(500 * scale)
    py = int(827 * scale)
    c_rgb = pix.pixel(px, py)[:3]

    # Verify original blue footer background is preserved (Blue > 180, Red < 50)
    assert c_rgb[2] > 180 and c_rgb[0] < 50, f"Expected original blue footer background at (500, 827): RGB {c_rgb}"

    # Verify zero vector drawing rectangles exist on Page 9
    drawings = page9.get_drawings()
    assert len(drawings) == 0, f"Unwanted vector drawings detected on Page 9: {drawings}"

    doc.close()
