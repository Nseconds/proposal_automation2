from __future__ import annotations

from datetime import date
from pathlib import Path
import re
import zipfile
from lxml import etree

from ..calculator import calculate, line_total
from ..models import ProposalData

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {
    "w": W_NS,
    "v": "urn:schemas-microsoft-com:vml",
    "wps": "http://schemas.microsoft.com/office/word/2010/wordprocessingShape",
    "wpg": "http://schemas.microsoft.com/office/word/2010/wordprocessingGroup",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
}


def _set_cell_text(tr, col_idx: int, text: str, clear_runs: list[int] | None = None) -> None:
    tcs = tr.xpath("./w:tc", namespaces=NS)
    if col_idx >= len(tcs):
        return
    tc = tcs[col_idx]
    ps = tc.xpath("./w:p", namespaces=NS)
    if not ps:
        return
    p = ps[0]
    runs = p.xpath("./w:r", namespaces=NS)
    if not runs:
        r = etree.SubElement(p, f"{{{W_NS}}}r")
        t = etree.SubElement(r, f"{{{W_NS}}}t")
        t.text = text
        if text.startswith(" ") or text.endswith(" "):
            t.set(f"{{{W_NS}}}space", "preserve")
        return

    # Set main text in first run
    t_nodes = runs[0].xpath("./w:t", namespaces=NS)
    if not t_nodes:
        t = etree.SubElement(runs[0], f"{{{W_NS}}}t")
        t.text = text
    else:
        t_nodes[0].text = text
    if text.startswith(" ") or text.endswith(" "):
        t_nodes[0].set(f"{{{W_NS}}}space", "preserve")

    # Clear specified extra runs
    if clear_runs:
        for idx in clear_runs:
            if idx < len(runs):
                for t in runs[idx].xpath("./w:t", namespaces=NS):
                    t.text = ""


def _update_document_xml(xml_bytes: bytes, proposal: ProposalData) -> bytes:
    root = etree.fromstring(xml_bytes)

    # 1. Calculate financial items
    hardware = next((item for item in proposal.items if item.product == "hardware"), None)
    subscription = next((item for item in proposal.items if item.product == "subscription"), None)
    calc_res = calculate(proposal.items)

    hw_qty = hardware.quantity if hardware else proposal.quantity
    hw_unit = hardware.unit_price if hardware else 0.0
    hw_tot = line_total(hardware) if hardware else 0.0

    sub_qty = subscription.quantity if subscription else proposal.quantity
    sub_unit = subscription.unit_price if subscription else 0.0
    sub_tot = line_total(subscription) if subscription else 0.0

    def set_run_text(p, run_idx, text):
        runs = p.xpath("./w:r", namespaces=NS)
        if run_idx < len(runs):
            t_nodes = runs[run_idx].xpath("./w:t", namespaces=NS)
            if t_nodes:
                t_nodes[0].text = text
                if text.startswith(" ") or text.endswith(" "):
                    t_nodes[0].set(f"{{{W_NS}}}space", "preserve")
            else:
                t = etree.SubElement(runs[run_idx], f"{{{W_NS}}}t")
                t.text = text
                if text.startswith(" ") or text.endswith(" "):
                    t.set(f"{{{W_NS}}}space", "preserve")

    def clear_run_text(p, run_idx):
        runs = p.xpath("./w:r", namespaces=NS)
        if run_idx < len(runs):
            for t in runs[run_idx].xpath("./w:t", namespaces=NS):
                t.text = ""

    # Date fallback if empty
    p_date = proposal.proposal_date
    if not p_date:
        now = date.today()
        p_date = f"{now.day} {now.strftime('%B')} {now.year}"

    # Target fields update in paragraphs
    all_ps = root.xpath("//w:p", namespaces=NS)
    for p_idx, p in enumerate(all_ps):
        text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()

        # COVER: Reference Number (Choice P#046 & Fallback P#063)
        if text.startswith("CARA_4763"):
            set_run_text(p, 0, proposal.reference_no)
            clear_run_text(p, 1)
            clear_run_text(p, 2)
            clear_run_text(p, 3)

        # COVER: Date (Choice P#047 & Fallback P#064)
        elif text == "25 September 2026" or (text.endswith("September 2026") and len(text) < 30):
            set_run_text(p, 3, p_date)

        # COVER: Customer Name (Choice P#048 & Fallback P#065)
        elif text == "CARA JEWELLERS FZC":
            set_run_text(p, 0, proposal.customer.name)

        # COVER: Contact Name (Choice P#049 & Fallback P#066)
        elif text.startswith("Mr. Amrish"):
            set_run_text(p, 0, proposal.customer.contact_name)
            clear_run_text(p, 1)

        # COVER: Prepared By (Choice P#050 & Fallback P#067)
        elif text == "Ajmal Roshan" and p_idx in (50, 67):
            set_run_text(p, 0, proposal.sales_person)

        # PAGE 2: Greeting (P#087)
        elif text.startswith("Dear Mr. Amrish,") or (text.startswith("Dear ") and text.endswith(",")):
            set_run_text(p, 0, f"Dear {proposal.customer.contact_name},")

        # PAGE 2: Intro (P#088)
        elif "We are pleased to submit our best quotation" in text:
            set_run_text(p, 1, f"M/S {proposal.customer.name}")
            runs = p.xpath("./w:r", namespaces=NS)
            if len(runs) > 2:
                t_nodes = runs[2].xpath("./w:t", namespaces=NS)
                if t_nodes and t_nodes[0].text:
                    qty_str = f"{proposal.quantity:02d}" if proposal.quantity > 1 else f"{proposal.quantity}"
                    t_nodes[0].text = re.sub(r"\d+ vehicles?", f"{qty_str} vehicles", t_nodes[0].text)

        # PAGE 2: Renewal Note (P#119)
        elif "Annual Subscription charges from Second year onwards" in text:
            if proposal.renewal.amount is not None:
                runs = p.xpath("./w:r", namespaces=NS)
                if len(runs) > 3:
                    t_nodes = runs[3].xpath("./w:t", namespaces=NS)
                    if t_nodes:
                        ren_val = proposal.renewal.amount
                        ren_str = f"{ren_val:g}" if isinstance(ren_val, (int, float)) else str(ren_val)
                        t_nodes[0].text = ren_str

    # 2. QUOTATION TABLE (Table 0)
    tables = root.xpath("//w:tbl", namespaces=NS)
    if tables:
        tbl = tables[0]
        rows = tbl.xpath("./w:tr", namespaces=NS)

        def fmt_num(val: float) -> str:
            if val.is_integer():
                return f"{int(val)}"
            return f"{val:,.2f}"

        # Row 1: Hardware
        if len(rows) > 1:
            hw_row = rows[1]
            _set_cell_text(hw_row, 2, f"{hw_qty:02d}")
            _set_cell_text(hw_row, 3, fmt_num(hw_unit), clear_runs=[1])
            _set_cell_text(hw_row, 4, fmt_num(hw_tot), clear_runs=[1])

        # Row 2: Subscription
        if len(rows) > 2:
            sub_row = rows[2]
            _set_cell_text(sub_row, 2, f"{sub_qty:02d}")
            _set_cell_text(sub_row, 3, fmt_num(sub_unit))
            _set_cell_text(sub_row, 4, fmt_num(sub_tot))

        # Row 3: Subtotal
        if len(rows) > 3:
            _set_cell_text(rows[3], 4, fmt_num(calc_res.subtotal), clear_runs=[1])

        # Row 4: VAT
        if len(rows) > 4:
            _set_cell_text(rows[4], 4, fmt_num(calc_res.vat), clear_runs=[1, 2, 3])

        # Row 5: Total
        if len(rows) > 5:
            _set_cell_text(rows[5], 4, fmt_num(calc_res.total), clear_runs=[1, 2, 3])

    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def _set_paragraph_text(p, text: str) -> None:
    runs = p.xpath("./w:r", namespaces=NS)
    if not runs:
        r = etree.SubElement(p, f"{{{W_NS}}}r")
        t = etree.SubElement(r, f"{{{W_NS}}}t")
        t.text = text
        if text.startswith(" ") or text.endswith(" "):
            t.set(f"{{{W_NS}}}space", "preserve")
        return

    t_nodes = runs[0].xpath("./w:t", namespaces=NS)
    if not t_nodes:
        t = etree.SubElement(runs[0], f"{{{W_NS}}}t")
        t.text = text
    else:
        t_nodes[0].text = text
    if text.startswith(" ") or text.endswith(" "):
        t_nodes[0].set(f"{{{W_NS}}}space", "preserve")

    for r in runs[1:]:
        for t in r.xpath("./w:t", namespaces=NS):
            t.text = ""


def update_all_reference_numbers(xml_bytes: bytes, reference_number: str) -> bytes:
    """Synchronize all dynamic reference numbers across an XML document part (Cover, Footers, Headers, etc.).

    Target ONLY paragraphs whose direct run text (w:r/w:t) contains reference number patterns.
    Do NOT target outer container paragraphs that host shapes/AlternateContent.
    Preserves font family, bold weight, color, alignment, Choice/Fallback XML, and shape geometry.
    """
    if not xml_bytes or not reference_number:
        return xml_bytes

    root = etree.fromstring(xml_bytes)
    modified = False

    all_ps = root.xpath("//w:p", namespaces=NS)
    for p in all_ps:
        # Inspect direct run text of this paragraph only (do not recurse into child shapes/drawings)
        direct_text = "".join(p.xpath("./w:r/w:t/text()", namespaces=NS)).strip()
        if not direct_text:
            continue

        # COVER DYNAMIC REFERENCE
        if (
            direct_text.startswith("CARA_")
            or direct_text.startswith("STL_")
            or direct_text.startswith("LOGI_")
            or direct_text == "CARA_4763/04/2025"
            or bool(re.match(r"^[A-Z0-9]+_\d+/\d+/\d+$", direct_text))
        ):
            _set_paragraph_text(p, reference_number)
            modified = True

        # FOOTER / PAGE DYNAMIC REFERENCE
        elif direct_text.startswith("Ref No.") or direct_text.startswith("Ref No "):
            _set_paragraph_text(p, f"Ref No. {reference_number}")
            modified = True

    if not modified:
        return xml_bytes

    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)



def generate(proposal: ProposalData, template_path: Path, output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_output = output_path.with_suffix(".tmp.docx")

    ref_num = proposal.reference_number

    with zipfile.ZipFile(template_path, "r") as zin, zipfile.ZipFile(temp_output, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/document.xml":
                data = _update_document_xml(data, proposal)
                data = update_all_reference_numbers(data, ref_num)
            elif (
                item.filename.startswith("word/footer")
                or item.filename.startswith("word/header")
                or item.filename.startswith("word/footnotes")
                or item.filename.startswith("word/endnotes")
            ):
                data = update_all_reference_numbers(data, ref_num)
            zout.writestr(item, data)

    if output_path.exists():
        output_path.unlink()
    temp_output.replace(output_path)
    return output_path

