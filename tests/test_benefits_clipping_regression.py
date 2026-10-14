import sys
from pathlib import Path
import pymupdf
import pytest

from app.models import ProposalData, CustomerInfo, QuotationItem, RenewalInfo
from app.parser import parse_quotation
from app.document_engine import generate_document
from app.pdf_engine import convert_to_pdf


def test_locator_pro_benefits_page_no_clipping_or_overlap():
    raw_input = """*Quotation*

Category: Pro

Client name: Infinity mining & energy fze

Region: Sharjah

Sales Person: ajmal

Lead Source: company

Implementation Type: locator

Quantity: 6

Price:
Hw: 300
Subs: 360

Renewal:
360

Contact Name: Mr. Vivek

Contact Number: +971 52 990 0303

Contact Email: [blank]

Note: Pls share"""

    proposal = parse_quotation(raw_input)
    docx_path = generate_document(proposal)
    assert docx_path.exists()

    pdf_path = convert_to_pdf(docx_path, reference_no=proposal.reference_no, template_key="LOCATOR Pro")
    assert pdf_path.exists()

    doc = pymupdf.open(pdf_path)
    assert len(doc) == 8, f"Expected 8 pages, got {len(doc)}"

    # Find Benefits page (should be Page 6)
    benefits_idx = None
    for i, page in enumerate(doc):
        if "Benefits of GPS Tracking System" in page.get_text():
            benefits_idx = i
            break

    assert benefits_idx == 5, f"Benefits page should be on page 6 (index 5), found at {benefits_idx}"
    page = doc[benefits_idx]
    page_text = page.get_text()

    # 1. Verify all 5 sections are present
    assert "Improve Customer Service:" in page_text
    assert "Reduce Fuel Costs:" in page_text
    assert "Reduce Labor Costs:" in page_text
    assert "Improve Supervision and Safety:" in page_text
    assert "Increase Revenue:" in page_text

    # 2. Verify complete Customer Service paragraph text including final period
    expected_full_text = (
        "According to The Aberdeen Group’s study on the effect of GPS tracking, "
        "GPS fleet tracking benefits have been measured with tangible data. "
        "When companies implemented a fleet tracking system, they often realize a "
        "23% increase in the total number of service calls completed per day per technician, "
        "an average of a 46% increase in the percentage of time that service technicians arrive within "
        "the promised response time, and a 16.4% increase in service revenues because of improvement in "
        "customer service alone."
    )
    # Check key phrases and closing words
    assert "service revenues because of improvement in" in page_text
    assert "customer service alone." in page_text, "Closing sentence must include 'customer service alone.' with final period"

    # 3. Verify coordinates: No overlap between Improve Customer Service and Reduce Fuel Costs
    blocks = page.get_text("dict")["blocks"]
    cust_service_y1 = None
    fuel_costs_y0 = None

    for b in blocks:
        if b.get("type") == 0:
            for line in b["lines"]:
                txt = "".join(s["text"] for s in line["spans"]).strip()
                bbox = line["bbox"]
                if "customer service alone" in txt:
                    cust_service_y1 = bbox[3] # bottom of customer service text
                elif txt == "Reduce Fuel Costs:":
                    fuel_costs_y0 = bbox[1] # top of Reduce Fuel Costs heading

    assert cust_service_y1 is not None, "Bounding box for 'customer service alone' must exist"
    assert fuel_costs_y0 is not None, "Bounding box for 'Reduce Fuel Costs:' must exist"

    assert fuel_costs_y0 >= cust_service_y1, (
        f"Overlap detected! 'Reduce Fuel Costs:' starts at {fuel_costs_y0:.2f} pt, "
        f"which is above 'customer service alone.' bottom at {cust_service_y1:.2f} pt"
    )

    # 4. Verify pagination integrity: Page 5 is Terms, Page 7 is How LOCATOR
    assert "Terms and Conditions:" in doc[4].get_text()
    assert "How the LOCATOR makes a difference" in doc[6].get_text()
