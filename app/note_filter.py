from __future__ import annotations

import re
from enum import Enum
from typing import List


class NoteClassification(str, Enum):
    CUSTOMER_FACING = "customer_facing"
    INTERNAL_INSTRUCTION = "internal_instruction"
    EMPTY = "empty"
    AMBIGUOUS = "ambiguous"


# Terms and domains that clearly signify genuine commercial, operational, or contractual terms.
# If any of these tokens appear, the note MUST NOT be classified as an internal workflow instruction.
PROTECTED_COMMERCIAL_TERMS = {
    "noc", "no objection", "certificate", "warranty", "guarantee",
    "payment", "terms", "condition", "conditions", "contract", "advance",
    "cheque", "bank", "transfer", "deposit", "credit", "cash",
    "installation", "install", "reinstallation", "deinstallation", "removal",
    "reconfiguration", "site", "access", "permit", "timing", "schedule",
    "working hours", "pm", "am", "technician", "engineer", "vehicle", "vehicles",
    "device", "devices", "hardware", "software", "subscription", "annual",
    "renewal", "vat", "price", "pricing", "cost", "charge", "charges",
    "discount", "foc", "free of cost", "free", "delivery", "deliver",
    "sensor", "camera", "immobilizer", "sim", "migration", "validity",
    "scope", "training", "support", "maintenance", "sla", "approval",
    "gate pass", "security pass", "trade license", "mulkiya"
}

# Regex matching empty or placeholder notes
EMPTY_NOTE_PATTERN = re.compile(
    r"^(?:n/?a|none|nil|null|blank|\[blank\]|\[none\]|none\s+provided|not\s+provided|no\s+notes?(?:\s+provided)?|not\s+applicable|nothing|-+|–+|—+|\s*)[\.\!\,\s]*$",
    re.IGNORECASE
)

# Regex matching internal workflow actions directed at internal colleagues / quote creators:
# e.g. "pls share it", "please share", "kindly send to client", "check and share", "pls issue quote", etc.
_VERBS = r"(?:share|send|forward|issue|dispatch|submit|provide|email|mail|generate|create|prepare|draft)"
_OBJECTS = r"(?:it|this|that|quote|quotation|proposal|document|draft|copy|file|pdf)"
_RECIPIENTS = r"(?:client|customer|them|user|me|sales|team|person|party|management)"
_MODIFIERS = r"(?:asap|urgently|today|now|immediately|once done|after checking|thanks|thank you|plz|pls|ols)"

INTERNAL_WORKFLOW_REGEX = re.compile(
    rf"^(?:(?:please|pls|plz|ols|kindly|can you|could you|request to)\s+)?"
    rf"(?:just\s+)?"
    rf"(?:(?:check|review|prepare|generate|create|draft)\s+and\s+)?"
    rf"{_VERBS}"
    rf"(?:\s+{_OBJECTS})?"
    rf"(?:\s+(?:to|with|for)\s+(?:the\s+)?{_RECIPIENTS})?"
    rf"(?:\s+{_MODIFIERS})?[\.\!\,\s]*$",
    re.IGNORECASE
)

# Secondary patterns for standalone internal phrases
INTERNAL_STANDALONE_PATTERNS = [
    re.compile(r"^(?:pls|plz|ols|please|kindly)?\s*(?:share|send|forward|issue|draft)\s*(?:it|this|that|quote|quotation|proposal)?[\.\!\,\s]*$", re.IGNORECASE),
    re.compile(r"^(?:for|to be)\s+(?:shared|sent|reviewed|approved)[\.\!\,\s]*$", re.IGNORECASE),
    re.compile(r"^(?:internal|internal use only|for internal circulation)[\.\!\,\s]*$", re.IGNORECASE),
]


def classify_note(text: str) -> NoteClassification:
    """Classify a single note line or statement into one of:
    - EMPTY: whitespace or placeholder
    - INTERNAL_INSTRUCTION: workflow/sharing instructions meant for colleagues, not customer
    - CUSTOMER_FACING: commercial, contractual, or operational conditions
    - AMBIGUOUS: notes requiring preservation because they might have commercial relevance
    """
    if not text:
        return NoteClassification.EMPTY

    cleaned = text.strip().strip("-*•").strip()
    cleaned = re.sub(r"\[(?:blank|none)\]", "", cleaned, flags=re.I).strip()
    if not cleaned or EMPTY_NOTE_PATTERN.match(cleaned):
        return NoteClassification.EMPTY

    lower_text = cleaned.lower()

    # 1. Commercial Keyword Protection:
    # If the text mentions any commercial/operational/contractual term, it cannot be an internal sharing instruction.
    words = set(re.findall(r"\b[a-z0-9_]+\b", lower_text))
    if any(term in words for term in PROTECTED_COMMERCIAL_TERMS):
        return NoteClassification.CUSTOMER_FACING

    # Also check multi-word protected phrases
    if any(phrase in lower_text for phrase in ["free of cost", "working hours", "gate pass", "security pass", "trade license"]):
        return NoteClassification.CUSTOMER_FACING

    # 2. Internal Workflow Instruction Matching:
    if INTERNAL_WORKFLOW_REGEX.match(cleaned):
        return NoteClassification.INTERNAL_INSTRUCTION

    for pat in INTERNAL_STANDALONE_PATTERNS:
        if pat.match(cleaned):
            return NoteClassification.INTERNAL_INSTRUCTION

    # 3. Default: If not clearly an internal workflow instruction, preserve it!
    # Ambiguous or customer-facing notes are preserved so no legitimate requirements are lost.
    return NoteClassification.CUSTOMER_FACING


def get_customer_facing_notes(raw_note: str) -> List[str]:
    """Extract and filter customer-facing notes from raw user notes.
    Excludes internal workflow instructions (e.g. 'Pls share it') and empty notes.
    Preserves genuine commercial, operational, and contractual requirements in their original order.
    """
    if not raw_note:
        return []

    # Split by newlines first
    raw_lines = [line.strip() for line in raw_note.split("\n")]
    result: List[str] = []

    for line in raw_lines:
        if not line:
            continue

        # If a line contains multiple sentences where one is an internal instruction
        # (e.g., "Client has to provide NOC for current devices. Pls share it.")
        # split into candidate clauses while preserving clauses that are customer-facing.
        sentences = re.split(r"(?<=[.!?])\s+", line)
        kept_sentences = []
        for s in sentences:
            s_clean = s.strip()
            if not s_clean:
                continue
            classification = classify_note(s_clean)
            if classification in (NoteClassification.CUSTOMER_FACING, NoteClassification.AMBIGUOUS):
                kept_sentences.append(s_clean)

        if kept_sentences:
            combined = " ".join(kept_sentences).strip()
            if combined:
                result.append(combined)

    return result


def render_combined_note_section(
    p,
    renewal_text: str,
    customer_notes: List[str],
    w_ns: str = "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    ns: dict | None = None,
) -> None:
    """Format the NOTE section paragraph with automatic renewal condition (a.)
    and customer-facing notes (b., c., ...).
    """
    from lxml import etree

    if ns is None:
        ns = {"w": w_ns}

    pPr = p.xpath("./w:pPr", namespaces=ns)
    pPr_elem = pPr[0] if pPr else None

    # Clear paragraph contents but retain pPr
    p.clear()
    if pPr_elem is not None:
        p.append(pPr_elem)

    # Ensure left alignment and keepLines
    if pPr_elem is not None:
        for jc in pPr_elem.xpath("./w:jc", namespaces=ns):
            pPr_elem.remove(jc)
        for ind in pPr_elem.xpath("./w:ind", namespaces=ns):
            pPr_elem.remove(ind)
        jc = etree.SubElement(pPr_elem, f"{{{w_ns}}}jc")
        jc.set(f"{{{w_ns}}}val", "left")
        if not pPr_elem.xpath("./w:keepLines", namespaces=ns):
            etree.SubElement(pPr_elem, f"{{{w_ns}}}keepLines")

    # Heading: "NOTE:"
    r_head = etree.SubElement(p, f"{{{w_ns}}}r")
    rPr_head = etree.SubElement(r_head, f"{{{w_ns}}}rPr")
    rf_head = etree.SubElement(rPr_head, f"{{{w_ns}}}rFonts")
    rf_head.set(f"{{{w_ns}}}ascii", "Open Sans")
    rf_head.set(f"{{{w_ns}}}hAnsi", "Open Sans")
    rf_head.set(f"{{{w_ns}}}cs", "Open Sans")
    etree.SubElement(rPr_head, f"{{{w_ns}}}b")
    etree.SubElement(rPr_head, f"{{{w_ns}}}sz").set(f"{{{w_ns}}}val", "24")
    etree.SubElement(rPr_head, f"{{{w_ns}}}szCs").set(f"{{{w_ns}}}val", "24")
    t_head = etree.SubElement(r_head, f"{{{w_ns}}}t")
    t_head.text = "NOTE:"

    etree.SubElement(r_head, f"{{{w_ns}}}br")

    # Item a: Automatic Renewal Note
    r_a = etree.SubElement(p, f"{{{w_ns}}}r")
    rPr_a = etree.SubElement(r_a, f"{{{w_ns}}}rPr")
    rf_a = etree.SubElement(rPr_a, f"{{{w_ns}}}rFonts")
    rf_a.set(f"{{{w_ns}}}ascii", "Open Sans")
    rf_a.set(f"{{{w_ns}}}hAnsi", "Open Sans")
    rf_a.set(f"{{{w_ns}}}cs", "Open Sans")
    etree.SubElement(rPr_a, f"{{{w_ns}}}sz").set(f"{{{w_ns}}}val", "24")
    etree.SubElement(rPr_a, f"{{{w_ns}}}szCs").set(f"{{{w_ns}}}val", "24")
    t_a = etree.SubElement(r_a, f"{{{w_ns}}}t")
    t_a.text = f"a. {renewal_text}"

    # Items b, c, ...: Filtered Customer Notes
    last_r = r_a
    for idx, c_note in enumerate(customer_notes):
        letter = chr(ord("b") + idx)
        etree.SubElement(last_r, f"{{{w_ns}}}br")
        r_item = etree.SubElement(p, f"{{{w_ns}}}r")
        rPr_item = etree.SubElement(r_item, f"{{{w_ns}}}rPr")
        rf_item = etree.SubElement(rPr_item, f"{{{w_ns}}}rFonts")
        rf_item.set(f"{{{w_ns}}}ascii", "Open Sans")
        rf_item.set(f"{{{w_ns}}}hAnsi", "Open Sans")
        rf_item.set(f"{{{w_ns}}}cs", "Open Sans")
        etree.SubElement(rPr_item, f"{{{w_ns}}}sz").set(f"{{{w_ns}}}val", "24")
        etree.SubElement(rPr_item, f"{{{w_ns}}}szCs").set(f"{{{w_ns}}}val", "24")
        t_item = etree.SubElement(r_item, f"{{{w_ns}}}t")
        t_item.text = f"{letter}. {c_note}"
        last_r = r_item


def format_renewal_note_text(
    proposal,
    default_amount: float | str,
    template_type: str = "locator",
) -> str:
    """Format the renewal note string (clause a.).
    If multiple renewal items exist, generates a combined note:
    e.g. 'Annual Subscription charges from Second year onwards will be AED330.00 (plus VAT) per vehicle per year, and Cloud Subscription renewal charges will be AED150.00 (plus VAT) per vehicle per year.'
    If single or no renewal items, generates the standard single-clause text.
    """
    from .formatter import format_money

    is_asateel = template_type.lower() == "asateel"

    if proposal.renewal.items and len(proposal.renewal.items) > 1:
        clauses = []
        for idx, item in enumerate(proposal.renewal.items):
            amt_str = format_money(item.amount)
            if idx == 0:
                if is_asateel:
                    clause = f"ASATEEL Renewal charges from Second year onwards will be AED{amt_str} (plus VAT) per vehicle per year"
                else:
                    clause = f"Annual Subscription charges from Second year onwards will be AED{amt_str} (plus VAT) per vehicle per year"
            else:
                label = item.label.strip()
                if item.product in {"cloud_subscription", "dashcam"} or any(k in label.lower() for k in ["cloud", "dashcam", "dash cam", "streaming"]):
                    clause = f"Cloud Subscription renewal charges will be AED{amt_str} (plus VAT) per vehicle per year"
                else:
                    clause = f"{label.title()} renewal charges will be AED{amt_str} (plus VAT) per vehicle per year"
            clauses.append(clause)

        if len(clauses) == 2:
            return f"{clauses[0]}, and {clauses[1]}."
        else:
            return f"{', '.join(clauses[:-1])}, and {clauses[-1]}."

    ren_amt = proposal.renewal.amount if proposal.renewal.amount is not None else default_amount
    ren_str = format_money(ren_amt) if isinstance(ren_amt, (int, float)) else str(ren_amt)
    if is_asateel:
        return f"ASATEEL Renewal charges from Second year onwards will be AED{ren_str} (plus VAT) per vehicle per year."
    return f"Annual Subscription charges from Second year onwards will be AED{ren_str} (plus VAT) per vehicle per year."

