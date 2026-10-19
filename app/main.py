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
from .models import RenewalItem
from .parser import parse_quotation, AmbiguousRenewalError
from .pdf_engine import convert_to_pdf
from .template_selector import select_template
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
        STATE.pop("ambiguities", None)
        STATE.pop("last_raw_hash", None)
        return (
            "", "", "", "",
            "### [ERROR] Quotation input is empty. Please paste or load a valid quotation.",
            gr.update(visible=False),
            gr.update(choices=[], value=None),
            "",
        )

    try:
        proposal = parse_quotation(raw_text)
        result = calculate(proposal.items)
        try:
            template_key, _ = select_template(proposal.category, proposal.implementation_type)
            template = template_key
        except Exception:
            template = "Not active in Phase 1"

        STATE["proposal"] = proposal
        STATE["last_raw_hash"] = hash(raw_text.strip())
        STATE.pop("ambiguities", None)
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
            gr.update(visible=False),
            gr.update(choices=[], value=None),
            "",
        )
    except AmbiguousRenewalError as amb_exc:
        # Ambiguous renewal price encountered: preserve all parsed quotation items and calculations!
        partial = amb_exc.partial_proposal
        STATE["proposal"] = partial
        STATE["ambiguities"] = list(amb_exc.ambiguities)
        STATE["last_raw_hash"] = hash(raw_text.strip())
        result = calculate(partial.items) if partial and partial.items else None

        try:
            template_key, _ = select_template(partial.category, partial.implementation_type)
        except Exception:
            template_key = "LOCATOR Lite"

        summary = {
            "customer": partial.customer.name if partial else "",
            "contact_name": partial.customer.contact_name if partial else "",
            "sales_person": partial.sales_person if partial else "",
            "category": partial.category if partial else "",
            "implementation_type": partial.implementation_type if partial else "",
            "quantity": partial.quantity if partial else 1,
            "reference_no": partial.reference_no if partial else "",
            "items": [item.model_dump() for item in partial.items] if partial else [],
            "renewal": partial.renewal.model_dump() if partial else {},
            "unresolved_renewal_ambiguities": [a.model_dump() for a in amb_exc.ambiguities],
            "note": partial.note if partial else "",
            "calculation": result.model_dump() if result else {},
            "template": template_key,
        }

        # Build dropdown choices from candidates of the first ambiguity
        amb = amb_exc.ambiguities[0] if amb_exc.ambiguities else None
        choices = []
        if amb:
            for prod_id, label in zip(amb.candidate_products, amb.candidate_labels):
                choices.append(f"{label} ({prod_id})")

        amb_info_text = (
            f"**Action Required: Ambiguous Renewal Price `{amb.raw_entry}` (AED {amb.amount:g})**\n\n"
            f"This renewal amount matches multiple quotation items. Please select the intended charge type "
            f"from the options below and click **Apply Renewal Assignment**, or add an explicit label in the quotation input (e.g. 'Cloud : {amb.amount:g} AED')."
            if amb else ""
        )

        cand_names = [f"'{lbl}'" for lbl in (amb.candidate_labels if amb else [])]
        return (
            json.dumps(summary, indent=2),
            f"AED {result.subtotal:,.2f}" if result else "",
            f"AED {result.vat:,.2f}" if result else "",
            f"AED {result.total:,.2f}" if result else "",
            f"### [ACTION REQUIRED] Ambiguous Renewal Price: '{amb_exc.raw_entry}' matches multiple quotation items: {', '.join(cand_names)}. Please select the correct charge in the Renewal Assignment section below or add explicit labels in the quotation text.",
            gr.update(visible=True),
            gr.update(choices=choices, value=choices[0] if choices else None),
            amb_info_text,
        )
    except Exception as exc:
        traceback.print_exc()
        STATE.pop("proposal", None)
        STATE.pop("ambiguities", None)
        STATE.pop("last_raw_hash", None)
        return (
            "", "", "", "",
            f"### [ERROR] Parsing Error: {exc}",
            gr.update(visible=False),
            gr.update(choices=[], value=None),
            "",
        )


def apply_renewal_assignment(choice: str):
    proposal = STATE.get("proposal")
    ambiguities = STATE.get("ambiguities")
    if not proposal or not ambiguities:
        return (
            "",
            "### [ERROR] No ambiguous renewal item to assign.",
            gr.update(visible=False),
            gr.update(choices=[], value=None),
            "",
        )

    # Choice format: "Description or Label (product_id)"
    m = re.search(r"\(([^)]+)\)$", choice.strip())
    selected_prod = m.group(1).strip() if m else choice.strip()

    amb = ambiguities[0]
    matched_item = next((i for i in proposal.items if i.product == selected_prod), None)
    if not matched_item:
        matched_item = next(
            (i for i in proposal.items if selected_prod.lower() in i.description.lower() or selected_prod.lower() in i.product.lower()),
            None,
        )

    prod_id = matched_item.product if matched_item else selected_prod
    label = matched_item.description.split("\n")[0].strip() if matched_item else selected_prod.replace("_", " ").title()

    # Add resolved renewal item to proposal
    proposal.renewal.items.append(
        RenewalItem(
            product=prod_id,
            label=label,
            amount=amb.amount,
            optional=amb.optional,
        )
    )

    # Remove resolved ambiguity
    ambiguities.pop(0)
    proposal.renewal_ambiguities = ambiguities
    proposal.renewal.ambiguities = ambiguities

    # Ensure primary renewal amount is set if it was None
    if proposal.renewal.amount is None and proposal.renewal.items:
        primary_item = next(
            (ri for ri in proposal.renewal.items if ri.product in {"subscription", "rental_subscription", "asateel"}),
            proposal.renewal.items[0],
        )
        proposal.renewal.amount = primary_item.amount
        proposal.renewal.optional = primary_item.optional

    # Recalculate summary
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
        "unresolved_renewal_ambiguities": [a.model_dump() for a in proposal.renewal_ambiguities],
        "note": proposal.note,
        "calculation": result.model_dump(),
        "template": template_key,
    }

    if ambiguities:
        next_amb = ambiguities[0]
        choices = [f"{lbl} ({pid})" for pid, lbl in zip(next_amb.candidate_products, next_amb.candidate_labels)]
        amb_info = (
            f"**Assigned to '{label}'! Next Ambiguous Item: `{next_amb.raw_entry}` (AED {next_amb.amount:g})**\n\n"
            f"Please select which item this renewal amount belongs to:"
        )
        return (
            json.dumps(summary, indent=2),
            f"### [INFO] Assigned renewal '{amb.raw_entry}' to **{label}**. Please resolve the next ambiguous item.",
            gr.update(visible=True),
            gr.update(choices=choices, value=choices[0] if choices else None),
            amb_info,
        )
    else:
        STATE.pop("ambiguities", None)
        return (
            json.dumps(summary, indent=2),
            f"### [SUCCESS] Renewal charge '{amb.raw_entry}' successfully assigned to **{label}**! All renewal mappings are resolved. You can now click **Generate Proposal**.",
            gr.update(visible=False),
            gr.update(choices=[], value=None),
            "",
        )


def generate_outputs(raw_text: str | None = None):
    proposal = STATE.get("proposal")
    ambiguities = STATE.get("ambiguities")
    raw_hash = hash(raw_text.strip()) if raw_text else None
    last_hash = STATE.get("last_raw_hash")

    # If proposal is missing, or raw_text was changed by user, attempt to parse
    if proposal is None or (raw_text and raw_text.strip() and raw_hash != last_hash):
        if raw_text and raw_text.strip():
            try:
                proposal = parse_quotation(raw_text)
                STATE["proposal"] = proposal
                STATE["last_raw_hash"] = raw_hash
            except Exception as exc:
                traceback.print_exc()
                return None, None, f"### [ERROR] Parsing Error: {exc}"

    if proposal is None:
        return None, None, "### [ERROR] Please analyze a valid quotation first."

    # Block generation if there are unresolved renewal ambiguities
    if proposal.has_unresolved_renewal or (ambiguities and len(ambiguities) > 0):
        amb = proposal.renewal_ambiguities[0] if proposal.renewal_ambiguities else ambiguities[0]
        return (
            None,
            None,
            f"### [ERROR] Validation Error: Ambiguous renewal price '{amb.raw_entry}' has not been assigned. "
            "Please select the matching item in the Renewal Assignment section above or add explicit labels in the quotation text (e.g. 'Cloud : 150 AED').",
        )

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

    proposal = parse_quotation(raw_text)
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

        # Interactive Renewal Resolution UI
        with gr.Group(visible=False) as renewal_resolution_group:
            gr.Markdown("### ⚠️ Ambiguous Renewal Item Assignment")
            renewal_ambiguity_info = gr.Markdown()
            with gr.Row():
                renewal_assignment_dropdown = gr.Dropdown(
                    label="Assign to Quotation Item",
                    choices=[],
                    interactive=True,
                )
                apply_renewal_btn = gr.Button("Apply Renewal Assignment", variant="secondary")

        generate_button = gr.Button("Generate Proposal", variant="primary")
        docx_file = gr.File(label="Generated DOCX")
        pdf_file = gr.File(label="Generated PDF")
        generation_status = gr.Markdown()

        sample_btn.click(
            lambda: (load_sample(), gr.update(visible=False)),
            inputs=[],
            outputs=[quotation_input, renewal_resolution_group],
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
                renewal_resolution_group,
                renewal_assignment_dropdown,
                renewal_ambiguity_info,
            ],
        )

        apply_renewal_btn.click(
            apply_renewal_assignment,
            inputs=[renewal_assignment_dropdown],
            outputs=[
                parsed_json,
                status,
                renewal_resolution_group,
                renewal_assignment_dropdown,
                renewal_ambiguity_info,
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
    app = build_app()
    app.launch()

