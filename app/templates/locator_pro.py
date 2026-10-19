from __future__ import annotations

from datetime import date
from pathlib import Path
import re
import zipfile
from lxml import etree

from ..calculator import calculate, line_total
from ..formatter import format_money, format_monthly_subscription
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
    clear_all_extra: bool = True,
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

    print("===== LOCATOR PRO: PROPOSAL DATA BEFORE EDITING =====")
    print(f"REFERENCE_NUMBER: {repr(proposal.reference_no)}")
    print(f"CUSTOMER_NAME:    {repr(proposal.customer.name)}")
    print(f"CONTACT_NAME:     {repr(proposal.customer.contact_name)}")
    print(f"SALES_PERSON:     {repr(proposal.sales_person)}")
    print(f"DATE:             {repr(p_date)}")
    print("=====================================================")

    norm_customer_name = proposal.display_customer_name
    norm_contact_name = proposal.display_contact_name
    norm_sales_person = proposal.display_sales_person

    # Adjust DrawingML bodyPr insets and vertical anchoring on cover page (p1) to prevent vertical clipping
    p1_nodes = root.xpath("//w:body/w:p[1]", namespaces=NS)
    if p1_nodes:
        for b in p1_nodes[0].xpath('.//*[local-name()="bodyPr"]'):
            b.set("tIns", "0")
            b.set("bIns", "0")
            b.set("anchor", "t")

    # Target all paragraphs in both mc:Choice (DrawingML) and mc:Fallback (VML)
    all_ps = root.xpath("//w:p", namespaces=NS)

    # First pass: format customer name and record line count
    n_lines = 1
    for p in all_ps:
        text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
        if text == "LOGIVERSE":
            n_lines = _format_customer_name_paragraph(p, norm_customer_name)

    # Second pass: update cover metadata fields
    for p in all_ps:
        text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()

        if text == "To:":
            _sync_to_label_paragraph(p, n_lines)

        elif text.startswith("LOGI_4941/08/2026") or text.startswith("LOGI_"):
            runs = p.xpath("./w:r", namespaces=NS)
            if runs:
                t0 = runs[0].xpath("./w:t", namespaces=NS)
                if t0:
                    t0[0].text = proposal.reference_no
                for r_extra in runs[1:]:
                    for t_extra in r_extra.xpath("./w:t", namespaces=NS):
                        t_extra.text = ""

        elif "25 September 2026" in text:
            runs = p.xpath("./w:r", namespaces=NS)
            for r in runs:
                t_nodes = r.xpath("./w:t", namespaces=NS)
                for t in t_nodes:
                    if "25 September 2026" in (t.text or ""):
                        t.text = p_date
                    elif "DATE" in (t.text or ""):
                        t.text = ""

        elif text == "Mr. Aman":
            runs = p.xpath("./w:r", namespaces=NS)
            if runs:
                t0 = runs[0].xpath("./w:t", namespaces=NS)
                if t0:
                    t0[0].text = norm_contact_name or norm_customer_name
                for r_extra in runs[1:]:
                    for t_extra in r_extra.xpath("./w:t", namespaces=NS):
                        t_extra.text = ""

    # Third pass: Cover textboxes in p1 for Prepared by and Sales Person fields
    p1_nodes = root.xpath("//w:body/w:p[1]", namespaces=NS)
    if p1_nodes:
        p1 = p1_nodes[0]
        for r in p1.xpath(".//v:rect", namespaces=NS):
            style = r.get("style", "")
            if "v-text-anchor:bottom" in style:
                r.set("style", style.replace("v-text-anchor:bottom", "v-text-anchor:top"))

        for ac in p1.xpath(".//mc:AlternateContent", namespaces=NS):
            for branch in [ac.xpath("./mc:Choice", namespaces=NS), ac.xpath("./mc:Fallback", namespaces=NS)]:
                if not branch:
                    continue
                b = branch[0]
                b_ps = b.xpath(".//w:p", namespaces=NS)
                b_texts = ["".join(p.xpath(".//w:t/text()", namespaces=NS)).strip() for p in b_ps]

                # Labels text box: ensure "Prepared by:" is populated directly below "Attn:"
                if any(t == "Attn:" for t in b_texts) and any("Reference No:" in t for t in b_texts):
                    attn_idx = None
                    prep_idx = None
                    for idx, t in enumerate(b_texts):
                        if t == "Attn:":
                            attn_idx = idx
                        elif "Prepared by" in t:
                            prep_idx = idx
                    target_idx = prep_idx if prep_idx is not None else (attn_idx + 1 if attn_idx is not None and attn_idx + 1 < len(b_ps) else None)
                    if target_idx is not None:
                        _set_cover_field(b_ps[target_idx], "Prepared by:")

                # Values text box: ensure salesperson name is populated directly below contact name
                contact_match = norm_contact_name if norm_contact_name else norm_customer_name
                is_values_box = any(
                    t.startswith(proposal.reference_no[:8])
                    or t.startswith("LOGI_")
                    or "Mr. Aman" in t
                    or (contact_match and contact_match in t)
                    or (norm_customer_name and norm_customer_name[:10] in t)
                    or "Ajmal Roshan" in t
                    for t in b_texts
                    if t
                )
                if is_values_box:
                    contact_idx = None
                    sales_idx = None
                    for idx, t in enumerate(b_texts):
                        if t in {"Mr. Aman", norm_contact_name, contact_match}:
                            contact_idx = idx
                        elif any(k in t for k in ["Ajmal Roshan", "Ajmal", "Roshan", "Umarmukthadh", "Sergey"]):
                            sales_idx = idx
                    if contact_idx is None and len(b_ps) > 4:
                        contact_idx = 4
                    target_idx = sales_idx if sales_idx is not None else (contact_idx + 1 if contact_idx is not None and contact_idx + 1 < len(b_ps) else None)
                    if target_idx is not None:
                        _set_cover_field(b_ps[target_idx], norm_sales_person or "Ajmal")




    # 2. Update Salutation & Quotation Intro Paragraph
    for p in root.xpath("//w:p", namespaces=NS):
        p_text = "".join(p.xpath(".//text()")).strip()
        if p_text.startswith("Dear ") and "Aman" in p_text:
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
            runs = p.xpath("./w:r", namespaces=NS)
            if len(runs) >= 7:
                # Run 2: Customer Name
                t2 = runs[2].xpath("./w:t", namespaces=NS)
                if t2:
                    t2[0].text = proposal.customer.name
                # Run 4: Quantity
                t4 = runs[4].xpath("./w:t", namespaces=NS)
                if t4:
                    t4[0].text = str(proposal.quantity)
                # Run 5 & 6: vehicle / vehicles pluralization
                t5 = runs[5].xpath("./w:t", namespaces=NS)
                t6 = runs[6].xpath("./w:t", namespaces=NS)
                if t5:
                    t5[0].text = " vehicle"
                if t6:
                    t6[0].text = "" if proposal.quantity == 1 else "s"

    # 3. Update Quotation Table (Table 1)
    tables = root.xpath("//w:tbl", namespaces=NS)
    if tables:
        q_tbl = tables[0]
        rows = q_tbl.xpath("./w:tr", namespaces=NS)
        if len(rows) >= 6:
            # Row 2: Hardware
            _set_cell_text(rows[1], 2, f"{hw_qty:02d}")
            _set_cell_text(rows[1], 3, format_money(hw_unit))
            _set_cell_text(rows[1], 4, format_money(hw_tot))

            # Row 3: Subscription
            _set_cell_text(rows[2], 2, f"{sub_qty:02d}")
            _set_cell_text(rows[2], 3, format_money(sub_unit))
            _set_cell_text(rows[2], 4, format_money(sub_tot))

            # Additional dynamic pricing items if any (e.g. driver_id, immobilizer, discount)
            extra_items = [i for i in proposal.items if i.product not in {"hardware", "subscription"}]
            if extra_items:
                insertion_point = rows[2]
                for item_idx, item in enumerate(extra_items, 1):
                    new_row = etree.fromstring(etree.tostring(rows[2]))
                    _set_dynamic_row_white_background(new_row)

                    item_qty = item.quantity
                    item_unit = item.unit_price
                    is_discount = (item.item_type == "discount" or item.product == "special_discount")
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

            # Subtotal, VAT 5%, Total with VAT Rows
            _set_cell_text(rows[-3], 4, format_money(calc_res.subtotal))
            _set_cell_text(rows[-2], 4, format_money(calc_res.vat))
            _set_cell_text(rows[-1], 4, format_money(calc_res.total))

    # 4. Update Renewal Note Paragraph / NOTE Section
    for p in root.xpath("//w:p", namespaces=NS):
        p_text = "".join(p.xpath(".//text()")).strip()
        if "Annual Subscription charges from Second year onwards" in p_text:
            customer_notes = proposal.customer_facing_notes
            ren_val = format_money(proposal.renewal.amount) if proposal.renewal.amount is not None else "360.00"
            if customer_notes or proposal.renewal.has_multiple:
                from ..note_filter import render_combined_note_section, format_renewal_note_text
                renewal_text = format_renewal_note_text(proposal, default_amount="360.00", template_type="locator")
                render_combined_note_section(p, renewal_text, customer_notes, w_ns=W_NS, ns=NS)
            else:
                runs = p.xpath("./w:r", namespaces=NS)
                if len(runs) >= 7:
                    # Run index 5 is 'xx', Run index 6 is '.00 (plus VAT)...'
                    t5 = runs[5].xpath("./w:t", namespaces=NS)
                    t6 = runs[6].xpath("./w:t", namespaces=NS)
                    if t5:
                        t5[0].text = ren_val
                    if t6:
                        t6[0].text = " (plus VAT) per vehicle per year."
                        t6[0].set(f"{{{W_NS}}}space", "preserve")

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
            direct_text.startswith("CARA_")
            or direct_text.startswith("STL_")
            or direct_text.startswith("LOGI_")
            or direct_text.startswith("IMEF_")
            or direct_text == "LOGI_4941/08/2026"
            or bool(re.match(r"^[A-Z0-9]+_\d+/\d+/\d+$", direct_text))
        ):
            _set_paragraph_text(p, reference_number)
            modified = True

        elif direct_text.startswith("Ref No.") or direct_text.startswith("Ref No ") or direct_text.startswith("Ref No:") or direct_text.startswith("Ref:"):
            _set_paragraph_text(p, reference_number)
            modified = True

    if not modified:
        return xml_bytes

    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def generate(proposal: ProposalData, template_path: Path, output_path: Path) -> Path:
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
                    data = enforce_section_isolation(data)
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
