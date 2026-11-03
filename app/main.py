from __future__ import annotations

import json
import re
import traceback
from pathlib import Path

import gradio as gr
from fastapi import Request
from fastapi.responses import JSONResponse

from .calculator import calculate
from .config import ROOT
from .document_engine import generate_document
from .models import ProposalData, RenewalItem, RenewalAmbiguity
from .parser import parse_quotation, AmbiguousRenewalError
from .pdf_engine import convert_to_pdf
from .template_selector import select_template
from .validator import validate_proposal

STATE: dict[str, object] = {}


def resolve_ambiguous_renewals(proposal: ProposalData, ambiguities: list[RenewalAmbiguity]) -> ProposalData:
    """Automatically resolve unlabelled renewal amounts to the primary subscription or recurring items."""
    if not proposal or not ambiguities:
        return proposal

    recurring_types = {"subscription", "rental_subscription", "asateel", "cloud_subscription"}
    assigned_products = {ri.product for ri in proposal.renewal.items}

    for amb in ambiguities:
        chosen_prod = None

        # 1. Prefer unassigned recurring candidate
        for prod in amb.candidate_products:
            if prod in recurring_types and prod not in assigned_products:
                chosen_prod = prod
                break

        # 2. Prefer any recurring candidate
        if not chosen_prod:
            for prod in amb.candidate_products:
                if prod in recurring_types:
                    chosen_prod = prod
                    break

        # 3. Prefer non-one-time candidates
        if not chosen_prod:
            for prod in amb.candidate_products:
                if prod not in {"installation", "hardware", "data_card_512gb", "dashcam"}:
                    chosen_prod = prod
                    break

        # 4. Fallback: primary subscription or first candidate
        if not chosen_prod:
            primary_sub = next((i for i in proposal.items if i.item_type == "subscription"), None)
            chosen_prod = (
                primary_sub.product
                if primary_sub
                else (amb.candidate_products[0] if amb.candidate_products else "subscription")
            )

        matched_item = next((i for i in proposal.items if i.product == chosen_prod), None)
        label = (
            matched_item.description.split("\n")[0].strip()
            if matched_item
            else (chosen_prod.replace("_", " ").title() if chosen_prod else "Subscription")
        )
        prod_id = matched_item.product if matched_item else (chosen_prod or "subscription")

        proposal.renewal.items.append(
            RenewalItem(
                product=prod_id,
                label=label,
                amount=amb.amount,
                optional=amb.optional,
            )
        )
        assigned_products.add(prod_id)

    # Clear ambiguities
    proposal.renewal_ambiguities = []
    proposal.renewal.ambiguities = []

    # Ensure primary renewal amount is set if it was None
    if proposal.renewal.amount is None and proposal.renewal.items:
        primary_item = next(
            (ri for ri in proposal.renewal.items if ri.product in {"subscription", "rental_subscription", "asateel"}),
            proposal.renewal.items[0],
        )
        proposal.renewal.amount = primary_item.amount
        proposal.renewal.optional = primary_item.optional

    return proposal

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
        STATE.pop("ambiguities", None)
        STATE.pop("last_raw_hash", None)
        return (
            "", "", "", "",
            "### [ERROR] Quotation input is empty. Please paste or load a valid quotation.",
        )

    try:
        proposal = parse_quotation(raw_text)
    except AmbiguousRenewalError as amb_exc:
        STATE.pop("proposal", None)
        STATE.pop("ambiguities", None)
        STATE.pop("last_raw_hash", None)
        return (
            "", "", "", "",
            f"### [ERROR] Validation Error: {amb_exc}",
        )
    except Exception as exc:
        traceback.print_exc()
        STATE.pop("proposal", None)
        STATE.pop("ambiguities", None)
        STATE.pop("last_raw_hash", None)
        return (
            "", "", "", "",
            f"### [ERROR] Parsing Error: {exc}",
        )

    STATE["proposal"] = proposal
    STATE.pop("ambiguities", None)
    STATE["last_raw_hash"] = hash(raw_text.strip())

    result = calculate(proposal.items)
    try:
        template_key, _ = select_template(proposal.category, proposal.implementation_type)
    except Exception:
        template_key = "LOCATOR Lite"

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
        "template": template_key,
    }
    return (
        json.dumps(summary, indent=2),
        f"AED {result.subtotal:,.2f}",
        f"AED {result.vat:,.2f}",
        f"AED {result.total:,.2f}",
        "### [SUCCESS] Analysis Successful! Review parsed details below and click **Generate Proposal**.",
    )


def apply_renewal_assignment(choice: str):
    """Backwards-compatible helper for programmatic assignment."""
    proposal = STATE.get("proposal")
    ambiguities = STATE.get("ambiguities")
    if not proposal:
        return "", "### [ERROR] No proposal loaded."

    if ambiguities:
        m = re.search(r"\(([^)]+)\)$", choice.strip())
        selected_prod = m.group(1).strip() if m else choice.strip()

        amb = ambiguities.pop(0)
        matched_item = next((i for i in proposal.items if i.product == selected_prod), None)
        prod_id = matched_item.product if matched_item else selected_prod
        label = matched_item.description.split("\n")[0].strip() if matched_item else selected_prod.replace("_", " ").title()

        proposal.renewal.items.append(
            RenewalItem(
                product=prod_id,
                label=label,
                amount=amb.amount,
                optional=amb.optional,
            )
        )
        proposal.renewal_ambiguities = ambiguities
        proposal.renewal.ambiguities = ambiguities

    result = calculate(proposal.items)
    summary = {
        "customer": proposal.customer.name,
        "items": [item.model_dump() for item in proposal.items],
        "renewal": proposal.renewal.model_dump(),
        "calculation": result.model_dump(),
    }
    return json.dumps(summary, indent=2), "### [SUCCESS] Renewal charge assigned."


def generate_outputs(raw_text: str | None = None):
    proposal = STATE.get("proposal")
    raw_hash = hash(raw_text.strip()) if raw_text else None
    last_hash = STATE.get("last_raw_hash")

    # If proposal is missing, or raw_text was changed by user, attempt to parse
    if proposal is None or (raw_text and raw_text.strip() and raw_hash != last_hash):
        if raw_text and raw_text.strip():
            try:
                proposal = parse_quotation(raw_text)
                STATE["proposal"] = proposal
                STATE["last_raw_hash"] = raw_hash
            except AmbiguousRenewalError as amb_exc:
                return None, None, f"### [ERROR] Validation Error: {amb_exc}"
            except Exception as exc:
                traceback.print_exc()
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
            return (
                str(docx_path),
                str(pdf_path),
                f"### [SUCCESS] Documents Generated Successfully!\n- **DOCX**: `{docx_path}`\n- **PDF**: `{pdf_path}`",
            )

        except Exception as pdf_exc:
            traceback.print_exc()
            return (
                str(docx_path),
                None,
                f"### [WARNING] DOCX generated successfully, but PDF conversion failed:\n{pdf_exc}",
            )
    except Exception as exc:
        traceback.print_exc()
        return None, None, f"### [ERROR] Generation Error: {exc}"


def process_proposal_api(raw_text: str) -> dict:
    if not raw_text or not raw_text.strip():
        return {"success": False, "error": "Quotation input is empty."}

    try:
        proposal = parse_quotation(raw_text)
    except AmbiguousRenewalError as amb_exc:
        return {"success": False, "error": str(amb_exc)}

    result = calculate(proposal.items)
    template_key, _ = select_template(proposal.category, proposal.implementation_type)

    docx_path = generate_document(proposal)
    pdf_path = convert_to_pdf(docx_path, reference_no=proposal.reference_no)

    return {
        "success": True,
        "customer": proposal.customer.name,
        "region": proposal.customer.region,
        "sales_person": proposal.sales_person,
        "category": proposal.category,
        "implementation_type": proposal.implementation_type,
        "quantity": proposal.quantity,
        "reference_no": proposal.reference_no,
        "template": template_key,
        "calculation": {
            "subtotal": result.subtotal,
            "vat": result.vat,
            "total": result.total,
        },
        "files": {
            "docx": str(docx_path),
            "pdf": str(pdf_path),
        },
    }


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
            outputs=[
                parsed_json,
                subtotal,
                vat,
                total,
                status,
            ],
        )

        generate_button.click(
            generate_outputs,
            inputs=[quotation_input],
            outputs=[docx_file, pdf_file, generation_status],
        )

    @demo.app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception):
        traceback.print_exc()
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": str(exc),
                "detail": traceback.format_exc(),
            },
        )

    @demo.app.post("/api/proposal")
    @demo.app.post("/api/generate")
    @demo.app.post("/api/parse")
    async def api_proposal(request: Request):
        try:
            content_type = request.headers.get("content-type", "")
            if "json" in content_type.lower():
                body = await request.json()
                raw_text = body.get("text") or body.get("quotation") or body.get("raw_text") or ""
                if not raw_text and isinstance(body, str):
                    raw_text = body
            else:
                body_bytes = await request.body()
                raw_text = body_bytes.decode("utf-8", errors="replace")

            res = process_proposal_api(raw_text)
            status_code = 200 if res.get("success") else 400
            return JSONResponse(status_code=status_code, content=res)
        except Exception as exc:
            traceback.print_exc()
            return JSONResponse(
                status_code=500,
                content={
                    "success": False,
                    "error": str(exc),
                    "detail": traceback.format_exc(),
                },
            )

    return demo


if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", "8000"))
    app = build_app()
    app.launch(server_name="127.0.0.1", server_port=port, _app=app.app)


