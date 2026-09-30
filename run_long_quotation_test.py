import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

import pymupdf
from app.models import ProposalData, CustomerInfo, QuotationItem, RenewalInfo
from app.document_engine import generate_document
from app.pdf_engine import convert_to_pdf

def main():
    print("Generating Long Quotation Proposal...")

    items = [
        QuotationItem(product="hardware", description="GPS Tracking Device", quantity=10, unit_price=270.0),
        QuotationItem(product="subscription", description="Annual Subscription", quantity=10, unit_price=320.0),
    ] + [
        QuotationItem(product=f"extra_item_{i+1}", description=f"Extra Accessory #{i+1}", quantity=10, unit_price=50.0 + i * 10)
        for i in range(8)
    ]

    proposal = ProposalData(
        category="lite",
        implementation_type="locator",
        customer=CustomerInfo(name="LONG QUOTATION CORP", contact_name="Mr. Big Client"),
        sales_person="Ajmal Roshan",
        quantity=10,
        reference_no="CARA_8888/09/2026",
        items=items,
        renewal=RenewalInfo(amount=320.0),
    )

    docx_path = generate_document(proposal)
    print(f"Generated DOCX: {docx_path}")

    pdf_path = convert_to_pdf(docx_path, reference_no=proposal.reference_no)
    print(f"Generated PDF:  {pdf_path}")

    doc = pymupdf.open(pdf_path)
    print(f"\n==================== PDF VERIFICATION ({len(doc)} pages) ====================")
    for i, page in enumerate(doc):
        text_blocks = [b for b in page.get_text("blocks") if b[4].strip()]
        body_blocks = [b for b in text_blocks if "Ref No." not in b[4]]
        if body_blocks:
            top_b = min(body_blocks, key=lambda b: b[1])
            txt_safe = top_b[4].replace('\n', ' ').encode('ascii', errors='replace').decode('ascii')
            print(f"Page {i+1:2d}: top text y0={top_b[1]:5.1f} pt | text={repr(txt_safe[:65])}")
        else:
            print(f"Page {i+1:2d}: no body text blocks found (Static Clean Asset)")

if __name__ == "__main__":
    main()
