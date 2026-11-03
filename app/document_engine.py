from __future__ import annotations

from pathlib import Path

from .models import ProposalData
from .template_selector import select_template
from .templates.locator_lite import generate as generate_lite
from .templates.locator_lite_rental import generate as generate_lite_rental
from .templates.locator_pro import generate as generate_pro
from .templates.locator_pro_rental import generate as generate_pro_rental
from .templates.asateel import generate as generate_asateel
from .templates.locator_pro_dashcam import generate as generate_pro_dashcam
from .config import GENERATED_DIR


def _safe_filename(value: str) -> str:
    keep = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_ "
    cleaned = "".join(ch for ch in value if ch in keep).strip()
    return cleaned.replace(" ", "_") or "proposal"


def generate_document(proposal: ProposalData) -> Path:
    template_key, template_path = select_template(
        proposal.category,
        proposal.implementation_type,
    )

    filename = f"{_safe_filename(proposal.customer.name)}_{proposal.reference_no.replace('/', '-')}.docx"
    output_path = GENERATED_DIR / filename

    if template_key in {"LOCATOR Lite", "lite_locator"}:
        return generate_lite(proposal, template_path, output_path)
    elif template_key in {"LOCATOR Lite Rental", "lite_rental"}:
        return generate_lite_rental(proposal, template_path, output_path)
    elif template_key in {"LOCATOR Pro", "pro_locator"}:
        return generate_pro(proposal, template_path, output_path)
    elif template_key in {"LOCATOR Pro Rental", "pro_rental", "LOCATOR Pro - Rental"}:
        return generate_pro_rental(proposal, template_path, output_path)
    elif template_key in {"ASATEEL", "asateel"}:
        return generate_asateel(proposal, template_path, output_path)
    elif template_key in {"LOCATOR Pro + DASHCAM", "locator_pro_dashcam", "pro_dashcam"}:
        return generate_pro_dashcam(proposal, template_path, output_path)

    raise ValueError(f"Template adapter not implemented yet: {template_key}")

