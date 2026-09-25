from __future__ import annotations

import copy
import re
import shutil
import zipfile
from datetime import date, datetime
from pathlib import Path

from docx import Document
from docx.table import _Cell
from lxml import etree
from PIL import ImageFont

from ..calculator import calculate, line_total
from ..models import ProposalData, QuotationItem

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


def _set_paragraph_text(paragraph, text: str) -> None:
    if paragraph.runs:
        paragraph.runs[0].text = text
        for run in paragraph.runs[1:]:
            run.text = ""
    else:
        paragraph.add_run(text)


def _set_cell_text(cell: _Cell, text: str) -> None:
    p = cell.paragraphs[0]
    _set_paragraph_text(p, text)
    for p_extra in cell.paragraphs[1:]:
        _set_paragraph_text(p_extra, "")


def _find_paragraph(doc: Document, predicate):
    for paragraph in doc.paragraphs:
        if predicate(paragraph.text.strip()):
            return paragraph
    return None


def _clone_row_after(table, source_index: int, anchor_tr):
    source = table.rows[source_index]._tr
    new_tr = copy.deepcopy(source)
    anchor_tr.addnext(new_tr)
    return new_tr


def _set_xml_cell_text(tr, cell_index: int, text: str) -> None:
    cells = tr.findall(f"{{{W_NS}}}tc")
    if cell_index >= len(cells):
        raise IndexError("Table cell index out of range")
    cell = cells[cell_index]
    text_nodes = cell.findall(f".//{{{W_NS}}}t")
    if not text_nodes:
        p = cell.find(f"{{{W_NS}}}p")
        if p is None:
            p = etree.SubElement(cell, f"{{{W_NS}}}p")
        r = etree.SubElement(p, f"{{{W_NS}}}r")
        node = etree.SubElement(r, f"{{{W_NS}}}t")
        node.text = text
        return
    text_nodes[0].text = text
    for node in text_nodes[1:]:
        node.text = ""


def _get_text_width(text: str, font_size: int = 11) -> float:
    try:
        font = ImageFont.truetype("tahoma.ttf", font_size)
    except Exception:
        font = ImageFont.load_default()
    bbox = font.getbbox(text)
    return float(bbox[2] - bbox[0])


def _wrap_customer_to_width(text: str, max_width_pt: float = 155.0, font_size: int = 11) -> list[str]:
    words = text.split()
    if not words:
        return [""]
    lines: list[str] = []
    current_line: list[str] = []
    for word in words:
        test_line = " ".join(current_line + [word])
        width = _get_text_width(test_line, font_size)
        if width <= max_width_pt or not current_line:
            current_line.append(word)
        else:
            lines.append(" ".join(current_line))
            current_line = [word]
    if current_line:
        lines.append(" ".join(current_line))
    return lines


def _update_cover_xml_data(xml_bytes: bytes, proposal: ProposalData) -> bytes:
    root = etree.fromstring(xml_bytes)
    to_lines = _wrap_customer_to_width(proposal.customer.name, max_width_pt=155.0, font_size=11)
    N = len(to_lines)

    txbx_nodes = root.xpath(".//w:txbxContent", namespaces=NS)
    for txbx in txbx_nodes:
        paras = txbx.xpath("./w:p", namespaces=NS)
        if not paras:
            continue

        texts = ["".join(p.xpath(".//w:t/text()", namespaces=NS)).strip() for p in paras]
        joined = " ".join(texts)

        # Check if this is a LABELS text box
        if "Reference No:" in joined and ("Attn:" in joined or "To:" in joined):
            canonical_pPr = paras[0].find("w:pPr", namespaces=NS)
            canonical_rPr_nodes = paras[0].xpath(".//w:r/w:rPr", namespaces=NS)
            canonical_rPr = canonical_rPr_nodes[0] if canonical_rPr_nodes else None

            target_labels = ["Reference No:", "Date:", "To:"] + [""] * (N - 1) + ["Attn:", "Prepared by:"]

            p_template = copy.deepcopy(paras[0])
            for t in p_template.xpath(".//w:t", namespaces=NS):
                t.text = ""

            while len(paras) < len(target_labels):
                new_p = copy.deepcopy(p_template)
                paras[-1].addnext(new_p)
                paras.append(new_p)
            while len(paras) > len(target_labels):
                to_rem = paras.pop()
                to_rem.getparent().remove(to_rem)

            for idx, label in enumerate(target_labels):
                p = paras[idx]

                p_pPr = p.find("w:pPr", namespaces=NS)
                if p_pPr is None and canonical_pPr is not None:
                    p.insert(0, copy.deepcopy(canonical_pPr))

                r_nodes = p.xpath("./w:r", namespaces=NS)
                if not r_nodes:
                    r = etree.SubElement(p, f"{{{W_NS}}}r")
                    r_nodes = [r]
                else:
                    r = r_nodes[0]

                r_rPr = r.find("w:rPr", namespaces=NS)
                if canonical_rPr is not None:
                    if r_rPr is not None:
                        r.remove(r_rPr)
                    r.insert(0, copy.deepcopy(canonical_rPr))

                t_nodes = r.xpath("./w:t", namespaces=NS)
                if not t_nodes:
                    t = etree.SubElement(r, f"{{{W_NS}}}t")
                else:
                    t = t_nodes[0]
                t.text = label
                if label.startswith(" ") or label.endswith(" "):
                    t.set(f"{{{W_NS}}}space", "preserve")

                for extra_r in r_nodes[1:]:
                    p.remove(extra_r)

        # Check if this is a VALUES text box
        elif any("September" in t or "XHPM" in t or "2026" in t for t in texts) or any(
            re.match(r"[A-Z0-9]+_\d+/\d{2}/\d{4}", t) for t in texts
        ):
            canonical_pPr = paras[0].find("w:pPr", namespaces=NS)
            canonical_rPr_nodes = paras[0].xpath(".//w:r/w:rPr", namespaces=NS)
            canonical_rPr = canonical_rPr_nodes[0] if canonical_rPr_nodes else None

            target_values = [
                proposal.reference_no,
                proposal.proposal_date,
            ] + to_lines + [proposal.customer.contact_name, proposal.sales_person]

            p_template = copy.deepcopy(paras[0])
            for t in p_template.xpath(".//w:t", namespaces=NS):
                t.text = ""

            while len(paras) < len(target_values):
                new_p = copy.deepcopy(p_template)
                paras[-1].addnext(new_p)
                paras.append(new_p)
            while len(paras) > len(target_values):
                to_rem = paras.pop()
                to_rem.getparent().remove(to_rem)

            for idx, val in enumerate(target_values):
                p = paras[idx]

                p_pPr = p.find("w:pPr", namespaces=NS)
                if p_pPr is None and canonical_pPr is not None:
                    p.insert(0, copy.deepcopy(canonical_pPr))

                r_nodes = p.xpath("./w:r", namespaces=NS)
                if not r_nodes:
                    r = etree.SubElement(p, f"{{{W_NS}}}r")
                    r_nodes = [r]
                else:
                    r = r_nodes[0]

                r_rPr = r.find("w:rPr", namespaces=NS)
                if canonical_rPr is not None:
                    if r_rPr is not None:
                        r.remove(r_rPr)
                    r.insert(0, copy.deepcopy(canonical_rPr))

                t_nodes = r.xpath("./w:t", namespaces=NS)
                if not t_nodes:
                    t = etree.SubElement(r, f"{{{W_NS}}}t")
                else:
                    t = t_nodes[0]
                t.text = val
                if val.startswith(" ") or val.endswith(" "):
                    t.set(f"{{{W_NS}}}space", "preserve")

                for extra_r in r_nodes[1:]:
                    p.remove(extra_r)

    # Ensure both LABELS and VALUES textboxes use unified top anchoring and identical Y positions for perfect alignment
    drawings = root.xpath(".//w:drawing", namespaces=NS)
    for dr in drawings:
        texts = dr.xpath(".//w:t/text()", namespaces=NS)
        joined = " ".join([t.strip() for t in texts if t.strip()])
        if any(k in joined for k in ["Reference No:", "September", "XHPM", "2026", "TC_"]):
            anchor = dr.find(".//wp:anchor", namespaces=NS)
            if anchor is not None:
                posV = anchor.find("wp:positionV/wp:posOffset", namespaces=NS)
                if posV is not None:
                    posV.text = "8962580"

            grpSpPr = dr.find(".//wpg:grpSpPr", namespaces=NS)
            if grpSpPr is not None:
                chOff = grpSpPr.find("a:xfrm/a:chOff", namespaces=NS)
                if chOff is not None:
                    chOff.set("y", "8716")

            wsp_list = dr.xpath(".//wps:wsp", namespaces=NS)
            for wsp in wsp_list:
                bodyPr = wsp.find("wps:bodyPr", namespaces=NS)
                if bodyPr is not None:
                    bodyPr.set("anchor", "t")
                    bodyPr.set("tIns", "0")
                    bodyPr.set("bIns", "0")

                wsp_texts = wsp.xpath(".//w:t/text()", namespaces=NS)
                wsp_joined = " ".join([t.strip() for t in wsp_texts if t.strip()])
                if any(k in wsp_joined for k in ["Reference No:", "September", "XHPM", "2026", "TC_"]):
                    spPr = wsp.find("wps:spPr", namespaces=NS)
                    if spPr is not None:
                        off = spPr.find("a:xfrm/a:off", namespaces=NS)
                        if off is not None:
                            off.set("y", "8888")

    v_rects = root.xpath(".//v:rect", namespaces=NS)
    for rect in v_rects:
        texts = rect.xpath(".//w:t/text()", namespaces=NS)
        joined = " ".join([t.strip() for t in texts if t.strip()])
        if any(k in joined for k in ["Reference No:", "September", "XHPM", "2026", "TC_"]):
            style = rect.attrib.get("style", "")
            new_style = re.sub(r"top:[^;]+", "top:8888", style)
            if "v-text-anchor:bottom" in new_style:
                new_style = new_style.replace("v-text-anchor:bottom", "v-text-anchor:top")
            elif "v-text-anchor:" not in new_style:
                new_style += ";v-text-anchor:top"
            rect.set("style", new_style)

            txbx = rect.find(".//v:textbox", namespaces=NS)
            if txbx is not None:
                t_style = txbx.attrib.get("style", "")
                if "v-text-anchor:bottom" in t_style:
                    txbx.set("style", t_style.replace("v-text-anchor:bottom", "v-text-anchor:top"))

    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def _patch_textboxes(output_docx: Path, proposal: ProposalData) -> None:
    temp = output_docx.with_suffix(".tmp.docx")
    with zipfile.ZipFile(output_docx, "r") as zin, zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename.endswith(".xml") and item.filename.startswith("word/"):
                data = _update_cover_xml_data(data, proposal)
            zout.writestr(item, data)
    temp.replace(output_docx)


def _update_greeting_and_intro(doc: Document, proposal: ProposalData) -> None:
    greeting = _find_paragraph(doc, lambda text: text.lower().startswith("dear "))
    if greeting:
        _set_paragraph_text(greeting, f"Dear {proposal.customer.contact_name},")

    intro = _find_paragraph(
        doc,
        lambda text: text.lower().startswith("we are pleased to submit our best quotation"),
    )
    if intro:
        intro.text = ""
        intro.add_run("We are pleased to submit our best quotation for the Real-time Vehicle Tracking and Monitoring System to ")
        p1 = intro.add_run(f"M/S {proposal.customer.name}")
        p1.bold = True
        intro.add_run(f" for {proposal.quantity:02d} vehicles, along with the terms and conditions outlined below:")


def _update_renewal(doc: Document, proposal: ProposalData) -> None:
    if proposal.renewal.amount is None:
        return

    paragraphs = doc.paragraphs
    note_index = None
    for i, paragraph in enumerate(paragraphs):
        if paragraph.text.strip() == "NOTE:":
            note_index = i
            break

    if note_index is not None and note_index + 1 < len(paragraphs):
        text = (
            "Annual Subscription charges from Second year onwards will be "
            f"AED{proposal.renewal.amount:.2f} (plus VAT) per vehicle per year."
        )
        _set_paragraph_text(paragraphs[note_index + 1], text)


def _find_lite_items(proposal: ProposalData):
    hardware = next((item for item in proposal.items if item.product == "hardware"), None)
    subscription = next((item for item in proposal.items if item.product == "subscription"), None)
    extras = [item for item in proposal.items if item.product not in {"hardware", "subscription"}]
    return hardware, subscription, extras


def _update_subscription_description(cell: _Cell, unit_price: float) -> None:
    for p in cell.paragraphs:
        for r in p.runs:
            if "(AED" in r.text and "/month" in r.text:
                monthly = unit_price / 12
                r.text = re.sub(r"\(AED .*?/month × 12 months\)", f"(AED {monthly:.1f}/month × 12 months)", r.text)


def _update_quote_table(doc: Document, proposal: ProposalData) -> None:
    table = doc.tables[0]
    if len(table.rows) < 6:
        raise ValueError("LOCATOR Lite quotation table structure is not recognized.")

    hardware, subscription, extras = _find_lite_items(proposal)

    if hardware is None or subscription is None:
        raise ValueError("LOCATOR Lite proposal requires both HW and Subs items.")

    _set_cell_text(table.cell(1, 2), f"{hardware.quantity:02d}")
    _set_cell_text(table.cell(1, 3), f"{hardware.unit_price:.2f}")
    _set_cell_text(table.cell(1, 4), f"{line_total(hardware):,.2f}")

    _set_cell_text(table.cell(2, 2), f"{subscription.quantity:02d}")
    _set_cell_text(table.cell(2, 3), f"{subscription.unit_price:.2f}")
    _set_cell_text(table.cell(2, 4), f"{line_total(subscription):,.2f}")
    _update_subscription_description(table.cell(2, 1), subscription.unit_price)

    while len(table.rows) > 6:
        tr = table.rows[3]._tr
        tr.getparent().remove(tr)

    anchor_tr = table.rows[2]._tr
    for item in extras:
        row_tr = _clone_row_after(table, 1, anchor_tr)
        _set_xml_cell_text(row_tr, 1, item.description or item.product)
        _set_xml_cell_text(row_tr, 2, f"{item.quantity:02d}")
        _set_xml_cell_text(row_tr, 3, f"{item.unit_price:.2f}")

        if item.optional and not item.included:
            total_display = "Optional"
        elif item.item_type == "discount":
            total_display = f"-{abs(line_total(item)):,.2f}"
        else:
            total_display = f"{line_total(item):,.2f}"
        _set_xml_cell_text(row_tr, 4, total_display)
        anchor_tr = row_tr

    for idx in range(1, len(table.rows) - 3):
        _set_cell_text(table.cell(idx, 0), str(idx))

    result = calculate(proposal.items)
    subtotal_row = len(table.rows) - 3
    vat_row = len(table.rows) - 2
    total_row = len(table.rows) - 1

    _set_cell_text(table.cell(subtotal_row, 4), f"{result.subtotal:,.2f}")
    _set_cell_text(table.cell(vat_row, 4), f"{result.vat:,.2f}")
    _set_cell_text(table.cell(total_row, 4), f"{result.total:,.2f}")


def _enforce_tahoma_font(doc: Document) -> None:
    for style in doc.styles:
        if hasattr(style, "font") and style.font:
            style.font.name = "Tahoma"

    for rFonts in doc._element.xpath(".//w:rFonts"):
        for attr in ["ascii", "hAnsi", "cs", "eastAsia"]:
            key = f"{{{W_NS}}}{attr}"
            if key in rFonts.attrib and rFonts.attrib[key] != "Wingdings":
                rFonts.attrib[key] = "Tahoma"


def generate(proposal: ProposalData, template_path: Path, output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(template_path, output_path)

    doc = Document(output_path)
    if not proposal.proposal_date:
        now = date.today()
        proposal.proposal_date = f"{now.day} {now.strftime('%B')} {now.year}"

    _update_greeting_and_intro(doc, proposal)
    _update_quote_table(doc, proposal)
    _update_renewal(doc, proposal)
    _enforce_tahoma_font(doc)
    doc.save(output_path)

    _patch_textboxes(output_path, proposal)
    return output_path
