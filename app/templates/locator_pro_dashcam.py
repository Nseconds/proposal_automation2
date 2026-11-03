from __future__ import annotations

import copy
from datetime import date
from pathlib import Path
import re
import zipfile
from lxml import etree

from ..calculator import calculate, line_total
from ..formatter import format_money, format_monthly_subscription
from ..models import ProposalData, QuotationItem
from ..note_filter import format_renewal_note_text, render_combined_note_section
from ..section_isolation import enforce_section_isolation

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {
    "w": W_NS,
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "v": "urn:schemas-microsoft-com:vml",
    "wps": "http://schemas.microsoft.com/office/word/2010/wordprocessingShape",
    "wpg": "http://schemas.microsoft.com/office/word/2010/wordprocessingGroup",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
}


def _set_cell_text(
    tr,
    col_idx: int,
    text: str,
    clear_all_extra: bool = True,
    bold: bool | None = None,
    font_name: str = "Tahoma",
) -> None:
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
        target_r = r
    else:
        target_r = runs[0]
        t_nodes = target_r.xpath("./w:t", namespaces=NS)
        if not t_nodes:
            t = etree.SubElement(target_r, f"{{{W_NS}}}t")
            t.text = text
        else:
            t_nodes[0].text = text
        if text.startswith(" ") or text.endswith(" "):
            t_nodes[0].set(f"{{{W_NS}}}space", "preserve")

    rPr_list = target_r.xpath("./w:rPr", namespaces=NS)
    if not rPr_list:
        rPr = etree.SubElement(target_r, f"{{{W_NS}}}rPr")
    else:
        rPr = rPr_list[0]

    # Ensure font
    rf_list = rPr.xpath("./w:rFonts", namespaces=NS)
    if not rf_list:
        rf = etree.SubElement(rPr, f"{{{W_NS}}}rFonts")
    else:
        rf = rf_list[0]
    rf.set(f"{{{W_NS}}}ascii", font_name)
    rf.set(f"{{{W_NS}}}hAnsi", font_name)
    rf.set(f"{{{W_NS}}}cs", font_name)

    sz_list = rPr.xpath("./w:sz", namespaces=NS)
    if not sz_list:
        sz = etree.SubElement(rPr, f"{{{W_NS}}}sz")
    else:
        sz = sz_list[0]
    sz.set(f"{{{W_NS}}}val", "21")

    szCs_list = rPr.xpath("./w:szCs", namespaces=NS)
    if not szCs_list:
        szCs = etree.SubElement(rPr, f"{{{W_NS}}}szCs")
    else:
        szCs = szCs_list[0]
    szCs.set(f"{{{W_NS}}}val", "21")

    if bold is not None:
        if bold:
            if not rPr.xpath("./w:b", namespaces=NS):
                etree.SubElement(rPr, f"{{{W_NS}}}b")
            if not rPr.xpath("./w:bCs", namespaces=NS):
                etree.SubElement(rPr, f"{{{W_NS}}}bCs")
        else:
            for b in rPr.xpath("./w:b", namespaces=NS):
                rPr.remove(b)
            for bCs in rPr.xpath("./w:bCs", namespaces=NS):
                rPr.remove(bCs)

    if clear_all_extra:
        for br in target_r.xpath("./w:br", namespaces=NS):
            target_r.remove(br)
        for r in runs[1:]:
            p.remove(r)
        for extra_p in ps[1:]:
            tc.remove(extra_p)


def _set_dynamic_row_white_background(tr) -> None:
    tcs = tr.xpath("./w:tc", namespaces=NS)
    for tc in tcs:
        tcPr_list = tc.xpath("./w:tcPr", namespaces=NS)
        if tcPr_list:
            tcPr = tcPr_list[0]
        else:
            tcPr = etree.Element(f"{{{W_NS}}}tcPr")
            tc.insert(0, tcPr)

        shds = tcPr.xpath("./w:shd", namespaces=NS)
        if shds:
            for shd in shds:
                shd.set(f"{{{W_NS}}}val", "clear")
                shd.set(f"{{{W_NS}}}color", "auto")
                shd.set(f"{{{W_NS}}}fill", "FFFFFF")
        else:
            shd = etree.SubElement(tcPr, f"{{{W_NS}}}shd")
            shd.set(f"{{{W_NS}}}val", "clear")
            shd.set(f"{{{W_NS}}}color", "auto")
            shd.set(f"{{{W_NS}}}fill", "FFFFFF")


def _format_customer_name_paragraph(p, customer_name: str) -> int:
    runs = p.xpath("./w:r", namespaces=NS)
    if not runs:
        r = etree.SubElement(p, f"{{{W_NS}}}r")
    else:
        r = runs[0]

    r.clear()
    rpr = etree.SubElement(r, f"{{{W_NS}}}rPr")
    rf = etree.SubElement(rpr, f"{{{W_NS}}}rFonts")
    rf.set(f"{{{W_NS}}}ascii", "Open Sans")
    rf.set(f"{{{W_NS}}}hAnsi", "Open Sans")
    rf.set(f"{{{W_NS}}}cs", "Open Sans")
    etree.SubElement(rpr, f"{{{W_NS}}}b")
    etree.SubElement(rpr, f"{{{W_NS}}}color").set(f"{{{W_NS}}}val", "FFFFFF")

    words = customer_name.split()
    lines = []
    current_line = []
    current_len = 0

    for word in words:
        if len(word) > 20:
            if current_line:
                lines.append(" ".join(current_line))
                current_line = []
                current_len = 0
            for i in range(0, len(word), 20):
                lines.append(word[i : i + 20])
        elif current_len + len(word) + (1 if current_line else 0) <= 20:
            current_line.append(word)
            current_len += len(word) + (1 if len(current_line) > 1 else 0)
        else:
            lines.append(" ".join(current_line))
            current_line = [word]
            current_len = len(word)
    if current_line:
        lines.append(" ".join(current_line))

    if not lines:
        lines = [customer_name]

    for line_idx, line_text in enumerate(lines):
        if line_idx > 0:
            etree.SubElement(r, f"{{{W_NS}}}br")
        t = etree.SubElement(r, f"{{{W_NS}}}t")
        t.text = line_text
        if line_text.startswith(" ") or line_text.endswith(" "):
            t.set(f"{{{W_NS}}}space", "preserve")

    if len(runs) > 1:
        for extra_r in runs[1:]:
            for t in extra_r.xpath("./w:t", namespaces=NS):
                t.text = ""

    return len(lines)


def _set_cover_field(p, text: str) -> None:
    runs = p.xpath("./w:r", namespaces=NS)
    if not runs:
        r = etree.SubElement(p, f"{{{W_NS}}}r")
    else:
        r = runs[0]
    r.clear()
    rpr = etree.SubElement(r, f"{{{W_NS}}}rPr")
    rf = etree.SubElement(rpr, f"{{{W_NS}}}rFonts")
    rf.set(f"{{{W_NS}}}ascii", "Open Sans")
    rf.set(f"{{{W_NS}}}hAnsi", "Open Sans")
    rf.set(f"{{{W_NS}}}cs", "Open Sans")
    etree.SubElement(rpr, f"{{{W_NS}}}b")
    etree.SubElement(rpr, f"{{{W_NS}}}color").set(f"{{{W_NS}}}val", "FFFFFF")
    t = etree.SubElement(r, f"{{{W_NS}}}t")
    t.text = text
    if text.startswith(" ") or text.endswith(" "):
        t.set(f"{{{W_NS}}}space", "preserve")
    for r_extra in runs[1:]:
        p.remove(r_extra)


def _sync_to_label_paragraph(p, n_lines: int) -> None:
    runs = p.xpath("./w:r", namespaces=NS)
    if not runs:
        return
    r = runs[0]
    for br in r.xpath("./w:br", namespaces=NS):
        r.remove(br)
    t_nodes = r.xpath("./w:t", namespaces=NS)
    if t_nodes:
        t_nodes[0].text = "To:"
    if n_lines > 1:
        for _ in range(n_lines - 1):
            etree.SubElement(r, f"{{{W_NS}}}br")


def _update_document_xml(xml_bytes: bytes, proposal: ProposalData) -> bytes:
    root = etree.fromstring(xml_bytes)

    hardware = next((item for item in proposal.items if item.product == "hardware"), None)
    subscription = next((item for item in proposal.items if item.product == "subscription"), None)
    calc_res = calculate(proposal.items)

    hw_qty = hardware.quantity if hardware else proposal.quantity
    hw_unit = hardware.unit_price if hardware else 0.0
    hw_tot = line_total(hardware) if hardware else 0.0

    sub_qty = subscription.quantity if subscription else proposal.quantity
    sub_unit = subscription.unit_price if subscription else 0.0
    sub_tot = line_total(subscription) if subscription else 0.0

    p_date = proposal.proposal_date
    if not p_date:
        now = date.today()
        p_date = f"{now.day} {now.strftime('%B')} {now.year}"

    norm_customer_name = proposal.display_customer_name
    norm_contact_name = proposal.display_contact_name
    norm_sales_person = proposal.display_sales_person

    # 1. COVER PAGE DYNAMIC FIELDS
    p1_nodes = root.xpath("//w:body/w:p[1]", namespaces=NS)
    if p1_nodes:
        p1 = p1_nodes[0]
        # Adjust DrawingML bodyPr insets and vertical anchoring on cover page (p1) to prevent vertical clipping
        for b in p1.xpath('.//*[local-name()="bodyPr"]'):
            b.set("tIns", "0")
            b.set("bIns", "0")
            b.set("anchor", "t")

        for r in p1.xpath(".//v:rect", namespaces=NS):
            style = r.get("style", "")
            if "v-text-anchor:bottom" in style:
                r.set("style", style.replace("v-text-anchor:bottom", "v-text-anchor:top"))

    # Calculate line wrapping for customer name
    words = norm_customer_name.split()
    lines = []
    current_line = []
    current_len = 0
    for word in words:
        if len(word) > 20:
            if current_line:
                lines.append(" ".join(current_line))
                current_line = []
                current_len = 0
            for i in range(0, len(word), 20):
                lines.append(word[i : i + 20])
        elif current_len + len(word) + (1 if current_line else 0) <= 20:
            current_line.append(word)
            current_len += len(word) + (1 if len(current_line) > 1 else 0)
        else:
            lines.append(" ".join(current_line))
            current_line = [word]
            current_len = len(word)
    if current_line:
        lines.append(" ".join(current_line))
    n_lines = max(1, len(lines))

    # Update cover metadata fields in textboxes inside p1

    # Second pass: update cover metadata fields in textboxes
    if p1_nodes:
        p1 = p1_nodes[0]
        for ac in p1.xpath(".//mc:AlternateContent", namespaces=NS):
            for branch in [ac.xpath("./mc:Choice", namespaces=NS), ac.xpath("./mc:Fallback", namespaces=NS)]:
                if not branch:
                    continue
                b = branch[0]
                for txbx in b.xpath(".//*[local-name()='txbxContent']", namespaces=NS):
                    b_ps = txbx.xpath(".//w:p", namespaces=NS)
                    b_texts = ["".join(p.xpath(".//w:t/text()", namespaces=NS)).strip() for p in b_ps]

                    # Labels text box: sync "To:" label line breaks
                    if any("To:" in t for t in b_texts) and any("Reference No:" in t for t in b_texts):
                        for p in b_ps:
                            t = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
                            if t == "To:":
                                _sync_to_label_paragraph(p, n_lines)
                            elif "Prepared by" in t:
                                _set_cover_field(p, "Prepared by:")

                    # Values text box: Reference No, Date, Customer Name, Contact Name, Sales Person
                    is_values_box = any(
                        "WL_" in t
                        or "LOGI_" in t
                        or "WHITES LAUNDRY" in t
                        or "Iraq Abdulkareem" in t
                        or "Ajmal Roshan" in t
                        for t in b_texts
                        if t
                    )
                    if is_values_box and len(b_ps) >= 5:
                        _set_cover_field(b_ps[0], proposal.reference_no)
                        _set_cover_field(b_ps[1], p_date)
                        _format_customer_name_paragraph(b_ps[2], norm_customer_name)
                        _set_cover_field(b_ps[3], norm_contact_name or norm_customer_name)
                        _set_cover_field(b_ps[4], norm_sales_person or "Ajmal Roshan")

    # 2. SALUTATION & QUOTATION INTRO PARAGRAPH
    for p in root.xpath("//w:p", namespaces=NS):
        p_text = "".join(p.xpath(".//text()")).strip()
        if p_text.startswith("Dear ") and ("Iraq" in p_text or "Abdulkareem" in p_text or "Aman" in p_text or "Customer" in p_text):
            pPr = p.xpath("./w:pPr", namespaces=NS)
            if not pPr:
                pPr_elem = etree.Element(f"{{{W_NS}}}pPr")
                p.insert(0, pPr_elem)
            else:
                pPr_elem = pPr[0]
            sp_nodes = pPr_elem.xpath("./w:spacing", namespaces=NS)
            if not sp_nodes:
                sp_elem = etree.Element(f"{{{W_NS}}}spacing")
                pPr_elem.append(sp_elem)
            else:
                sp_elem = sp_nodes[0]
            sp_elem.set(f"{{{W_NS}}}before", "1200")
            sp_elem.set(f"{{{W_NS}}}after", "240")

            runs = p.xpath("./w:r", namespaces=NS)
            salutation = f"Dear {norm_contact_name or norm_customer_name},"
            if runs:
                t_nodes = runs[0].xpath("./w:t", namespaces=NS)
                if t_nodes:
                    t_nodes[0].text = salutation
                for r in runs[1:]:
                    for t in r.xpath("./w:t", namespaces=NS):
                        t.text = ""

        elif "We are pleased to submit our best quotation" in p_text:
            pPr = p.xpath("./w:pPr", namespaces=NS)
            if not pPr:
                pPr_elem = etree.Element(f"{{{W_NS}}}pPr")
                p.insert(0, pPr_elem)
            else:
                pPr_elem = pPr[0]
            sp_nodes = pPr_elem.xpath("./w:spacing", namespaces=NS)
            if not sp_nodes:
                sp_elem = etree.Element(f"{{{W_NS}}}spacing")
                pPr_elem.append(sp_elem)
            else:
                sp_elem = sp_nodes[0]
            sp_elem.set(f"{{{W_NS}}}before", "120")
            sp_elem.set(f"{{{W_NS}}}after", "240")

            runs = p.xpath("./w:r", namespaces=NS)
            for r in runs:
                t_nodes = r.xpath("./w:t", namespaces=NS)
                for t in t_nodes:
                    text_val = t.text or ""
                    if "WHITES LAUNDRY" in text_val:
                        t.text = proposal.customer.name
                    elif re.search(r"for\s+\d+", text_val):
                        t.text = f" for {proposal.quantity}"
                    elif "vehicle" in text_val:
                        v_word = " vehicle" if proposal.quantity == 1 else " vehicles"
                        if "along with the terms" in text_val:
                            t.text = f"{v_word}, along with the terms and conditions outlined below:"
                        else:
                            t.text = v_word

    # 3. QUOTATION TABLE (TABLE 1)
    tables = root.xpath("//w:tbl", namespaces=NS)
    if tables:
        q_tbl = tables[0]
        rows = q_tbl.xpath("./w:tr", namespaces=NS)
        if len(rows) >= 6:
            # Row 2: Hardware
            _set_cell_text(rows[1], 2, f"{hw_qty:02d}" if hw_qty < 10 else f"{hw_qty}")
            _set_cell_text(rows[1], 3, format_money(hw_unit))
            _set_cell_text(rows[1], 4, format_money(hw_tot))

            # Row 3: Subscription
            _set_cell_text(rows[2], 2, f"{sub_qty:02d}" if sub_qty < 10 else f"{sub_qty}")
            _set_cell_text(rows[2], 3, format_money(sub_unit))
            _set_cell_text(rows[2], 4, format_money(sub_tot))

            # Extra items in quotation (Dashcam, Data Card, Cloud, Installation, etc.)
            extra_items = [i for i in proposal.items if i.product not in {"hardware", "subscription"}]

            # Determine placeholder rows from master:
            # In our master, rows between row index 2 (subscription) and the subtotal row (index -3)
            # are placeholder rows (e.g. dashcam, data card, cloud, installation).
            subtotal_idx = None
            for idx, r in enumerate(rows):
                r_text = "".join(r.xpath(".//text()")).strip()
                if "Subtotal" in r_text:
                    subtotal_idx = idx
                    break

            if subtotal_idx is not None and subtotal_idx > 3:
                # Remove old template placeholder rows
                for r in rows[3:subtotal_idx]:
                    q_tbl.remove(r)
                rows = q_tbl.xpath("./w:tr", namespaces=NS)

            # Insert dynamic extra items
            if extra_items:
                insertion_point = rows[2]
                for item_idx, item in enumerate(extra_items, 1):
                    new_row = copy.deepcopy(rows[2])
                    _set_dynamic_row_white_background(new_row)

                    prod_l = (item.product or "").lower()
                    if "dashcam" in prod_l:
                        target_h = "1200"
                    elif "cloud" in prod_l:
                        target_h = "500"
                    else:
                        target_h = "360"

                    trPr = new_row.xpath("./w:trPr", namespaces=NS)
                    if trPr:
                        for trH in trPr[0].xpath("./w:trHeight", namespaces=NS):
                            trH.set(f"{{{W_NS}}}val", target_h)

                    item_qty = item.quantity
                    item_unit = item.unit_price
                    is_discount = item.item_type == "discount" or item.product == "special_discount"
                    item_tot = abs(line_total(item)) if is_discount else line_total(item)

                    _set_cell_text(new_row, 0, str(2 + item_idx))
                    desc_text = item.description or item.product.replace("_", " ").title()
                    if is_discount:
                        if not desc_text.startswith("(-)"):
                            desc_text = f"(-) {desc_text}"
                    _set_cell_text(new_row, 1, desc_text, bold=is_discount)
                    _set_cell_text(new_row, 2, f"{item_qty:02d}" if item_qty < 10 else f"{item_qty}")
                    _set_cell_text(new_row, 3, format_money(item_unit))
                    _set_cell_text(new_row, 4, format_money(item_tot))

                    insertion_point.addnext(new_row)
                    insertion_point = new_row

                rows = q_tbl.xpath("./w:tr", namespaces=NS)

            # Subtotal, VAT 5%, Total with VAT
            _set_cell_text(rows[-3], 4, format_money(calc_res.subtotal))
            _set_cell_text(rows[-2], 4, format_money(calc_res.vat))
            _set_cell_text(rows[-1], 4, format_money(calc_res.total))

    # 4. NOTES PAGE (PAGE 3) DYNAMIC FIELDS
    # Locate NOTE: paragraph and Dashcam Note block
    has_dashcam = any(i.product == "dashcam" or "dashcam" in (i.product or "").lower() for i in proposal.items)
    cloud_item = next((i for i in proposal.items if i.product == "cloud_subscription" or "cloud" in (i.product or "").lower()), None)
    cloud_cost = f"{cloud_item.unit_price:.0f}" if cloud_item else "150"

    body = root.xpath("//w:body", namespaces=NS)[0]
    all_body_ps = list(body.xpath("./w:p", namespaces=NS))

    note_head_p = None
    note_a_p = None
    dashcam_head_p = None
    dashcam_ps = []

    in_dashcam_block = False
    for p in all_body_ps:
        t = "".join(p.xpath(".//text()")).strip()
        if t == "NOTE:":
            note_head_p = p
        elif note_head_p is not None and note_a_p is None:
            note_a_p = p
        elif t == "NOTE FOR DASHCAM:":
            dashcam_head_p = p
            in_dashcam_block = True
            dashcam_ps.append(p)
        elif in_dashcam_block:
            if "Software Specifications" in t or t.startswith("Software"):
                in_dashcam_block = False
            else:
                dashcam_ps.append(p)

    # Render renewal note and customer notes on note_head_p
    if note_head_p is not None:
        customer_notes = proposal.customer_facing_notes
        renewal_text = format_renewal_note_text(proposal, default_amount="350.00", template_type="locator")
        render_combined_note_section(note_head_p, renewal_text, customer_notes, w_ns=W_NS, ns=NS)

        # Insert a spacer paragraph with pageBreakBefore to cleanly transition to Page 3
        # and provide vertical breathing room below the curved header artwork
        p_spacer = etree.Element(f"{{{W_NS}}}p")
        pPr_sp = etree.SubElement(p_spacer, f"{{{W_NS}}}pPr")
        etree.SubElement(pPr_sp, f"{{{W_NS}}}pageBreakBefore")
        sp_el = etree.SubElement(pPr_sp, f"{{{W_NS}}}spacing")
        sp_el.set(f"{{{W_NS}}}after", "1800")
        note_head_p.addprevious(p_spacer)

        # Remove pageBreakBefore from note_head_p so it flows smoothly after the spacer
        pPr_nh = note_head_p.xpath("./w:pPr", namespaces=NS)
        if pPr_nh:
            for pbb in pPr_nh[0].xpath("./w:pageBreakBefore", namespaces=NS):
                pPr_nh[0].remove(pbb)

        if note_a_p is not None and note_a_p.getparent() == body:
            body.remove(note_a_p)

    # Handle NOTE FOR DASHCAM:
    if not has_dashcam:
        # If no dashcam is quoted, remove the dashcam note block entirely
        for p in dashcam_ps:
            if p.getparent() == body:
                body.remove(p)
    else:
        # Update dashcam note text if needed (e.g. streaming charges)
        for p in dashcam_ps:
            t = "".join(p.xpath(".//text()")).strip()
            if "Online streaming the platform charges will apply" in t:
                runs = p.xpath("./w:r", namespaces=NS)
                if runs:
                    t_nodes = runs[0].xpath("./w:t", namespaces=NS)
                    if t_nodes:
                        t_nodes[0].text = f"Online streaming the platform charges will apply. As mentioned over {cloud_cost} AED per year (Annually)"
                    for extra_r in runs[1:]:
                        for ex_t in extra_r.xpath("./w:t", namespaces=NS):
                            ex_t.text = ""

    return etree.tostring(root, encoding="utf-8", xml_declaration=True)


def _set_paragraph_text(p, text: str) -> None:
    runs = p.xpath("./w:r", namespaces=NS)
    if not runs:
        r = etree.SubElement(p, f"{{{W_NS}}}r")
        t = etree.SubElement(r, f"{{{W_NS}}}t")
        t.text = text
        return

    t_run = runs[0]
    t_nodes = t_run.xpath("./w:t", namespaces=NS)
    if not t_nodes:
        t = etree.SubElement(t_run, f"{{{W_NS}}}t")
        t.text = text
    else:
        t_nodes[0].text = text

    for r in runs:
        if r != t_run:
            for t in r.xpath("./w:t", namespaces=NS):
                t.text = ""


def update_all_reference_numbers(xml_bytes: bytes, reference_number: str) -> bytes:
    """Synchronize all dynamic reference numbers across XML parts (Footers, Headers, etc.)."""
    if not xml_bytes or not reference_number:
        return xml_bytes

    root = etree.fromstring(xml_bytes)
    modified = False

    all_ps = root.xpath("//w:p", namespaces=NS)
    for p in all_ps:
        direct_text = "".join(p.xpath("./w:r/w:t/text()", namespaces=NS)).strip()
        if not direct_text:
            continue

        if (
            direct_text.startswith("WL_")
            or direct_text.startswith("CARA_")
            or direct_text.startswith("STL_")
            or direct_text.startswith("LOGI_")
            or direct_text.startswith("IMEF_")
            or bool(re.match(r"^[A-Z0-9]+_\d+/\d+/\d+$", direct_text))
        ):
            _set_paragraph_text(p, reference_number)
            modified = True

        elif (
            direct_text.startswith("Ref No.")
            or direct_text.startswith("Ref No ")
            or direct_text.startswith("Ref No:")
            or direct_text.startswith("Ref:")
        ):
            _set_paragraph_text(p, reference_number)
            modified = True

    if not modified:
        return xml_bytes

    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def generate(proposal: ProposalData, template_path: Path, output_path: Path) -> Path:
    """Generate a LOCATOR Pro + DASHCAM proposal DOCX from the approved master template."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_output = output_path.with_suffix(".tmp.docx")

    ref_num = proposal.reference_no

    with zipfile.ZipFile(template_path, "r") as z_in:
        with zipfile.ZipFile(temp_output, "w", zipfile.ZIP_DEFLATED) as z_out:
            for item in z_in.infolist():
                data = z_in.read(item.filename)
                if item.filename == "word/document.xml":
                    data = _update_document_xml(data, proposal)
                    data = update_all_reference_numbers(data, ref_num)
                    data = enforce_section_isolation(data, template_key="LOCATOR Pro + DASHCAM")
                elif (
                    item.filename.startswith("word/footer")
                    or item.filename.startswith("word/header")
                    or item.filename.startswith("word/footnotes")
                    or item.filename.startswith("word/endnotes")
                ):
                    data = update_all_reference_numbers(data, ref_num)
                z_out.writestr(item, data)

    if output_path.exists():
        output_path.unlink()
    temp_output.replace(output_path)
    return output_path
