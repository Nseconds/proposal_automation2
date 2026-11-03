from __future__ import annotations

from datetime import date
from pathlib import Path
import re
import zipfile
from lxml import etree

from ..calculator import calculate, line_total
from ..formatter import format_money, format_monthly_subscription, normalize_person_name, normalize_company_name
from ..models import ProposalData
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
    clear_runs: list[int] | None = None,
    clear_all_extra: bool = False,
    bold: bool | None = None,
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

    if bold is not None:
        rPr_list = target_r.xpath("./w:rPr", namespaces=NS)
        if not rPr_list:
            rPr = etree.SubElement(target_r, f"{{{W_NS}}}rPr")
        else:
            rPr = rPr_list[0]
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
        for r in runs[1:]:
            for t in r.xpath("./w:t", namespaces=NS):
                t.text = ""
        for extra_p in ps[1:]:
            for t in extra_p.xpath(".//w:t", namespaces=NS):
                t.text = ""
    elif clear_runs:
        for idx in clear_runs:
            if idx < len(runs):
                for t in runs[idx].xpath("./w:t", namespaces=NS):
                    t.text = ""


def _set_dynamic_row_white_background(tr) -> None:
    """Set cell shading background to solid white (#FFFFFF) ONLY for cells of a newly created dynamic row.

    Preserves borders, fonts, alignment, cell margins, widths, and all other XML cell formatting.
    """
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
                lines.append(word[i:i+20])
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

    # Print required debug output: PROPOSAL DATA BEFORE DOCUMENT EDITING
    print("===== PROPOSAL DATA BEFORE DOCUMENT EDITING =====")
    print(f"REFERENCE_NUMBER: {repr(proposal.reference_number)}")
    print(f"CUSTOMER_NAME:    {repr(proposal.customer_name)}")
    print(f"CONTACT_NAME:     {repr(proposal.contact_name)}")
    print(f"SALES_PERSON / PREPARED_BY: {repr(proposal.sales_person)}")
    print(f"DATE:             {repr(p_date)}")
    print("==================================================")

    # Adjust DrawingML bodyPr insets and vertical anchoring to prevent vertical clipping
    for b in root.xpath('//*[local-name()="bodyPr"]'):
        b.set("tIns", "0")
        b.set("bIns", "0")
        b.set("anchor", "t")

    # Adjust VML shape heights and text-anchor
    for shape in root.xpath('//*[local-name()="shape"]'):
        style = shape.get("style", "")
        if "height:" in style:
            style_new = (
                style.replace("height:123pt", "height:180pt")
                .replace("height:130.25pt", "height:180pt")
                .replace("height:112.8pt", "height:180pt")
                .replace("v-text-anchor:bottom", "v-text-anchor:top")
            )
            shape.set("style", style_new)

    # Adjust DrawingML ext cy height capacity
    for wsp in root.xpath('//*[local-name()="wsp"]'):
        for ext in wsp.xpath('.//*[local-name()="ext"]'):
            if ext.get("cy") in ["6332", "6336"]:
                ext.set("cy", "9500")

    norm_customer_name = proposal.display_customer_name
    norm_contact_name = proposal.display_contact_name
    norm_sales_person = proposal.display_sales_person

    xml_to_text = ""
    xml_attn_text = ""
    xml_prepared_text = ""

    all_ps = root.xpath("//w:p", namespaces=NS)

    # First pass: format customer name and record line count
    n_lines = 1
    for p in all_ps:
        text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
        if text == "CARA JEWELLERS FZC":
            n_lines = _format_customer_name_paragraph(p, norm_customer_name)
            xml_to_text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()

    # Second pass: update remaining paragraphs
    for p_idx, p in enumerate(all_ps):
        text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()

        # COVER: Label box "To:" sync
        if text == "To:":
            _sync_to_label_paragraph(p, n_lines)

        # COVER: Reference Number (Choice P#046 & Fallback P#063)
        elif text.startswith("CARA_4763"):
            set_run_text(p, 0, proposal.reference_no)
            clear_run_text(p, 1)
            clear_run_text(p, 2)
            clear_run_text(p, 3)

        # COVER: Date (Choice P#047 & Fallback P#064)
        elif text == "25 September 2026" or (text.endswith("September 2026") and len(text) < 30):
            set_run_text(p, 3, p_date)

        # COVER: Contact Name (Choice P#049 & Fallback P#066)
        elif text.startswith("Mr. Amrish"):
            _set_paragraph_text(p, norm_contact_name)
            xml_attn_text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()

        # COVER: Prepared By (Choice P#050 & Fallback P#067)
        elif text == "Ajmal Roshan" and p_idx in (50, 67):
            _set_paragraph_text(p, norm_sales_person)
            xml_prepared_text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()

        # PAGE 2: Greeting (P#087)
        elif text.startswith("Dear Mr. Amrish,") or (text.startswith("Dear ") and text.endswith(",")):
            set_run_text(p, 0, f"Dear {norm_contact_name or proposal.customer.contact_name},")
            runs = p.xpath("./w:r", namespaces=NS)
            if runs:
                rPr = runs[0].xpath("./w:rPr", namespaces=NS)
                if rPr:
                    for clr in rPr[0].xpath("./w:color", namespaces=NS):
                        clr.set(f"{{{W_NS}}}val", "000000")

        # PAGE 2: Intro (P#088)
        elif "We are pleased to submit our best quotation" in text:
            set_run_text(p, 1, f"M/S {proposal.customer.name}")
            runs = p.xpath("./w:r", namespaces=NS)
            if len(runs) > 2:
                t_nodes = runs[2].xpath("./w:t", namespaces=NS)
                if t_nodes and t_nodes[0].text:
                    qty_str = f"{proposal.quantity:02d}" if proposal.quantity < 10 else f"{proposal.quantity}"
                    t_nodes[0].text = re.sub(r"\d+ vehicles?", f"{qty_str} vehicles", t_nodes[0].text)

        # PAGE 2/3: Renewal Note / NOTE Section (P#119)
        elif "Annual Subscription charges from Second year onwards" in text or text.startswith("NOTE:"):
            pPr = p.xpath("./w:pPr", namespaces=NS)
            if not pPr:
                pPr_elem = etree.Element(f"{{{W_NS}}}pPr")
                p.insert(0, pPr_elem)
            else:
                pPr_elem = pPr[0]

            for ind in pPr_elem.xpath("./w:ind", namespaces=NS):
                pPr_elem.remove(ind)
            for jc in pPr_elem.xpath("./w:jc", namespaces=NS):
                pPr_elem.remove(jc)
            jc = etree.SubElement(pPr_elem, f"{{{W_NS}}}jc")
            jc.set(f"{{{W_NS}}}val", "left")

            if not pPr_elem.xpath("./w:keepLines", namespaces=NS):
                etree.SubElement(pPr_elem, f"{{{W_NS}}}keepLines")

            has_dashcam = any(item.product == "dashcam" or "dashcam" in (item.product or "").lower() for item in proposal.items)
            customer_notes = proposal.customer_facing_notes

            if has_dashcam:
                # Ensure Note starts cleanly on Page 3 with spacing before to match reference
                if not pPr_elem.xpath("./w:pageBreakBefore", namespaces=NS):
                    etree.SubElement(pPr_elem, f"{{{W_NS}}}pageBreakBefore")

                for sp in pPr_elem.xpath("./w:spacing", namespaces=NS):
                    pPr_elem.remove(sp)
                sp_elem = etree.SubElement(pPr_elem, f"{{{W_NS}}}spacing")
                sp_elem.set(f"{{{W_NS}}}before", "0")
                sp_elem.set(f"{{{W_NS}}}after", "180")
                sp_elem.set(f"{{{W_NS}}}line", "276")
                sp_elem.set(f"{{{W_NS}}}lineRule", "auto")

                p.clear()
                p.append(pPr_elem)

                # Subscription renewal amount
                sub_ren = next((item for item in proposal.renewal.items if item.product == "subscription"), None) if proposal.renewal.items else None
                if sub_ren:
                    subs_amt = sub_ren.amount
                elif proposal.renewal.amount is not None:
                    subs_amt = proposal.renewal.amount
                else:
                    sub_item = next((item for item in proposal.items if item.product == "subscription"), None)
                    subs_amt = sub_item.unit_price if sub_item else 300.0

                # Cloud / Dashcam streaming renewal amount
                cloud_ren = next((item for item in proposal.renewal.items if item.product in {"cloud_subscription", "dashcam"}), None) if proposal.renewal.items else None
                if cloud_ren:
                    streaming_amt = int(cloud_ren.amount) if cloud_ren.amount == int(cloud_ren.amount) else f"{cloud_ren.amount:.2f}"
                else:
                    cloud_item = next((item for item in proposal.items if item.product == "cloud_subscription"), None)
                    streaming_amt = int(cloud_item.unit_price) if (cloud_item and cloud_item.unit_price == int(cloud_item.unit_price)) else (cloud_item.unit_price if cloud_item else 150)

                # Heading: NOTE:
                r_head = etree.SubElement(p, f"{{{W_NS}}}r")
                rPr_head = etree.SubElement(r_head, f"{{{W_NS}}}rPr")
                rf_head = etree.SubElement(rPr_head, f"{{{W_NS}}}rFonts")
                rf_head.set(f"{{{W_NS}}}ascii", "Tahoma")
                rf_head.set(f"{{{W_NS}}}hAnsi", "Tahoma")
                rf_head.set(f"{{{W_NS}}}cs", "Tahoma")
                etree.SubElement(rPr_head, f"{{{W_NS}}}b")
                etree.SubElement(rPr_head, f"{{{W_NS}}}sz").set(f"{{{W_NS}}}val", "24")
                etree.SubElement(rPr_head, f"{{{W_NS}}}szCs").set(f"{{{W_NS}}}val", "24")
                t_head = etree.SubElement(r_head, f"{{{W_NS}}}t")
                t_head.text = "NOTE:"

                # Build additional note paragraphs to insert after p
                parent_body = p.getparent()
                insert_target = p

                def make_note_p(left_ind: str, before_sp: str, after_sp: str, runs_data: list[tuple[str, bool, str]]) -> etree.Element:
                    new_p = etree.Element(f"{{{W_NS}}}p")
                    new_pPr = etree.SubElement(new_p, f"{{{W_NS}}}pPr")
                    new_sp = etree.SubElement(new_pPr, f"{{{W_NS}}}spacing")
                    new_sp.set(f"{{{W_NS}}}before", before_sp)
                    new_sp.set(f"{{{W_NS}}}after", after_sp)
                    new_sp.set(f"{{{W_NS}}}line", "276")
                    new_sp.set(f"{{{W_NS}}}lineRule", "auto")
                    if left_ind != "0":
                        new_ind = etree.SubElement(new_pPr, f"{{{W_NS}}}ind")
                        new_ind.set(f"{{{W_NS}}}left", left_ind)
                    new_jc = etree.SubElement(new_pPr, f"{{{W_NS}}}jc")
                    new_jc.set(f"{{{W_NS}}}val", "left")

                    for r_text, is_bold, sz_val in runs_data:
                        r_elem = etree.SubElement(new_p, f"{{{W_NS}}}r")
                        rPr = etree.SubElement(r_elem, f"{{{W_NS}}}rPr")
                        rf = etree.SubElement(rPr, f"{{{W_NS}}}rFonts")
                        rf.set(f"{{{W_NS}}}ascii", "Tahoma")
                        rf.set(f"{{{W_NS}}}hAnsi", "Tahoma")
                        rf.set(f"{{{W_NS}}}cs", "Tahoma")
                        if is_bold:
                            etree.SubElement(rPr, f"{{{W_NS}}}b")
                            etree.SubElement(rPr, f"{{{W_NS}}}bCs")
                        etree.SubElement(rPr, f"{{{W_NS}}}sz").set(f"{{{W_NS}}}val", sz_val)
                        etree.SubElement(rPr, f"{{{W_NS}}}szCs").set(f"{{{W_NS}}}val", sz_val)
                        t = etree.SubElement(r_elem, f"{{{W_NS}}}t")
                        t.set(f"{{{W_NS}}}space", "preserve")
                        t.text = r_text
                    return new_p

                # Note A paragraph
                p_note_a = make_note_p(
                    left_ind="720", before_sp="60", after_sp="100",
                    runs_data=[
                        ("A.\u00a0", True, "22"),
                        (f"Annual Subscription charges from Second year onwards will be AED{subs_amt:,.2f} (plus VAT) per vehicle per year.", False, "22"),
                    ]
                )
                parent_body.insert(parent_body.index(insert_target) + 1, p_note_a)
                insert_target = p_note_a

                # Note B - Storage Capacity
                p_note_b1 = make_note_p(
                    left_ind="720", before_sp="60", after_sp="60",
                    runs_data=[
                        ("B.\u00a0", True, "22"),
                        ("Storage Capacity: For single 1080 P camera, it consumes 600 MB/hr.", False, "22"),
                    ]
                )
                parent_body.insert(parent_body.index(insert_target) + 1, p_note_b1)
                insert_target = p_note_b1

                # Note B - Continuous hours
                p_note_b2 = make_note_p(
                    left_ind="720", before_sp="40", after_sp="60",
                    runs_data=[
                        ("So, the dashcam records continues 426 hours.", False, "22"),
                    ]
                )
                parent_body.insert(parent_body.index(insert_target) + 1, p_note_b2)
                insert_target = p_note_b2

                # Note B - Sim card
                p_note_b3 = make_note_p(
                    left_ind="720", before_sp="40", after_sp="60",
                    runs_data=[
                        ("NB: Sim card has to provide by customer for the live streaming.", False, "22"),
                    ]
                )
                parent_body.insert(parent_body.index(insert_target) + 1, p_note_b3)
                insert_target = p_note_b3

                # Note B - Streaming platform charges
                p_note_b4 = make_note_p(
                    left_ind="720", before_sp="40", after_sp="80",
                    runs_data=[
                        (f"Online streaming the platform charges will apply. As mentioned over {streaming_amt} AED per year (Annually).", False, "22"),
                    ]
                )
                parent_body.insert(parent_body.index(insert_target) + 1, p_note_b4)
                insert_target = p_note_b4

                if customer_notes:
                    for c_idx, c_note in enumerate(customer_notes):
                        letter = chr(ord("C") + c_idx)
                        p_c = make_note_p(
                            left_ind="720", before_sp="40", after_sp="60",
                            runs_data=[
                                (f"{letter}.\u00a0", True, "22"),
                                (c_note, False, "22"),
                            ]
                        )
                        parent_body.insert(parent_body.index(insert_target) + 1, p_c)
                        insert_target = p_c
            elif customer_notes or proposal.renewal.has_multiple:
                from ..note_filter import render_combined_note_section, format_renewal_note_text
                renewal_text = format_renewal_note_text(proposal, default_amount=444.0, template_type="locator")
                render_combined_note_section(p, renewal_text, customer_notes, w_ns=W_NS, ns=NS)
            else:
                if proposal.renewal.amount is not None:
                    runs = p.xpath("./w:r", namespaces=NS)
                    if len(runs) > 3:
                        t_nodes = runs[3].xpath("./w:t", namespaces=NS)
                        if t_nodes:
                            ren_val_g = f"{proposal.renewal.amount:g}" if isinstance(proposal.renewal.amount, (int, float)) else str(proposal.renewal.amount)
                            t_nodes[0].text = ren_val_g

    # 2. QUOTATION TABLE (Table 0)
    tables = root.xpath("//w:tbl", namespaces=NS)
    if tables:
        tbl = tables[0]
        rows = tbl.xpath("./w:tr", namespaces=NS)

        has_hardware_item = any(item.product == "hardware" for item in proposal.items)

        if has_hardware_item:
            if len(rows) > 1:
                hw_row = rows[1]
                _set_cell_text(hw_row, 2, f"{hw_qty:02d}")
                _set_cell_text(hw_row, 3, format_money(hw_unit), clear_runs=[1])
                tot_str = "Free of cost" if (hardware and hardware.free_of_cost) else format_money(hw_tot)
                _set_cell_text(hw_row, 4, tot_str, clear_runs=[1])

            if len(rows) > 2:
                sub_row = rows[2]
                _set_cell_text(sub_row, 2, f"{sub_qty:02d}")
                _set_cell_text(sub_row, 3, format_money(sub_unit))
                tot_str = "Free of cost" if (subscription and subscription.free_of_cost) else format_money(sub_tot)
                _set_cell_text(sub_row, 4, tot_str)

                tcs = sub_row.xpath("./w:tc", namespaces=NS)
                if len(tcs) > 1:
                    monthly_str = format_monthly_subscription(sub_unit)
                    for t in tcs[1].xpath(".//w:t", namespaces=NS):
                        if t.text and ("month" in t.text.lower() or "aed" in t.text.lower()):
                            t.text = re.sub(
                                r"\(AED\s*[\d\.,]*/month\s*×\s*12\s*months\)",
                                f"(AED {monthly_str}/month × 12 months)",
                                t.text,
                                flags=re.I,
                            )

            extra_items = [item for item in proposal.items if item.product not in ("hardware", "subscription")]
            start_sn = 3
        else:
            items_list = proposal.items
            item0 = items_list[0] if len(items_list) > 0 else None
            item1 = items_list[1] if len(items_list) > 1 else None

            if len(rows) > 1 and item0:
                hw_row = rows[1]
                desc0 = item0.description or item0.product.replace("_", " ").title()
                if "\n" in desc0:
                    title, detail = desc0.split("\n", 1)
                    tcs = hw_row.xpath("./w:tc", namespaces=NS)
                    if len(tcs) > 1:
                        p_desc = tcs[1].xpath("./w:p", namespaces=NS)[0]
                        pPr_existing = p_desc.xpath("./w:pPr", namespaces=NS)
                        p_desc.clear()
                        if pPr_existing:
                            p_desc.append(pPr_existing[0])
                        else:
                            pPr_new = etree.SubElement(p_desc, f"{{{W_NS}}}pPr")
                            sp = etree.SubElement(pPr_new, f"{{{W_NS}}}spacing")
                            sp.set(f"{{{W_NS}}}after", "0")
                            sp.set(f"{{{W_NS}}}line", "240")
                            sp.set(f"{{{W_NS}}}lineRule", "auto")

                        r_t = etree.SubElement(p_desc, f"{{{W_NS}}}r")
                        rPr_t = etree.SubElement(r_t, f"{{{W_NS}}}rPr")
                        rf_t = etree.SubElement(rPr_t, f"{{{W_NS}}}rFonts")
                        rf_t.set(f"{{{W_NS}}}ascii", "Open Sans")
                        rf_t.set(f"{{{W_NS}}}hAnsi", "Open Sans")
                        rf_t.set(f"{{{W_NS}}}cs", "Open Sans")
                        etree.SubElement(rPr_t, f"{{{W_NS}}}b")
                        etree.SubElement(rPr_t, f"{{{W_NS}}}bCs")
                        etree.SubElement(rPr_t, f"{{{W_NS}}}color").set(f"{{{W_NS}}}val", "000000")
                        etree.SubElement(rPr_t, f"{{{W_NS}}}sz").set(f"{{{W_NS}}}val", "23")
                        etree.SubElement(rPr_t, f"{{{W_NS}}}szCs").set(f"{{{W_NS}}}val", "23")
                        t_t = etree.SubElement(r_t, f"{{{W_NS}}}t")
                        t_t.text = title.strip()

                        r_br = etree.SubElement(p_desc, f"{{{W_NS}}}r")
                        etree.SubElement(r_br, f"{{{W_NS}}}br")

                        r_d = etree.SubElement(p_desc, f"{{{W_NS}}}r")
                        rPr_d = etree.SubElement(r_d, f"{{{W_NS}}}rPr")
                        rf_d = etree.SubElement(rPr_d, f"{{{W_NS}}}rFonts")
                        rf_d.set(f"{{{W_NS}}}ascii", "Open Sans")
                        rf_d.set(f"{{{W_NS}}}hAnsi", "Open Sans")
                        rf_d.set(f"{{{W_NS}}}cs", "Open Sans")
                        etree.SubElement(rPr_d, f"{{{W_NS}}}color").set(f"{{{W_NS}}}val", "000000")
                        etree.SubElement(rPr_d, f"{{{W_NS}}}sz").set(f"{{{W_NS}}}val", "23")
                        etree.SubElement(rPr_d, f"{{{W_NS}}}szCs").set(f"{{{W_NS}}}val", "23")
                        t_d = etree.SubElement(r_d, f"{{{W_NS}}}t")
                        t_d.text = detail.strip()
                else:
                    _set_cell_text(hw_row, 1, desc0, clear_all_extra=True)

                _set_cell_text(hw_row, 2, f"{item0.quantity:02d}", clear_all_extra=True)
                _set_cell_text(hw_row, 3, format_money(item0.unit_price), clear_all_extra=True)
                tot0 = "Free of cost" if item0.free_of_cost else format_money(line_total(item0))
                _set_cell_text(hw_row, 4, tot0, clear_all_extra=True)

            if len(rows) > 2 and item1:
                sub_row = rows[2]
                _set_cell_text(sub_row, 2, f"{item1.quantity:02d}", clear_all_extra=True)
                _set_cell_text(sub_row, 3, format_money(item1.unit_price), clear_all_extra=True)
                tot1 = "Free of cost" if item1.free_of_cost else format_money(line_total(item1))
                _set_cell_text(sub_row, 4, tot1, clear_all_extra=True)

                if item1.product == "subscription":
                    monthly_str = format_monthly_subscription(item1.unit_price)
                    tcs = sub_row.xpath("./w:tc", namespaces=NS)
                    if len(tcs) > 1:
                        for t in tcs[1].xpath(".//w:t", namespaces=NS):
                            if t.text and ("month" in t.text.lower() or "aed" in t.text.lower()):
                                t.text = re.sub(
                                    r"\(AED\s*[\d\.,]*/month\s*×\s*12\s*months\)",
                                    f"(AED {monthly_str}/month × 12 months)",
                                    t.text,
                                    flags=re.I,
                                )
                else:
                    desc1 = item1.description or item1.product.replace("_", " ").title()
                    _set_cell_text(sub_row, 1, desc1, clear_all_extra=True)

            extra_items = items_list[2:] if len(items_list) > 2 else []
            start_sn = 3

        if extra_items:
            for p_sp in root.xpath("//w:p", namespaces=NS):
                t_val = "".join(p_sp.xpath(".//w:t/text()", namespaces=NS)).strip()
                if t_val.startswith("Dear "):
                    pPr = p_sp.xpath("./w:pPr", namespaces=NS)
                    if pPr:
                        for sp in pPr[0].xpath("./w:spacing", namespaces=NS):
                            pPr[0].remove(sp)
                        sp = etree.SubElement(pPr[0], f"{{{W_NS}}}spacing")
                        sp.set(f"{{{W_NS}}}before", "140")
                        sp.set(f"{{{W_NS}}}after", "80")
                        sp.set(f"{{{W_NS}}}line", "240")
                elif "We are pleased to submit" in t_val:
                    pPr = p_sp.xpath("./w:pPr", namespaces=NS)
                    if pPr:
                        for sp in pPr[0].xpath("./w:spacing", namespaces=NS):
                            pPr[0].remove(sp)
                        sp = etree.SubElement(pPr[0], f"{{{W_NS}}}spacing")
                        sp.set(f"{{{W_NS}}}before", "0")
                        sp.set(f"{{{W_NS}}}after", "80")
                        sp.set(f"{{{W_NS}}}line", "240")
                elif (
                    "Annual Subscription charges from Second year" in t_val
                    or t_val.startswith("NOTE:")
                ):
                    pPr = p_sp.xpath("./w:pPr", namespaces=NS)
                    if pPr:
                        for sp in pPr[0].xpath("./w:spacing", namespaces=NS):
                            pPr[0].remove(sp)
                        sp = etree.SubElement(pPr[0], f"{{{W_NS}}}spacing")
                        sp.set(f"{{{W_NS}}}before", "40")
                        sp.set(f"{{{W_NS}}}after", "40")
                        sp.set(f"{{{W_NS}}}line", "240")

        if extra_items and len(rows) > 2:
            import copy
            insertion_point = rows[2]

            # If dashcam, optimize row 1 & row 2 heights so all rows + totals fit on page 2
            if has_dashcam:
                if len(rows) > 1:
                    hw_trPr = rows[1].xpath("./w:trPr", namespaces=NS)
                    if hw_trPr:
                        for trh in hw_trPr[0].xpath("./w:trHeight", namespaces=NS):
                            hw_trPr[0].remove(trh)
                        trh1 = etree.SubElement(hw_trPr[0], f"{{{W_NS}}}trHeight")
                        trh1.set(f"{{{W_NS}}}val", "600")
                        trh1.set(f"{{{W_NS}}}hRule", "atLeast")
                if len(rows) > 2:
                    sub_trPr = rows[2].xpath("./w:trPr", namespaces=NS)
                    if sub_trPr:
                        for trh in sub_trPr[0].xpath("./w:trHeight", namespaces=NS):
                            sub_trPr[0].remove(trh)
                        trh2 = etree.SubElement(sub_trPr[0], f"{{{W_NS}}}trHeight")
                        trh2.set(f"{{{W_NS}}}val", "1500")
                        trh2.set(f"{{{W_NS}}}hRule", "atLeast")

                for r_idx in [1, 2]:
                    if len(rows) > r_idx:
                        r = rows[r_idx]
                        for sz in r.xpath(".//w:sz", namespaces=NS):
                            sz.set(f"{{{W_NS}}}val", "21")
                        for szCs in r.xpath(".//w:szCs", namespaces=NS):
                            szCs.set(f"{{{W_NS}}}val", "21")

            for idx, item in enumerate(extra_items, start=start_sn):
                new_tr = copy.deepcopy(rows[1])

                is_dashcam_row = (item.product == "dashcam" or "dashcam" in item.product.lower() or "dashcam" in (item.description or "").lower())

                trPr = new_tr.xpath("./w:trPr", namespaces=NS)
                if trPr:
                    for trh in trPr[0].xpath("./w:trHeight", namespaces=NS):
                        trPr[0].remove(trh)
                    trh = etree.SubElement(trPr[0], f"{{{W_NS}}}trHeight")
                    trh.set(f"{{{W_NS}}}val", "1258" if is_dashcam_row else ("320" if has_dashcam else "480"))
                    trh.set(f"{{{W_NS}}}hRule", "atLeast")
                    if not trPr[0].xpath("./w:cantSplit", namespaces=NS):
                        etree.SubElement(trPr[0], f"{{{W_NS}}}cantSplit")

                _set_cell_text(new_tr, 0, f"{idx}", clear_all_extra=True)

                is_discount = (item.item_type == "discount" or item.product == "special_discount")
                desc_text = item.description or item.product.replace("_", " ").title()
                if item.product == "immobilizer":
                    desc_text = "Immobilizer"
                elif item.product == "driver_id":
                    desc_text = "Driver identification ( i button key and reader ) Pair"
                elif is_discount:
                    desc_text = item.description if item.description else "(-) Special Discount"
                    if not desc_text.startswith("(-)"):
                        desc_text = f"(-) {desc_text}"
                elif item.optional and "optional" not in desc_text.lower():
                    desc_text = f"{desc_text} ( Optional )"

                if is_dashcam_row:
                    tcs = new_tr.xpath("./w:tc", namespaces=NS)
                    if len(tcs) > 1:
                        tc1 = tcs[1]
                        ps = tc1.xpath("./w:p", namespaces=NS)
                        p_desc = ps[0] if ps else etree.SubElement(tc1, f"{{{W_NS}}}p")
                        pPr_existing = p_desc.xpath("./w:pPr", namespaces=NS)
                        p_desc.clear()
                        if pPr_existing:
                            p_desc.append(pPr_existing[0])
                        else:
                            pPr_new = etree.SubElement(p_desc, f"{{{W_NS}}}pPr")
                            sp = etree.SubElement(pPr_new, f"{{{W_NS}}}spacing")
                            sp.set(f"{{{W_NS}}}before", "0")
                            sp.set(f"{{{W_NS}}}after", "0")
                            sp.set(f"{{{W_NS}}}line", "240")
                            sp.set(f"{{{W_NS}}}lineRule", "auto")

                        # Pict run (VML shape with dashcam image)
                        r_pict = etree.SubElement(p_desc, f"{{{W_NS}}}r")
                        rPr_p = etree.SubElement(r_pict, f"{{{W_NS}}}rPr")
                        rf_p = etree.SubElement(rPr_p, f"{{{W_NS}}}rFonts")
                        rf_p.set(f"{{{W_NS}}}ascii", "Open Sans")
                        rf_p.set(f"{{{W_NS}}}hAnsi", "Open Sans")
                        rf_p.set(f"{{{W_NS}}}cs", "Open Sans")
                        etree.SubElement(rPr_p, f"{{{W_NS}}}color").set(f"{{{W_NS}}}val", "000000")
                        etree.SubElement(rPr_p, f"{{{W_NS}}}sz").set(f"{{{W_NS}}}val", "21")
                        etree.SubElement(rPr_p, f"{{{W_NS}}}szCs").set(f"{{{W_NS}}}val", "21")

                        pict = etree.SubElement(r_pict, f"{{{W_NS}}}pict")
                        st = etree.SubElement(pict, "{urn:schemas-microsoft-com:vml}shapetype")
                        st.set("id", "_x0000_t75")
                        st.set("coordsize", "21600,21600")
                        st.set("{urn:schemas-microsoft-com:office:office}spt", "75")
                        st.set("{urn:schemas-microsoft-com:office:office}preferrelative", "t")
                        st.set("path", "m@4@5l@4@11@9@11@9@5xe")
                        st.set("filled", "f")
                        st.set("stroked", "f")
                        etree.SubElement(st, "{urn:schemas-microsoft-com:vml}stroke").set("joinstyle", "miter")
                        fml = etree.SubElement(st, "{urn:schemas-microsoft-com:vml}formulas")
                        etree.SubElement(fml, "{urn:schemas-microsoft-com:vml}f").set("eqn", "if lineDrawn pixelLineWidth 0")
                        etree.SubElement(fml, "{urn:schemas-microsoft-com:vml}f").set("eqn", "sum @0 1 0")
                        etree.SubElement(fml, "{urn:schemas-microsoft-com:vml}f").set("eqn", "sum 0 0 @1")
                        etree.SubElement(fml, "{urn:schemas-microsoft-com:vml}f").set("eqn", "prod @2 1 2")
                        etree.SubElement(fml, "{urn:schemas-microsoft-com:vml}f").set("eqn", "prod @3 21600 pixelWidth")
                        etree.SubElement(fml, "{urn:schemas-microsoft-com:vml}f").set("eqn", "prod @3 21600 pixelHeight")
                        etree.SubElement(fml, "{urn:schemas-microsoft-com:vml}f").set("eqn", "sum @0 0 1")
                        etree.SubElement(fml, "{urn:schemas-microsoft-com:vml}f").set("eqn", "prod @6 1 2")
                        etree.SubElement(fml, "{urn:schemas-microsoft-com:vml}f").set("eqn", "prod @7 21600 pixelWidth")
                        etree.SubElement(fml, "{urn:schemas-microsoft-com:vml}f").set("eqn", "sum @8 21600 0")
                        etree.SubElement(fml, "{urn:schemas-microsoft-com:vml}f").set("eqn", "prod @7 21600 pixelHeight")
                        etree.SubElement(fml, "{urn:schemas-microsoft-com:vml}f").set("eqn", "sum @10 21600 0")
                        etree.SubElement(st, "{urn:schemas-microsoft-com:vml}path").set("{urn:schemas-microsoft-com:office:office}extrusionok", "f")
                        etree.SubElement(st, "{urn:schemas-microsoft-com:office:office}lock").set("{urn:schemas-microsoft-com:vml}ext", "edit")

                        shape = etree.SubElement(pict, "{urn:schemas-microsoft-com:vml}shape")
                        shape.set("id", "_x0000_i1025")
                        shape.set("type", "#_x0000_t75")
                        shape.set("style", "width:79.65pt;height:50.05pt")
                        imagedata = etree.SubElement(shape, "{urn:schemas-microsoft-com:vml}imagedata")
                        imagedata.set(f"{{{NS['r']}}}id", "rIdDashcamImg")
                        imagedata.set("{urn:schemas-microsoft-com:office:office}title", "DASH CAM IMAGE")

                        # Text run with bold styling
                        r_text = etree.SubElement(p_desc, f"{{{W_NS}}}r")
                        rPr_t = etree.SubElement(r_text, f"{{{W_NS}}}rPr")
                        rf_t = etree.SubElement(rPr_t, f"{{{W_NS}}}rFonts")
                        rf_t.set(f"{{{W_NS}}}ascii", "Open Sans")
                        rf_t.set(f"{{{W_NS}}}hAnsi", "Open Sans")
                        rf_t.set(f"{{{W_NS}}}cs", "Open Sans")
                        etree.SubElement(rPr_t, f"{{{W_NS}}}b")
                        etree.SubElement(rPr_t, f"{{{W_NS}}}bCs")
                        etree.SubElement(rPr_t, f"{{{W_NS}}}color").set(f"{{{W_NS}}}val", "000000")
                        etree.SubElement(rPr_t, f"{{{W_NS}}}sz").set(f"{{{W_NS}}}val", "21")
                        etree.SubElement(rPr_t, f"{{{W_NS}}}szCs").set(f"{{{W_NS}}}val", "21")
                        t_text = etree.SubElement(r_text, f"{{{W_NS}}}t")
                        t_text.set(f"{{{W_NS}}}space", "preserve")
                        t_text.text = f" {desc_text}"
                else:
                    _set_cell_text(new_tr, 1, desc_text, clear_all_extra=True, bold=is_discount)

                _set_cell_text(new_tr, 2, f"{item.quantity:02d}", clear_all_extra=True)
                _set_cell_text(new_tr, 3, format_money(item.unit_price), clear_all_extra=True)

                if item.free_of_cost:
                    tot_str = "0.00 / Free of cost"
                elif item.optional:
                    tot_str = "Optional"
                elif item.item_type == "discount":
                    tot_str = format_money(abs(line_total(item)))
                else:
                    tot_str = format_money(line_total(item))

                _set_cell_text(new_tr, 4, tot_str, clear_all_extra=True)
                _set_dynamic_row_white_background(new_tr)

                insertion_point.addnext(new_tr)
                insertion_point = new_tr

        rows = tbl.xpath("./w:tr", namespaces=NS)

        # Optimize Subtotal, VAT, Total row heights and zero paragraph spacing
        if len(rows) > 5 and has_dashcam:
            for r_tot in (rows[-3], rows[-2], rows[-1]):
                trPr_tot = r_tot.xpath("./w:trPr", namespaces=NS)
                if trPr_tot:
                    for trh in trPr_tot[0].xpath("./w:trHeight", namespaces=NS):
                        trPr_tot[0].remove(trh)
                    trh = etree.SubElement(trPr_tot[0], f"{{{W_NS}}}trHeight")
                    trh.set(f"{{{W_NS}}}val", "240" if has_dashcam else "350")
                    trh.set(f"{{{W_NS}}}hRule", "atLeast")
                for tc in r_tot.xpath("./w:tc", namespaces=NS):
                    for p in tc.xpath("./w:p", namespaces=NS):
                        pPr_p = p.xpath("./w:pPr", namespaces=NS)
                        if pPr_p:
                            for sp in pPr_p[0].xpath("./w:spacing", namespaces=NS):
                                pPr_p[0].remove(sp)
                            sp = etree.SubElement(pPr_p[0], f"{{{W_NS}}}spacing")
                            sp.set(f"{{{W_NS}}}before", "0")
                            sp.set(f"{{{W_NS}}}after", "0")

        # Subtotal
        if len(rows) > 3:
            _set_cell_text(rows[-3], 4, format_money(calc_res.subtotal), clear_runs=[1])

        # VAT
        if len(rows) > 4:
            _set_cell_text(rows[-2], 4, format_money(calc_res.vat), clear_runs=[1, 2, 3])

        # Total with VAT
        if len(rows) > 5:
            _set_cell_text(rows[-1], 4, format_money(calc_res.total), clear_runs=[1, 2, 3])

    # 1. Section 1 for Cover P#000 to isolate Cover top margin (1440 dxa / 72 pt)
    if all_ps:
        p0 = all_ps[0]
        pPr = p0.xpath("./w:pPr", namespaces=NS)
        if not pPr:
            pPr_elem = etree.Element(f"{{{W_NS}}}pPr")
            p0.insert(0, pPr_elem)
        else:
            pPr_elem = pPr[0]

        if not pPr_elem.xpath("./w:sectPr", namespaces=NS):
            cover_sectPr = etree.Element(f"{{{W_NS}}}sectPr")

            h_ref = etree.SubElement(cover_sectPr, f"{{{W_NS}}}headerReference")
            h_ref.set(f"{{{W_NS}}}type", "default")
            h_ref.set(f"{{{NS['r']}}}id", "rId19")

            f_ref = etree.SubElement(cover_sectPr, f"{{{W_NS}}}footerReference")
            f_ref.set(f"{{{W_NS}}}type", "default")
            f_ref.set(f"{{{NS['r']}}}id", "rId20")

            pgSz = etree.SubElement(cover_sectPr, f"{{{W_NS}}}pgSz")
            pgSz.set(f"{{{W_NS}}}w", "11906")
            pgSz.set(f"{{{W_NS}}}h", "16838")
            pgSz.set(f"{{{W_NS}}}code", "9")

            pgMar = etree.SubElement(cover_sectPr, f"{{{W_NS}}}pgMar")
            pgMar.set(f"{{{W_NS}}}top", "1440")
            pgMar.set(f"{{{W_NS}}}right", "1440")
            pgMar.set(f"{{{W_NS}}}bottom", "1440")
            pgMar.set(f"{{{W_NS}}}left", "1134")
            pgMar.set(f"{{{W_NS}}}header", "720")
            pgMar.set(f"{{{W_NS}}}footer", "720")
            pgMar.set(f"{{{W_NS}}}gutter", "0")

            pPr_elem.append(cover_sectPr)

    # 2. Section 2 for Body Pages to enforce top margin (2960 dxa / 148 pt) below header banner
    body_sectPr = root.xpath("//w:body/w:sectPr", namespaces=NS)
    if body_sectPr:
        for child in body_sectPr[0].xpath("./w:pgMar", namespaces=NS):
            child.set(f"{{{W_NS}}}top", "2960")
            child.set(f"{{{W_NS}}}bottom", "720")

    # Remove empty spacer paragraphs immediately preceding the quotation introduction ("Dear ...")
    dear_p = None
    for p in root.xpath("//w:p", namespaces=NS):
        text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
        if text.lower().startswith("dear "):
            dear_p = p
            break

    if dear_p is not None:
        curr = dear_p.getprevious()
        while curr is not None:
            text = "".join(curr.xpath(".//w:t/text()", namespaces=NS)).strip()
            if text:
                break
            prev_p = curr.getprevious()
            if curr.tag.endswith("p") and not text:
                curr.getparent().remove(curr)
            curr = prev_p

    # Enforce pageBreakBefore on Software Specifications section heading to keep section on a clean new page after NOTE
    for p in root.xpath("//w:p", namespaces=NS):
        text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
        if "software specification" in text.lower():
            pPr = p.xpath("./w:pPr", namespaces=NS)
            if not pPr:
                pPr_elem = etree.Element(f"{{{W_NS}}}pPr")
                p.insert(0, pPr_elem)
            else:
                pPr_elem = pPr[0]
            if not pPr_elem.xpath("./w:pageBreakBefore", namespaces=NS):
                etree.SubElement(pPr_elem, f"{{{W_NS}}}pageBreakBefore")
            break

    # Remove empty spacer paragraphs between NOTE and Software Specifications heading
    note_p = None
    for p in root.xpath("//w:p", namespaces=NS):
        text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
        if text.lower().startswith("note:"):
            note_p = p
            break

    if note_p is not None:
        curr = note_p.getnext()
        while curr is not None:
            text = "".join(curr.xpath(".//w:t/text()", namespaces=NS)).strip()
            if "software specification" in text.lower():
                break
            next_p = curr.getnext()
            if curr.tag.endswith("p") and not text:
                curr.getparent().remove(curr)
            curr = next_p

    # Hardware Specification Page Isolation & Empty Spacer Paragraph Removal
    hw_p = None
    for p in root.xpath("//w:p", namespaces=NS):
        text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
        if "hardware specification" in text.lower():
            hw_p = p
            break

    if hw_p is not None:
        pPr = hw_p.xpath("./w:pPr", namespaces=NS)
        if not pPr:
            pPr_elem = etree.Element(f"{{{W_NS}}}pPr")
            hw_p.insert(0, pPr_elem)
        else:
            pPr_elem = pPr[0]
        if not pPr_elem.xpath("./w:pageBreakBefore", namespaces=NS):
            etree.SubElement(pPr_elem, f"{{{W_NS}}}pageBreakBefore")

        curr = hw_p.getprevious()
        while curr is not None:
            text = "".join(curr.xpath(".//w:t/text()", namespaces=NS)).strip()
            if text:
                break
            prev_p = curr.getprevious()
            if curr.tag.endswith("p") and not text:
                curr.getparent().remove(curr)
            curr = prev_p

    # Terms & Conditions Page Isolation & Empty Spacer Paragraph Removal
    terms_p = None
    for p in root.xpath("//w:p", namespaces=NS):
        text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
        if "terms and conditions:" in text.lower():
            terms_p = p
            break

    if terms_p is not None:
        pPr = terms_p.xpath("./w:pPr", namespaces=NS)
        if not pPr:
            pPr_elem = etree.Element(f"{{{W_NS}}}pPr")
            terms_p.insert(0, pPr_elem)
        else:
            pPr_elem = pPr[0]
        if not pPr_elem.xpath("./w:pageBreakBefore", namespaces=NS):
            etree.SubElement(pPr_elem, f"{{{W_NS}}}pageBreakBefore")

        curr = terms_p.getprevious()
        while curr is not None:
            text = "".join(curr.xpath(".//w:t/text()", namespaces=NS)).strip()
            if text:
                break
            prev_p = curr.getprevious()
            if curr.tag.endswith("p") and not text:
                curr.getparent().remove(curr)
            curr = prev_p

    # Page 5: Hardware Specification adjustments & Page 6 Terms Tracker Device
    hw_item = next((item for item in proposal.items if item.product == "hardware"), None)
    hw_desc = hw_item.description if hw_item else ""
    m_model = re.search(r"\b(FMC\d+|FMB\d+|FMM\d+)\b", hw_desc, re.I)
    hw_model = m_model.group(1).upper() if m_model else ("FMC130" if "130" in hw_desc else "FMC920")

    has_immobilizer = any(item.product == "immobilizer" for item in proposal.items)

    for p in root.xpath("//w:p", namespaces=NS):
        t = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
        # FMC130 Hardware Dimensions
        if hw_model == "FMC130" and "Dimensions:" in t and "65mm" in t:
            for r in p.xpath("./w:r", namespaces=NS):
                t_nodes = r.xpath("./w:t", namespaces=NS)
                if t_nodes and "Dimensions:" in t_nodes[0].text:
                    t_nodes[0].text = "Dimensions: L(79mm) x W(43mm) x H(12mm)."
        # If immobilizer is not included in proposal items, remove immobilizer bullet from standard FMC specs
        elif not has_immobilizer and t == "Immobilizer function.":
            if p.getparent() is not None:
                p.getparent().remove(p)
        # Page 6: Terms and Conditions - Proposed tracker device
        elif "Proposed tracker device" in t:
            runs = p.xpath("./w:r", namespaces=NS)
            if runs:
                t_nodes = runs[0].xpath("./w:t", namespaces=NS)
                if t_nodes:
                    t_nodes[0].text = f"a) Proposed tracker device {hw_model}"
                if len(runs) > 1:
                    t_nodes2 = runs[1].xpath("./w:t", namespaces=NS)
                    if t_nodes2 and "920" in t_nodes2[0].text:
                        t_nodes2[0].text = ""

    print("\n========== PARSED DATA ==========")
    print(f"CUSTOMER_NAME = {repr(proposal.customer_name)}")
    print(f"CONTACT_NAME = {repr(proposal.contact_name)}")
    print(f"SALES_PERSON = {repr(proposal.sales_person)}")
    print("==================================")

    print("\n========== XML COVER DATA ==========")
    print(f"TO = {repr(xml_to_text)}")
    print(f"ATTN = {repr(xml_attn_text)}")
    print(f"PREPARED_BY = {repr(xml_prepared_text)}")
    print("====================================")

    assert xml_to_text.replace(" ", "") == norm_customer_name.replace(" ", ""), f"XML TO mismatch: got {repr(xml_to_text)}, expected {repr(norm_customer_name)}"
    assert xml_attn_text == norm_contact_name, f"XML ATTN mismatch: got {repr(xml_attn_text)}, expected {repr(norm_contact_name)}"
    assert xml_prepared_text == norm_sales_person, f"XML PREPARED_BY mismatch: got {repr(xml_prepared_text)}, expected {repr(norm_sales_person)}"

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
        elif direct_text.startswith("Ref No.") or direct_text.startswith("Ref No ") or direct_text.startswith("Ref No:") or direct_text.startswith("Ref:"):
            _set_paragraph_text(p, reference_number)
            modified = True

    if not modified:
        return xml_bytes

    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)



def generate(proposal: ProposalData, template_path: Path, output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_output = output_path.with_suffix(".tmp.docx")

    ref_num = proposal.reference_number
    has_dashcam = any(item.product == "dashcam" or "dashcam" in (item.product or "").lower() for item in proposal.items)

    dashcam_img_bytes = None
    if has_dashcam:
        img_path = Path("assets/dashcam_product_image.jpg")
        if img_path.exists():
            dashcam_img_bytes = img_path.read_bytes()

    with zipfile.ZipFile(template_path, "r") as zin, zipfile.ZipFile(temp_output, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/document.xml":
                data = _update_document_xml(data, proposal)
                data = update_all_reference_numbers(data, ref_num)
                template_key = "LOCATOR Lite + DASHCAM" if has_dashcam else "LOCATOR Lite"
                data = enforce_section_isolation(data, template_key=template_key)
            elif item.filename == "word/_rels/document.xml.rels" and has_dashcam:
                rels_root = etree.fromstring(data)
                rel_ns = "http://schemas.openxmlformats.org/package/2006/relationships"
                existing = rels_root.xpath("//*[@Id='rIdDashcamImg']")
                if not existing:
                    new_rel = etree.SubElement(rels_root, f"{{{rel_ns}}}Relationship")
                    new_rel.set("Id", "rIdDashcamImg")
                    new_rel.set("Type", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image")
                    new_rel.set("Target", "media/image_dashcam.jpeg")
                    data = etree.tostring(rels_root, xml_declaration=True, encoding="UTF-8", standalone=True)
            elif (
                item.filename.startswith("word/footer")
                or item.filename.startswith("word/header")
                or item.filename.startswith("word/footnotes")
                or item.filename.startswith("word/endnotes")
            ):
                data = update_all_reference_numbers(data, ref_num)
            zout.writestr(item, data)

        if has_dashcam and dashcam_img_bytes:
            zout.writestr("word/media/image_dashcam.jpeg", dashcam_img_bytes)

    if output_path.exists():
        output_path.unlink()
    temp_output.replace(output_path)
    return output_path

