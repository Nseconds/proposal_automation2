import zipfile
from pathlib import Path
from lxml import etree
import pymupdf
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


def test_locator_lite_rental_clientele_page_no_clipping():
    """Verify final PDF Page 9 (Our Clientele) contains complete logo grid without clipping."""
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

    # Verify background artwork image rects on Page 9 match exact reference positioning (y0 ~ -3.6 pt, y1 ~ 844.4 pt)
    imgs = page9.get_images()
    bg_rect = None
    for img in imgs:
        xref = img[0]
        base = doc.extract_image(xref)
        if base["width"] > 1000 and base["height"] > 1000:
            rects = page9.get_image_rects(xref)
            if rects:
                bg_rect = rects[0]
                break

    assert bg_rect is not None, "Page 9 Clientele artwork image missing!"
    assert abs(bg_rect.y0 - (-3.60)) < 1.0, f"Page 9 Clientele artwork y0 expected ~ -3.6 pt, got {bg_rect.y0}"
    assert abs(bg_rect.y1 - 844.40) < 1.0, f"Page 9 Clientele artwork y1 expected ~ 844.4 pt (unclipped), got {bg_rect.y1}"

    doc.close()
