from pathlib import Path
import pymupdf
from app.parser import parse_quotation
from app.document_engine import generate_document
from app.pdf_engine import _convert_with_word, _convert_with_libreoffice
from app.pdf_page_assembler import assemble_pdf_page
from app.config import ROOT, TEMPLATE_MAP


def test_pdf_page_assembler_end_to_end():
    raw = """*Quotation*
*category* : lite

Client name : XTRA HYGIENIC PAPER MANUFACTURING
Region : Dubai
Sales Person : Ajmal Roshan
Implementation Type : locator
Quantity : 2
Price :
Hw : 270
Subs : 320
Renewal:
320
Contact Name : Mr.Moby
"""
    proposal = parse_quotation(raw)
    docx_path = generate_document(proposal)
    assert docx_path.exists()

    # Step 1: Convert DOCX to PDF (unmodified)
    pdf_path = _convert_with_word(docx_path) or _convert_with_libreoffice(docx_path)
    assert pdf_path.exists()

    doc_orig = pymupdf.open(pdf_path)
    orig_page_count = len(doc_orig)
    assert orig_page_count >= 2

    # Record first page text to ensure preceding pages remain untouched
    p1_orig_text = doc_orig[0].get_text()
    p2_orig_text = doc_orig[1].get_text()
    doc_orig.close()

    # Step 2: Assemble PDF using dedicated component
    assembled_path = assemble_pdf_page(pdf_path, template_key="LOCATOR Lite", reference_no=proposal.reference_no)
    assert assembled_path.exists()

    doc_assembled = pymupdf.open(assembled_path)
    assert len(doc_assembled) in (orig_page_count, orig_page_count + 1)

    # Verify preceding pages (1..N-1) remain untouched and retain their reference number
    assert doc_assembled[0].get_text() == p1_orig_text
    assert doc_assembled[1].get_text() == p2_orig_text
    assert proposal.reference_no in doc_assembled[0].get_text()

    # Verify final page (Our Clientele) contains NO reference number at all
    final_page_text = doc_assembled[-1].get_text()
    assert "Ref No" not in final_page_text
    assert "CARA_" not in final_page_text
    assert proposal.reference_no not in final_page_text

    # Verify final page dimensions match canonical reference page 8 dimensions
    ref_rel = TEMPLATE_MAP["LOCATOR Lite"]["reference_pdf"]
    canonical_ref_doc = pymupdf.open(ROOT / ref_rel)
    canonical_rect = canonical_ref_doc[7].rect

    final_rect = doc_assembled[-1].rect
    assert abs(final_rect.width - canonical_rect.width) < 1.0
    assert abs(final_rect.height - canonical_rect.height) < 1.0

    canonical_ref_doc.close()
    doc_assembled.close()
