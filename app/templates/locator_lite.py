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

from ..calculator import calculate, line_total
from ..models import ProposalData, QuotationItem

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}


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


def _wrap_customer(name: str) -> tuple[str, str]:
    words = name.split()
    if len(name) <= 31:
        return name, ""
    best = min(
        range(1, len(words)),
        key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))),
    )
    return " ".join(words[:best]), " ".join(words[best:])


def _replace_paragraph_text_in_xml(xml_data: bytes, expected: str, new_text: str) -> bytes:
    root = etree.fromstring(xml_data)
    changed = False
    for p in root.xpath(".//w:p", namespaces=NS):
        texts = p.xpath(".//w:t/text()", namespaces=NS)
        full = "".join(texts)
        if full.strip() == expected.strip():
            nodes = p.xpath(".//w:t", namespaces=NS)
            if nodes:
                nodes[0].text = new_text
                for node in nodes[1:]:
                    node.text = ""
                changed = True
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True) if changed else xml_data


def _replace_date_result(xml_data: bytes, new_date: str) -> bytes:
    root = etree.fromstring(xml_data)
    changed = False
    for node in root.xpath(".//w:t", namespaces=NS):
        text = node.text or ""
        if re.fullmatch(r"\d{1,2} [A-Za-z]+ \d{4}", text.strip()):
            node.text = new_date
            changed = True
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True) if changed else xml_data


def _patch_textboxes(output_docx: Path, proposal: ProposalData) -> None:
    temp = output_docx.with_suffix(".tmp.docx")
    with zipfile.ZipFile(output_docx, "r") as zin, zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as zout:
        first, second = _wrap_customer(proposal.customer.name)
        old_values = {
            "XTRA HYGIENIC PAPER": first,
            "MANUFACTURING": second,
            "Mr.Moby": proposal.customer.contact_name,
            "Ajmal Roshan": proposal.sales_person,
        }
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename.endswith(".xml") and item.filename.startswith("word/"):
                for old, new in old_values.items():
                    data = _replace_paragraph_text_in_xml(data, old, new)
                data = _replace_date_result(data, proposal.proposal_date)
                # Reference appears in split runs inside text boxes.
                root = etree.fromstring(data)
                for p in root.xpath(".//w:p", namespaces=NS):
                    full = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
                    if re.fullmatch(r"[A-Z0-9]+_\d+/\d{2}/\d{4}", full):
                        nodes = p.xpath(".//w:t", namespaces=NS)
                        if nodes:
                            nodes[0].text = proposal.reference_no
                            for node in nodes[1:]:
                                node.text = ""
                        data = etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)
                        break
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
        # Keep M/S <Customer Name> bold to match reference PDF
        intro.text = ""
        p0 = intro.add_run("We are pleased to submit our best quotation for the Real-time Vehicle Tracking and Monitoring System to ")
        p1 = intro.add_run(f"M/S {proposal.customer.name}")
        p1.bold = True
        p2 = intro.add_run(f" for {proposal.quantity:02d} vehicles, along with the terms and conditions outlined below:")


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

    # Remove previous generated extra rows if this template has any.
    while len(table.rows) > 6:
        tr = table.rows[3]._tr
        tr.getparent().remove(tr)

    # Insert extra rows immediately before subtotal row (index 3).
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

    # Re-label serial numbers for all non-summary rows.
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
    """Ensure all font references in the document use Tahoma so PDF rendering matches canonical reference layout."""
    for style in doc.styles:
        if hasattr(style, 'font') and style.font:
            style.font.name = 'Tahoma'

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
