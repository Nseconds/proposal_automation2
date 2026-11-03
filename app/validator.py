from __future__ import annotations

from pathlib import Path

from .calculator import calculate
from .models import ProposalData


def validate_proposal(proposal: ProposalData, docx_path: Path | None = None) -> list[str]:
    errors: list[str] = []

    if not proposal.customer.name.strip():
        errors.append("Customer name is missing.")
    if not proposal.implementation_type.strip():
        errors.append("Implementation type is missing.")
    if proposal.quantity < 1:
        errors.append("Quantity must be at least 1.")
    if not proposal.items:
        errors.append("No quotation items found.")
    if proposal.has_unresolved_renewal:
        amb_desc = ", ".join(f"'{a.raw_entry}'" for a in proposal.renewal_ambiguities) or "one or more renewal items"
        errors.append(
            f"Ambiguous renewal mapping unresolved for {amb_desc}. "
            "Please specify explicit charge labels under Renewal in the quotation text (e.g. 'Subs : ...', 'Cloud : ...')."
        )

    if docx_path is not None and not docx_path.exists():
        errors.append("Generated DOCX does not exist.")

    return errors
