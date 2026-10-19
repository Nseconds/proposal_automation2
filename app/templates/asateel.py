from __future__ import annotations

import copy
from datetime import date
from pathlib import Path
import re
import zipfile
from lxml import etree

from ..calculator import calculate, line_total
from ..formatter import format_money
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
    """Safely update cell text and clear all extra runs to prevent run concatenation bugs."""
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
    """Set cell shading background to solid white (#FFFFFF) ONLY for cells of a newly created dynamic row."""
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


def _set_paragraph_text(p, text: str) -> None:
    """Set paragraph text while preserving formatting elements, supporting newlines with w:br."""
    for r in p.xpath("./w:r", namespaces=NS):
        for fc in r.xpath("./w:fldChar | ./w:instrText", namespaces=NS):
            r.remove(fc)

    runs = p.xpath("./w:r", namespaces=NS)
    if not runs:
        r = etree.SubElement(p, f"{{{W_NS}}}r")
        runs = [r]

    t_run = None
    for r in runs:
        if r.xpath("./w:t", namespaces=NS):
            t_run = r
            break

    if t_run is None:
        t_run = runs[0]

    for child in list(t_run):
        if etree.QName(child).localname in ("t", "br"):
            t_run.remove(child)

    lines = text.split("\n")
    for idx, line in enumerate(lines):
        if idx > 0:
            etree.SubElement(t_run, f"{{{W_NS}}}br")
        t = etree.SubElement(t_run, f"{{{W_NS}}}t")
        t.text = line
        if line.startswith(" ") or line.endswith(" "):
            t.set(f"{{{W_NS}}}space", "preserve")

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
            direct_text.startswith("STL_")
            or direct_text.startswith("CARA_")
            or direct_text.startswith("PTWAL_")
            or direct_text.startswith("LOGI_")
            or direct_text == "STL_4941/08/2026"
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




def _format_cover_customer_name(name: str) -> str:
    if not name or "\n" in name or len(name) <= 25:
        return name
    words = name.split()
    if len(words) <= 1:
        return name
    mid = len(words) // 2
    best_split = mid
    min_diff = 999
    for i in range(1, len(words)):
        l1 = len(" ".join(words[:i]))
        l2 = len(" ".join(words[i:]))
        diff = abs(l1 - l2)
        if diff < min_diff:
            min_diff = diff
            best_split = i
    line1 = " ".join(words[:best_split])
    line2 = " ".join(words[best_split:])
    return f"{line1}\n{line2}"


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

    # 1. Financial calculations
    calc_res = calculate(proposal.items)
    subtotal = calc_res.subtotal
    vat = calc_res.vat
    total = calc_res.total

    unit_cost = 0.0
    for item in proposal.items:
        if item.unit_price > 0:
            unit_cost = item.unit_price
            break
    if unit_cost == 0.0:
        unit_cost = 500.00

    renewal_amount = proposal.renewal.amount if proposal.renewal.amount is not None else unit_cost

    # Proposal Date
    p_date = proposal.proposal_date
    if not p_date:
        now = date.today()
        p_date = f"{now.day} {now.strftime('%B')} {now.year}"

    norm_customer_name = proposal.display_customer_name
    norm_contact_name = proposal.display_contact_name
    norm_sales_person = proposal.display_sales_person

    print("===== ASATEEL: PROPOSAL DATA =====")
    print(f"REFERENCE_NUMBER: {repr(proposal.reference_no)}")
    print(f"CUSTOMER_NAME:    {repr(proposal.customer.name)}")
    print(f"ATTN_NAME:        {repr(norm_contact_name)}")
    print(f"SALES_PERSON:     {repr(proposal.sales_person)}")
    print(f"DATE:             {repr(p_date)}")
    print(f"UNIT_COST:        {unit_cost:.2f}")
    print(f"SUBTOTAL:         {subtotal:.2f}")
    print(f"VAT:              {vat:.2f}")
    print(f"TOTAL:            {total:.2f}")
    print("==================================")

    # 2. COVER PAGE DYNAMIC FIELDS
    cust_text = _format_cover_customer_name(norm_customer_name)
    n_lines = len(cust_text.split("\n"))

    p1 = root.xpath("//w:body/w:p[1]", namespaces=NS)[0]

    # Adjust DrawingML bodyPr insets, vertical anchoring, and height capacity in cover textboxes to prevent vertical clipping
    for wsp in p1.xpath(".//wps:wsp", namespaces=NS):
        text = " ".join(wsp.xpath(".//w:t/text()", namespaces=NS))
        if any(k in text for k in ["Prepared by", "Roshan", "Ajmal Roshan", "STL_4941", "LOGIVERSE"]):
            for b in wsp.xpath(".//wps:bodyPr", namespaces=NS):
                b.set("tIns", "0")
                b.set("bIns", "0")
                b.set("anchor", "t")
            for ext in wsp.xpath(".//*[@cy]"):
                cy_val = ext.get("cy")
                if cy_val in ["6332", "6336"]:
                    ext.set("cy", "9500")
                elif cy_val in ["1183526", "1271270"]:
                    ext.set("cy", "1450000")

    for a in p1.xpath(".//wp:anchor", namespaces=NS):
        text = " ".join("".join(a.xpath(".//w:t/text()", namespaces=NS)).split())
        if any(k in text for k in ["Prepared by", "Roshan", "Ajmal Roshan", "STL_4941", "LOGIVERSE"]):
            for ext in a.xpath("./wp:extent", namespaces=NS):
                if ext.get("cy") in ["1183526", "1271270"]:
                    ext.set("cy", "1450000")
            for ext in a.xpath(".//a:xfrm/a:ext", namespaces=NS):
                if ext.get("cy") in ["1183526", "1271270"]:
                    ext.set("cy", "1450000")
            for chExt in a.xpath(".//a:xfrm/a:chExt", namespaces=NS):
                if chExt.get("cy") == "6373":
                    chExt.set("cy", "9500")

    # Adjust VML fallback shapes and groups in p1
    for r in p1.xpath(".//v:rect", namespaces=NS):
        style = r.get("style", "")
        if "v-text-anchor:bottom" in style:
            r.set("style", style.replace("v-text-anchor:bottom", "v-text-anchor:top"))
        if "height:6336" in style:
            r.set("style", style.replace("height:6336", "height:9500"))
        elif "height:100.1pt" in style:
            r.set("style", style.replace("height:100.1pt", "height:120pt"))

    for g in p1.xpath(".//v:group", namespaces=NS):
        style = g.get("style", "")
        if "height:93.2pt" in style:
            g.set("style", style.replace("height:93.2pt", "height:120pt"))
        csize = g.get("coordsize", "")
        if "6373" in csize:
            g.set("coordsize", csize.replace("6373", "9500"))

    cover_ps = p1.xpath(".//w:p", namespaces=NS)
    for p in cover_ps:
        p_text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()

        # Cover Reference No
        if "STL_4941" in p_text or (p_text.startswith("STL_") and len(p_text) < 30):
            _set_paragraph_text(p, proposal.reference_no)

        # Cover Date
        elif (
            "25 September 2026" in p_text
            or ("September 2026" in p_text and len(p_text) < 35)
            or bool(p.xpath(".//w:instrText[contains(text(), 'DATE')]", namespaces=NS))
        ):
            _set_paragraph_text(p, p_date)

        # Cover Customer Name (To:)
        elif "LOGIVERSE" in p_text:
            _set_paragraph_text(p, cust_text)

        # Cover To: label
        elif p_text == "To:":
            _sync_to_label_paragraph(p, n_lines)

        # Cover Contact Name (Attn:)
        elif "Aman" in p_text or "Mr. Aman" in p_text:
            _set_paragraph_text(p, norm_contact_name)

        # Cover Prepared by
        elif "Ajmal Roshan" in p_text or "Roshan" in p_text:
            _set_paragraph_text(p, norm_sales_person or "Umarmukthadh N")

    # 3. QUOTATION PAGE DYNAMIC FIELDS
    # Paragraph 4: Greeting ("Dear Mr. Walid,")
    p4_nodes = root.xpath("//w:body/w:p[4]", namespaces=NS)
    if p4_nodes:
        _set_paragraph_text(p4_nodes[0], f"Dear {norm_contact_name or proposal.customer.contact_name},")

    # Paragraph 5: Intro sentence ("We are pleased to submit... M/S AL KHABSH BUTCHERY for 01 vehicles...")
    p5_nodes = root.xpath("//w:body/w:p[5]", namespaces=NS)
    if p5_nodes:
        p5 = p5_nodes[0]
        qty_str = f"{proposal.quantity:02d}" if proposal.quantity < 10 else f"{proposal.quantity}"
        intro_text = (
            f"We are pleased to submit our quotation to M/S {proposal.customer.name} for "
            f"the supply and installation of ASATEEL-approved On-Board Units (OBUs) for {qty_str} "
            f"vehicles, fully compliant with ASATEEL regulations, along with the terms and "
            f"conditions mentioned below:"
        )
        _set_paragraph_text(p5, intro_text)

    # Quotation Table (Table 0)
    tables = root.xpath("//w:tbl", namespaces=NS)
    if tables:
        tbl = tables[0]
        rows = tbl.xpath("./w:tr", namespaces=NS)

        # Product Row 2 (index 1) - Main Item MOQ, Unit Cost, Total
        if len(rows) > 1:
            product_row = rows[1]
            qty_disp = f"{proposal.quantity:02d}" if proposal.quantity < 10 else f"{proposal.quantity}"

            _set_cell_text(product_row, 0, "1", clear_all_extra=True)
            _set_cell_text(product_row, 2, qty_disp, clear_all_extra=True)
            _set_cell_text(product_row, 3, format_money(unit_cost), clear_all_extra=True)
            _set_cell_text(product_row, 4, format_money(subtotal), clear_all_extra=True)

        # Dynamic Row Insertion for Extra Items if any
        main_item_keys = {
            "hardware", "subscription", "360_x_12", "rental_subscription", "pricing",
            "asateel", "asateel_hardware", "asateel_hardware_price", "asateel_pricing", "hardware_price"
        }
        extra_items = [item for item in proposal.items if item.product not in main_item_keys and item.unit_price > 0]
        if extra_items and len(rows) > 1:
            insertion_point = rows[1]
            for idx, item in enumerate(extra_items, start=2):
                new_tr = copy.deepcopy(rows[1])

                trPr = new_tr.xpath("./w:trPr", namespaces=NS)
                if trPr:
                    for trh in trPr[0].xpath("./w:trHeight", namespaces=NS):
                        trPr[0].remove(trh)
                    trh = etree.SubElement(trPr[0], f"{{{W_NS}}}trHeight")
                    trh.set(f"{{{W_NS}}}val", "540")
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

                _set_cell_text(new_tr, 1, desc_text, clear_all_extra=True, bold=is_discount)
                _set_cell_text(new_tr, 2, f"{item.quantity:02d}" if item.quantity < 10 else f"{item.quantity}", clear_all_extra=True)
                _set_cell_text(new_tr, 3, format_money(item.unit_price), clear_all_extra=True)

                if item.optional:
                    tot_str = "Optional"
                elif item.item_type == "discount":
                    tot_str = format_money(abs(line_total(item)))
                else:
                    tot_str = format_money(line_total(item))

                _set_cell_text(new_tr, 4, tot_str, clear_all_extra=True)
                _set_dynamic_row_white_background(new_tr)

                insertion_point.addnext(new_tr)
                insertion_point = new_tr

        # Refresh rows reference
        rows = tbl.xpath("./w:tr", namespaces=NS)

        # Subtotal Row
        if len(rows) > 2:
            _set_cell_text(rows[-3], 4, format_money(subtotal), clear_all_extra=True)

        # VAT 5% Row
        if len(rows) > 3:
            _set_cell_text(rows[-2], 4, format_money(vat), clear_all_extra=True)

        # Total with VAT Row
        if len(rows) > 4:
            _set_cell_text(rows[-1], 4, format_money(total), clear_all_extra=True)

    # Paragraph 6: Renewal Note / NOTE Section
    p6_nodes = root.xpath("//w:body/w:p[6]", namespaces=NS)
    if p6_nodes:
        p6 = p6_nodes[0]
        customer_notes = proposal.customer_facing_notes
        ren_val = format_money(renewal_amount)
        if customer_notes or proposal.renewal.has_multiple:
            from ..note_filter import render_combined_note_section, format_renewal_note_text
            renewal_text = format_renewal_note_text(proposal, default_amount=renewal_amount, template_type="asateel")
            render_combined_note_section(p6, renewal_text, customer_notes, w_ns=W_NS, ns=NS)
        else:
            runs6 = p6.xpath("./w:r", namespaces=NS)
            for r in runs6:
                for t in r.xpath("./w:t", namespaces=NS):
                    if t.text == "xx":
                        t.text = f"{ren_val}"
                        t.set(f"{{{W_NS}}}space", "preserve")
                    elif t.text and t.text.startswith(".00"):
                        t.text = t.text[3:]
                        if not t.text.startswith(" "):
                            t.text = " " + t.text
                        t.set(f"{{{W_NS}}}space", "preserve")

    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def generate(proposal: ProposalData, template_path: Path, output_path: Path) -> Path:
    """Generate an ASATEEL DOCX proposal from the approved master template."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_output = output_path.with_suffix(".tmp.docx")

    ref_num = proposal.reference_no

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



