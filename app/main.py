from __future__ import annotations

import json
from pathlib import Path

import gradio as gr

from .calculator import calculate
from .config import ROOT
from .document_engine import generate_document
from .parser import parse_quotation
from .pdf_engine import convert_to_pdf
from .validator import validate_proposal

STATE: dict[str, object] = {}

SAMPLE_QUOTATION = """*Quotation*
*category* : lite
Client name : TEST CUSTOMER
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


def load_sample() -> str:
    return SAMPLE_QUOTATION


def analyze(raw_text: str):
    if not raw_text or not raw_text.strip():
        STATE.pop("proposal", None)
        return "", "", "", "", "### [ERROR] Quotation input is empty. Please paste or load a valid quotation."

    try:
        proposal = parse_quotation(raw_text)
        result = calculate(proposal.items)
        template = "LOCATOR Lite.docx" if (
            proposal.category.strip().lower() == "lite"
            and proposal.implementation_type.strip().lower() == "locator"
        ) else "Not active in Phase 1"

        STATE["proposal"] = proposal
        summary = {
            "customer": proposal.customer.name,
            "contact_name": proposal.customer.contact_name,
            "sales_person": proposal.sales_person,
            "category": proposal.category,
            "implementation_type": proposal.implementation_type,
            "quantity": proposal.quantity,
            "reference_no": proposal.reference_no,
            "items": [item.model_dump() for item in proposal.items],
            "renewal": proposal.renewal.model_dump(),
            "note": proposal.note,
            "calculation": result.model_dump(),
            "template": template,
        }
        return (
            json.dumps(summary, indent=2),
            f"AED {result.subtotal:,.2f}",
            f"AED {result.vat:,.2f}",
            f"AED {result.total:,.2f}",
            "### [SUCCESS] Analysis Successful! Review parsed details below and click **Generate Proposal**.",
        )
    except Exception as exc:
        STATE.pop("proposal", None)
        return "", "", "", "", f"### [ERROR] Parsing Error: {exc}"


def generate_outputs(raw_text: str | None = None):
    proposal = STATE.get("proposal")
    if raw_text and raw_text.strip():
        try:
            proposal = parse_quotation(raw_text)
            STATE["proposal"] = proposal
        except Exception as exc:
            return None, None, f"### [ERROR] Parsing Error: {exc}"

    if proposal is None:
        return None, None, "### [ERROR] Please analyze a valid quotation first."

    errors = validate_proposal(proposal)
    if errors:
        return None, None, "### [ERROR] Validation Error: " + " | ".join(errors)

    try:
        docx_path = generate_document(proposal)
        errors = validate_proposal(proposal, docx_path)
        if errors:
            return str(docx_path), None, "### [ERROR] Validation Error: " + " | ".join(errors)

        try:
            pdf_path = convert_to_pdf(docx_path, reference_no=proposal.reference_no)
            return str(docx_path), str(pdf_path), f"### [SUCCESS] Documents Generated Successfully!\n- **DOCX**: `{docx_path}`\n- **PDF**: `{pdf_path}`"

        except Exception as pdf_exc:
            return (
                str(docx_path),
                None,
                f"### [WARNING] DOCX generated successfully, but PDF conversion failed:\n{pdf_exc}",
            )
    except Exception as exc:
        return None, None, f"### [ERROR] Generation Error: {exc}"


def build_app() -> gr.Blocks:
    with gr.Blocks(title="Proposal Automation") as demo:
        gr.Markdown(
            "# Proposal Automation\n"
            "Paste the quotation message, review the parsed data, and click **Generate Proposal**."
        )

        with gr.Row():
            sample_btn = gr.Button("Load Sample Quotation", variant="secondary")

        quotation_input = gr.Textbox(
            label="Quotation Input",
            lines=15,
            value=SAMPLE_QUOTATION,
            placeholder="Paste the quotation message here...",
        )

        analyze_button = gr.Button("Analyze", variant="primary")

        status = gr.Markdown()
        parsed_json = gr.Code(label="Parsed Proposal", language="json", interactive=False)
        subtotal = gr.Textbox(label="Subtotal", interactive=False)
        vat = gr.Textbox(label="VAT 5%", interactive=False)
        total = gr.Textbox(label="Total with VAT", interactive=False)

        generate_button = gr.Button("Generate Proposal", variant="primary")
        docx_file = gr.File(label="Generated DOCX")
        pdf_file = gr.File(label="Generated PDF")
        generation_status = gr.Markdown()

        sample_btn.click(
            load_sample,
            inputs=[],
            outputs=[quotation_input],
        )

        analyze_button.click(
            analyze,
            inputs=[quotation_input],
            outputs=[parsed_json, subtotal, vat, total, status],
        )

        generate_button.click(
            generate_outputs,
            inputs=[quotation_input],
            outputs=[docx_file, pdf_file, generation_status],
        )

    return demo


if __name__ == "__main__":
    app = build_app()
    app.launch()
