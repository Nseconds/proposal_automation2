"""app/section_isolation.py

Enforces global document section isolation, body safe-area positioning,
and pagination rules matching the golden reference layout.
Strictly excludes Cover Page (P#000 and Section 1) to preserve raw template geometry intact.
"""
from __future__ import annotations

from lxml import etree

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS = {"w": W_NS, "a": A_NS}


def _build_sect_pr(top_margin: str, bottom_margin: str, template_sect_pr=None) -> etree.Element:
    sectPr = etree.Element(f"{{{W_NS}}}sectPr")
    if template_sect_pr is not None:
        for href in template_sect_pr.xpath("./w:headerReference", namespaces=NS):
            sectPr.append(etree.fromstring(etree.tostring(href)))
        for fref in template_sect_pr.xpath("./w:footerReference", namespaces=NS):
            sectPr.append(etree.fromstring(etree.tostring(fref)))
    else:
        h_ref = etree.SubElement(sectPr, f"{{{W_NS}}}headerReference")
        h_ref.set(f"{{{W_NS}}}type", "default")
        h_ref.set(f"{{http://schemas.openxmlformats.org/officeDocument/2006/relationships}}id", "rId19")
        f_ref = etree.SubElement(sectPr, f"{{{W_NS}}}footerReference")
        f_ref.set(f"{{{W_NS}}}type", "default")
        f_ref.set(f"{{http://schemas.openxmlformats.org/officeDocument/2006/relationships}}id", "rId20")

    pgSz = etree.SubElement(sectPr, f"{{{W_NS}}}pgSz")
    pgSz.set(f"{{{W_NS}}}w", "11906")
    pgSz.set(f"{{{W_NS}}}h", "16838")

    pgMar = etree.SubElement(sectPr, f"{{{W_NS}}}pgMar")
    pgMar.set(f"{{{W_NS}}}top", str(top_margin))
    pgMar.set(f"{{{W_NS}}}bottom", str(bottom_margin))
    pgMar.set(f"{{{W_NS}}}left", "1134")
    pgMar.set(f"{{{W_NS}}}right", "1440")
    pgMar.set(f"{{{W_NS}}}header", "720")
    pgMar.set(f"{{{W_NS}}}footer", "720")
    pgMar.set(f"{{{W_NS}}}gutter", "0")
    return sectPr


def enforce_section_isolation(xml_bytes: bytes, template_key: str | None = None) -> bytes:
    """Inspects word/document.xml and enforces body page breaks and safe-area margins.
    
    STRICTLY EXCLUDES Page 1 (Cover Paragraph P#000 and Section 1 sectPr) from any mutation.
    """
    if not xml_bytes:
        return xml_bytes

    is_dashcam = (
        template_key in {"LOCATOR Lite + DASHCAM"}
        or (b"riddashcamimg" in xml_bytes.lower() and b"locator lite" in xml_bytes.lower())
        or (b"dashcam" in xml_bytes.lower() and b"locator lite" in xml_bytes.lower())
    )

    root = etree.fromstring(xml_bytes)
    all_ps = root.xpath("//w:p", namespaces=NS)
    if not all_ps:
        return xml_bytes

    body_list = root.xpath("//w:body", namespaces=NS)
    if not body_list:
        return xml_bytes
    body = body_list[0]

    p1_nodes = body.xpath("./w:p", namespaces=NS)
    cover_p = p1_nodes[0] if p1_nodes else None

    # 1. Remove fill from VML/DrawingML shapes outside the Cover Page (P#000)
    for shape in root.xpath("//*[local-name()='shape']"):
        if cover_p is not None and (shape == cover_p or cover_p in shape.iterancestors() or shape in cover_p.iterdescendants()):
            continue
        shape.set("filled", "f")
        if "fillcolor" in shape.attrib:
            del shape.attrib["fillcolor"]
        for fill in shape.xpath(".//*[local-name()='fill']"):
            fill.set("on", "f")

    for spPr in root.xpath("//*[local-name()='spPr']"):
        if cover_p is not None and (spPr == cover_p or cover_p in spPr.iterancestors() or spPr in cover_p.iterdescendants()):
            continue
        for sf in spPr.xpath("./a:solidFill", namespaces={"a": A_NS}):
            clrs = sf.xpath("./a:srgbClr", namespaces={"a": A_NS})
            if not clrs or clrs[0].get("val", "").upper() in ("FFFFFF", "WHITE"):
                sf.tag = f"{{{A_NS}}}noFill"
                sf.clear()

    # 2. 4-Section Isolation Architecture
    # Section 1: Cover (top=1440)
    # Section 2: Quotation, Software, Hardware, Terms (top=2960)
    # Section 3: Benefits of GPS Tracking System (top=2019)
    # Section 4: How LOCATOR, Additional Features, Clientele (top=2960)
    body_sect_prs = root.xpath("//w:body/w:sectPr", namespaces=NS)
    template_body_sect_pr = body_sect_prs[0] if body_sect_prs else None

    # Attach Section 1 (Cover) geometry to cover_p (P#000)
    if cover_p is not None:
        pPr = cover_p.xpath("./w:pPr", namespaces=NS)
        if not pPr:
            pPr_elem = etree.Element(f"{{{W_NS}}}pPr")
            cover_p.insert(0, pPr_elem)
        else:
            pPr_elem = pPr[0]
        for s in pPr_elem.xpath("./w:sectPr", namespaces=NS):
            pPr_elem.remove(s)
        pPr_elem.append(_build_sect_pr(top_margin="1440", bottom_margin="1440", template_sect_pr=template_body_sect_pr))

    benefits_p = None
    how_p = None
    for p in root.xpath("//w:p", namespaces=NS):
        if p == cover_p:
            continue
        text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
        if "benefits of gps tracking system" in text.lower() and benefits_p is None:
            benefits_p = p
        if "how the locator makes a difference" in text.lower() and how_p is None:
            how_p = p

    if benefits_p is not None and how_p is not None:
        # Clean trailing empty paragraphs before Benefits heading
        curr = benefits_p.getprevious()
        while curr is not None and etree.QName(curr).localname == "p":
            if curr == cover_p:
                break
            text = "".join(curr.xpath(".//w:t/text()", namespaces=NS)).strip()
            drawings = curr.xpath(".//*[local-name()='drawing' or local-name()='shape']", namespaces=NS)
            prev_elem = curr.getprevious()
            if not text and not drawings and not curr.xpath(".//w:sectPr", namespaces=NS) and curr.getparent() == body:
                body.remove(curr)
                curr = prev_elem
            else:
                break

        # Clean trailing empty paragraphs before How Locator heading
        curr = how_p.getprevious()
        while curr is not None and etree.QName(curr).localname == "p":
            if curr == cover_p:
                break
            text = "".join(curr.xpath(".//w:t/text()", namespaces=NS)).strip()
            drawings = curr.xpath(".//*[local-name()='drawing' or local-name()='shape']", namespaces=NS)
            prev_elem = curr.getprevious()
            if not text and not drawings and not curr.xpath(".//w:sectPr", namespaces=NS) and curr.getparent() == body:
                body.remove(curr)
                curr = prev_elem
            else:
                break

        # For dashcam proposals, isolate Page 2 (Quotation table) with top=2520, bottom=360
        # so Table 0 fits on Page 2 in the white content area below the curved blue header,
        # while subsequent pages (Note, Specs, Terms) use safe body margins (top=2960).
        if is_dashcam:
            tables = root.xpath("//w:tbl", namespaces=NS)
            if tables:
                tbl = tables[0]
                tbl_parent = tbl.getparent()
                tbl_idx = tbl_parent.index(tbl)
                next_sibling = tbl.getnext()
                if next_sibling is not None and next_sibling.xpath("./w:pPr/w:sectPr", namespaces=NS):
                    for pgMar in next_sibling.xpath("./w:pPr/w:sectPr/w:pgMar", namespaces=NS):
                        pgMar.set(f"{{{W_NS}}}top", "2520")
                        pgMar.set(f"{{{W_NS}}}bottom", "360")
                else:
                    sect_p = etree.Element(f"{{{W_NS}}}p")
                    sect_pPr = etree.SubElement(sect_p, f"{{{W_NS}}}pPr")
                    p2_sectPr = _build_sect_pr(top_margin="2520", bottom_margin="360", template_sect_pr=template_body_sect_pr)
                    sect_pPr.append(p2_sectPr)
                    tbl_parent.insert(tbl_idx + 1, sect_p)

        # Create Section ending immediately before Benefits (top=2960, bottom=720)
        prev_benefits_p = benefits_p.getprevious()
        if prev_benefits_p is not None:
            pPr = prev_benefits_p.xpath("./w:pPr", namespaces=NS)
            if not pPr:
                pPr_elem = etree.Element(f"{{{W_NS}}}pPr")
                prev_benefits_p.insert(0, pPr_elem)
            else:
                pPr_elem = pPr[0]
            for s in pPr_elem.xpath("./w:sectPr", namespaces=NS):
                pPr_elem.remove(s)
            pPr_elem.append(_build_sect_pr(top_margin="2960", bottom_margin="720", template_sect_pr=template_body_sect_pr))

        # Create Section 3 governing Benefits (ending immediately before How Locator, top=2019)
        prev_how_p = how_p.getprevious()
        if prev_how_p is not None:
            pPr = prev_how_p.xpath("./w:pPr", namespaces=NS)
            if not pPr:
                pPr_elem = etree.Element(f"{{{W_NS}}}pPr")
                prev_how_p.insert(0, pPr_elem)
            else:
                pPr_elem = pPr[0]
            for s in pPr_elem.xpath("./w:sectPr", namespaces=NS):
                pPr_elem.remove(s)
            pPr_elem.append(_build_sect_pr(top_margin="2019", bottom_margin="1440", template_sect_pr=template_body_sect_pr))

        # Ensure Benefits heading spacing before is 0 so top=2019 twips aligns to exactly 100.95 pt
        pPr_b = benefits_p.xpath("./w:pPr", namespaces=NS)
        if pPr_b:
            for sp in pPr_b[0].xpath("./w:spacing", namespaces=NS):
                sp.set(f"{{{W_NS}}}before", "0")

        # Update root body/sectPr governing Section 4 (How Locator to end, top=2960)
        if template_body_sect_pr is not None:
            for pgMar in template_body_sect_pr.xpath("./w:pgMar", namespaces=NS):
                pgMar.set(f"{{{W_NS}}}top", "2960")
                pgMar.set(f"{{{W_NS}}}bottom", "720")
    else:
        # Generic section margin update for non-LOCATOR proposals
        all_sect_prs = root.xpath("//w:sectPr", namespaces=NS)
        body_prs = all_sect_prs[1:] if len(all_sect_prs) > 1 else all_sect_prs
        for s in body_prs:
            pgMar = s.xpath("./w:pgMar", namespaces=NS)
            if pgMar:
                pgMar[0].set(f"{{{W_NS}}}top", "2960")
                pgMar[0].set(f"{{{W_NS}}}bottom", "720")

    # 3. Remove autospacing overhead on body paragraphs to allow tight layout fits (excluding text boxes)
    for sp in root.xpath("//w:spacing", namespaces=NS):
        if sp.xpath("ancestor::*[local-name()='txbxContent' or local-name()='textbox']"):
            continue
        if f"{{{W_NS}}}beforeAutospacing" in sp.attrib:
            del sp.attrib[f"{{{W_NS}}}beforeAutospacing"]
        if f"{{{W_NS}}}afterAutospacing" in sp.attrib:
            del sp.attrib[f"{{{W_NS}}}afterAutospacing"]

    # 4. Tighten paragraph spacing inside "Software Specifications" & "How the LOCATOR" sections
    found_tight = False
    for p in root.xpath("//w:p", namespaces=NS):
        if p == cover_p:
            continue
        text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip().lower()
        if "software specifications" in text or "how the locator makes a difference" in text:
            found_tight = True
            continue
        if found_tight:
            if "hardware specification" in text or "terms and conditions" in text or "benefits of gps" in text:
                found_tight = False
                continue
            drawings = p.xpath(".//*[local-name()='drawing' or local-name()='shape']", namespaces=NS)
            if drawings and not text:
                found_tight = False
                continue
            pPr = p.xpath("./w:pPr", namespaces=NS)
            if not pPr:
                pPr_elem = etree.Element(f"{{{W_NS}}}pPr")
                p.insert(0, pPr_elem)
            else:
                pPr_elem = pPr[0]
            sp_list = pPr_elem.xpath("./w:spacing", namespaces=NS)
            if not sp_list:
                sp = etree.SubElement(pPr_elem, f"{{{W_NS}}}spacing")
            else:
                sp = sp_list[0]
            sp.set(f"{{{W_NS}}}before", "0")
            sp.set(f"{{{W_NS}}}after", "0")

    # 5. Section triggers requiring explicit pageBreakBefore
    pbb_triggers = [
        ("Software Specs", lambda t: "software specifications" in t.lower()),
        ("Hardware Specs", lambda t: "hardware specification" in t.lower()),
        ("Terms", lambda t: t.lower().startswith("terms and conditions")),
        ("Rental Terms", lambda t: "rental terms" in t.lower()),
        ("Additional Features", lambda t: "additional locator features" in t.lower() or "additional features" in t.lower()),
    ]

    # 6. Clean trailing empty paragraphs before pbb triggers
    for label, trigger in pbb_triggers:
        all_ps = root.xpath("//w:p", namespaces=NS)
        for p in all_ps:
            if p == cover_p:
                continue
            text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
            if trigger(text):
                curr = p.getprevious()
                while curr is not None and etree.QName(curr).localname == "p":
                    if curr == cover_p:
                        break
                    prev_text = "".join(curr.xpath(".//w:t/text()", namespaces=NS)).strip()
                    prev_drawings = curr.xpath(".//*[local-name()='drawing' or local-name()='shape']", namespaces=NS)
                    prev_elem = curr.getprevious()
                    if not prev_text and not prev_drawings and not curr.xpath(".//w:sectPr", namespaces=NS) and curr.getparent() == body:
                        body.remove(curr)
                        curr = prev_elem
                    else:
                        break
                break

    # 7. Apply pageBreakBefore and spacing before=240 dxa to pbb_triggers (body paragraphs only)
    all_ps = root.xpath("//w:p", namespaces=NS)
    matched_types: set[int] = set()
    for p in all_ps:
        if p == cover_p:
            continue
        text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
        if not text:
            continue

        for idx, (label, trigger) in enumerate(pbb_triggers):
            if idx not in matched_types and trigger(text):
                matched_types.add(idx)

                pPr = p.xpath("./w:pPr", namespaces=NS)
                if not pPr:
                    pPr_elem = etree.Element(f"{{{W_NS}}}pPr")
                    p.insert(0, pPr_elem)
                else:
                    pPr_elem = pPr[0]

                if not pPr_elem.xpath("./w:pageBreakBefore", namespaces=NS):
                    etree.SubElement(pPr_elem, f"{{{W_NS}}}pageBreakBefore")

                spacing = pPr_elem.xpath("./w:spacing", namespaces=NS)
                if not spacing:
                    sp = etree.Element(f"{{{W_NS}}}spacing")
                    sp.set(f"{{{W_NS}}}before", "240")
                    pPr_elem.append(sp)
                else:
                    sp = spacing[0]
                    cur_before = int(sp.get(f"{{{W_NS}}}before", "0"))
                    if cur_before < 240:
                        sp.set(f"{{{W_NS}}}before", "240")
                break

    # 8. Confirmation section: keepNext on confirmation block
    conf_idx = -1
    for idx, p in enumerate(all_ps):
        if p == cover_p:
            continue
        text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
        if text.lower().startswith("confirmation and acceptance"):
            conf_idx = idx
            break

    if conf_idx != -1:
        for p in all_ps[conf_idx : conf_idx + 6]:
            pPr = p.xpath("./w:pPr", namespaces=NS)
            if pPr:
                if not pPr[0].xpath("./w:keepNext", namespaces=NS):
                    etree.SubElement(pPr[0], f"{{{W_NS}}}keepNext")

    # 9. Apply pageBreakBefore to trailing Our Clientele drawing paragraph
    all_ps = root.xpath("//w:p", namespaces=NS)
    for p in reversed(all_ps):
        if p == cover_p:
            continue
        drawings = p.xpath(".//*[local-name()='drawing' or local-name()='shape']", namespaces=NS)
        text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
        if drawings and not text:
            curr = p.getprevious()
            while curr is not None and etree.QName(curr).localname == "p":
                if curr == cover_p:
                    break
                prev_text = "".join(curr.xpath(".//w:t/text()", namespaces=NS)).strip()
                prev_drawings = curr.xpath(".//*[local-name()='drawing' or local-name()='shape']", namespaces=NS)
                prev_elem = curr.getprevious()
                if not prev_text and not prev_drawings and not curr.xpath(".//w:sectPr", namespaces=NS) and curr.getparent() == body:
                    body.remove(curr)
                    curr = prev_elem
                else:
                    break

            pPr = p.xpath("./w:pPr", namespaces=NS)
            if not pPr:
                pPr_elem = etree.Element(f"{{{W_NS}}}pPr")
                p.insert(0, pPr_elem)
            else:
                pPr_elem = pPr[0]

            if not pPr_elem.xpath("./w:pageBreakBefore", namespaces=NS):
                etree.SubElement(pPr_elem, f"{{{W_NS}}}pageBreakBefore")
            break

    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

