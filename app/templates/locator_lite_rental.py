from __future__ import annotations

from datetime import date
import copy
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
    """Safely update cell text and clear all extra runs to prevent run concatenation bugs (e.g. 80 + 0 -> 800)."""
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


def _set_paragraph_text(p, text: str) -> None:
    # Remove any field code elements (w:fldChar, w:instrText) to prevent corrupted field rendering
    for r in p.xpath("./w:r", namespaces=NS):
        for fc in r.xpath("./w:fldChar | ./w:instrText", namespaces=NS):
            r.remove(fc)

    runs = p.xpath("./w:r", namespaces=NS)
    if not runs:
        r = etree.SubElement(p, f"{{{W_NS}}}r")
        t = etree.SubElement(r, f"{{{W_NS}}}t")
        t.text = text
        if text.startswith(" ") or text.endswith(" "):
            t.set(f"{{{W_NS}}}space", "preserve")
        return

    # Find run with w:t
    t_run = None
    for r in runs:
        if r.xpath("./w:t", namespaces=NS):
            t_run = r
            break

    if t_run is None:
        t_run = runs[0]
        t = etree.SubElement(t_run, f"{{{W_NS}}}t")
        t.text = text
    else:
        t_nodes = t_run.xpath("./w:t", namespaces=NS)
        t_nodes[0].text = text

    if text.startswith(" ") or text.endswith(" "):
        t_nodes = t_run.xpath("./w:t", namespaces=NS)
        if t_nodes:
            t_nodes[0].set(f"{{{W_NS}}}space", "preserve")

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
            or direct_text == "CARA_4763/04/2025"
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


def _update_document_xml(xml_bytes: bytes, proposal: ProposalData) -> bytes:
    root = etree.fromstring(xml_bytes)

    # 1. Financial calculation
    calc_res = calculate(proposal.items)
    subtotal = calc_res.subtotal
    vat = calc_res.vat
    total = calc_res.total

    unit_cost = 0.0
    for item in proposal.items:
        if item.unit_price > 0:
            unit_cost = item.unit_price
            break

    renewal_amount = proposal.renewal.amount if proposal.renewal.amount is not None else unit_cost

    # Date formatting
    p_date = proposal.proposal_date
    if not p_date:
        now = date.today()
        p_date = f"{now.day:02d} {now.strftime('%B')} {now.year}"

    # Debug log
    print("===== LOCATOR LITE RENTAL: PROPOSAL DATA =====")
    print(f"REFERENCE_NUMBER: {repr(proposal.reference_no)}")
    print(f"CUSTOMER_NAME:    {repr(proposal.customer.name)}")
    print(f"CONTACT_NAME:     {repr(proposal.customer.contact_name)}")
    print(f"SALES_PERSON:     {repr(proposal.sales_person)}")
    print(f"DATE:             {repr(p_date)}")
    print("===============================================")

    norm_customer_name = proposal.display_customer_name
    norm_contact_name = proposal.display_contact_name
    norm_sales_person = proposal.display_sales_person

    # 2. COVER PAGE DYNAMIC FIELDS (STRICTLY SCOPED TO COVER TEXTBOXES IN P1)
    p1 = root.xpath("//w:body/w:p[1]", namespaces=NS)[0]
    cover_ps = p1.xpath(".//w:p", namespaces=NS)
    for p in cover_ps:
        p_text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()

        # Cover Reference No
        if "CARA_4763" in p_text or (p_text.startswith("CARA_") and len(p_text) < 30):
            _set_paragraph_text(p, proposal.reference_no)

        # Cover Date
        elif (
            "25 September 2026" in p_text
            or ("September 2026" in p_text and len(p_text) < 35)
            or bool(p.xpath(".//w:instrText[contains(text(), 'DATE')]", namespaces=NS))
        ):
            _set_paragraph_text(p, p_date)

        # Cover Customer Name (To:)
        elif "CARA JEWELLERS FZC" in p_text or "CARA JEWELLERS" in p_text:
            _set_paragraph_text(p, norm_customer_name)

        # Cover Contact Name (Attn:)
        elif "Amrish" in p_text:
            _set_paragraph_text(p, norm_contact_name)

        # Cover Prepared by
        elif "Ajmal Roshan" in p_text or "Roshan" in p_text:
            _set_paragraph_text(p, norm_sales_person)

    # 3. QUOTATION PAGE DYNAMIC FIELDS
    # Paragraph 4: Greeting ("Dear Mr. Amrish,")
    p4 = root.xpath("//w:body/w:p[4]", namespaces=NS)[0]
    for t in p4.xpath(".//w:t", namespaces=NS):
        if "Dear" in t.text:
            t.text = f"Dear {norm_contact_name or proposal.customer.contact_name},"

    # Paragraph 5: Intro sentence ("We are pleased to submit... M/S CARA JEWELLERS FZC for 03 vehicles...")
    p5 = root.xpath("//w:body/w:p[5]", namespaces=NS)[0]
    runs5 = p5.xpath("./w:r", namespaces=NS)
    if len(runs5) >= 3:
        # Run 1 is "We are pleased to submit..." -> LEAVE UNTOUCHED
        # Run 2 is customer name -> "M/S {proposal.customer.name}"
        t2 = runs5[1].xpath("./w:t", namespaces=NS)
        if t2:
            t2[0].text = f"M/S {proposal.customer.name}"
        # Run 3 is vehicle count -> " for {proposal.quantity} vehicles..."
        t3 = runs5[2].xpath("./w:t", namespaces=NS)
        if t3:
            qty_str = f"{proposal.quantity:02d}" if proposal.quantity < 10 else f"{proposal.quantity}"
            t3[0].text = re.sub(r"\d+ vehicles", f"{qty_str} vehicles", t3[0].text)

    # Quotation Table (Table 1)
    tables = root.xpath("//w:tbl", namespaces=NS)
    if tables:
        tbl = tables[0]
        rows = tbl.xpath("./w:tr", namespaces=NS)

        # Product Row 2 (index 1) - Main Item MOQ, Unit Cost, Total
        if len(rows) > 1:
            product_row = rows[1]
            qty_disp = f"{proposal.quantity:02d}" if proposal.quantity < 10 else f"{proposal.quantity}"
            _set_cell_text(product_row, 2, qty_disp, clear_all_extra=True)
            _set_cell_text(product_row, 3, format_money(unit_cost), clear_all_extra=True)
            _set_cell_text(product_row, 4, format_money(subtotal), clear_all_extra=True)

        # Dynamic Row Insertion for Extra Items (Driver ID, Immobilizer, Dashcam, Discount, etc.)
        main_item_keys = {"hardware", "subscription", "360_x_12", "rental_subscription"}
        extra_items = [item for item in proposal.items if item.product not in main_item_keys and item.unit_price > 0]
        if extra_items and len(rows) > 1:
            insertion_point = rows[1]
            for idx, item in enumerate(extra_items, start=2):
                new_tr = copy.deepcopy(rows[1])

                # Set minimum row height and cantSplit
                trPr = new_tr.xpath("./w:trPr", namespaces=NS)
                if trPr:
                    for trh in trPr[0].xpath("./w:trHeight", namespaces=NS):
                        trPr[0].remove(trh)
                    trh = etree.SubElement(trPr[0], f"{{{W_NS}}}trHeight")
                    trh.set(f"{{{W_NS}}}val", "540")
                    trh.set(f"{{{W_NS}}}hRule", "atLeast")
                    if not trPr[0].xpath("./w:cantSplit", namespaces=NS):
                        etree.SubElement(trPr[0], f"{{{W_NS}}}cantSplit")

                # SN column (col index 0)
                _set_cell_text(new_tr, 0, f"{idx}", clear_all_extra=True)

                # Description column (col index 1)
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

                # Quantity column (col index 2)
                _set_cell_text(new_tr, 2, f"{item.quantity:02d}" if item.quantity < 10 else f"{item.quantity}", clear_all_extra=True)

                # Unit Cost column (col index 3)
                _set_cell_text(new_tr, 3, format_money(item.unit_price), clear_all_extra=True)

                # Line Total column (col index 4)
                if item.optional:
                    tot_str = "Optional"
                elif item.item_type == "discount":
                    tot_str = format_money(abs(line_total(item)))
                else:
                    tot_str = format_money(line_total(item))

                _set_cell_text(new_tr, 4, tot_str, clear_all_extra=True)

                # Set dynamic product/service row background to solid white (#FFFFFF) ONLY
                _set_dynamic_row_white_background(new_tr)

                insertion_point.addnext(new_tr)
                insertion_point = new_tr

        # Refresh rows reference after dynamic row insertion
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
        ren_val = int(renewal_amount) if int(renewal_amount) == renewal_amount else format_money(renewal_amount)
        if customer_notes:
            from ..note_filter import render_combined_note_section
            ren_display = f"{ren_val}.00" if isinstance(ren_val, int) else str(ren_val)
            renewal_text = f"Annual Subscription charges from Second year onwards will be AED{ren_display} (plus VAT) per vehicle per year."
            render_combined_note_section(p6, renewal_text, customer_notes, w_ns=W_NS, ns=NS)
        else:
            runs6 = p6.xpath("./w:r", namespaces=NS)
            for r in runs6:
                for t in r.xpath("./w:t", namespaces=NS):
                    if t.text == "xx":
                        t.text = str(ren_val)

    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def generate(proposal: ProposalData, template_path: Path, output_path: Path) -> Path:
    """Generate a LOCATOR Lite Rental DOCX proposal from the audited master template."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_output = output_path.with_suffix(".tmp.docx")

    ref_num = proposal.reference_no

    with zipfile.ZipFile(template_path, "r") as zin, zipfile.ZipFile(temp_output, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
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
            zout.writestr(item, data)

    if output_path.exists():
        output_path.unlink()
    temp_output.replace(output_path)
    return output_path
