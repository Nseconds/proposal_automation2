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


def enforce_section_isolation(xml_bytes: bytes) -> bytes:
    """Inspects word/document.xml and enforces body page breaks and safe-area margins.
    
    STRICTLY EXCLUDES Page 1 (Cover Paragraph P#000 and Section 1 sectPr) from any mutation.
    """
    if not xml_bytes:
        return xml_bytes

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

    # 2. Update sectPr for BODY sections only (skip section 0 / cover section)
    all_sect_prs = root.xpath("//w:sectPr", namespaces=NS)
    if len(all_sect_prs) > 1:
        body_sect_prs = all_sect_prs[1:]
    else:
        body_sect_prs = all_sect_prs

    for s in body_sect_prs:
        pgMar = s.xpath("./w:pgMar", namespaces=NS)
        if pgMar:
            pgMar[0].set(f"{{{W_NS}}}top", "2960")
            pgMar[0].set(f"{{{W_NS}}}bottom", "720")

    # 3. Remove autospacing overhead on body paragraphs to allow tight layout fits
    for sp in root.xpath("//w:spacing", namespaces=NS):
        if f"{{{W_NS}}}beforeAutospacing" in sp.attrib:
            del sp.attrib[f"{{{W_NS}}}beforeAutospacing"]
        if f"{{{W_NS}}}afterAutospacing" in sp.attrib:
            del sp.attrib[f"{{{W_NS}}}afterAutospacing"]

    # 4. Tighten paragraph spacing inside "How the LOCATOR" section
    found_how = False
    for p in root.xpath("//w:p", namespaces=NS):
        if p == cover_p:
            continue
        text = "".join(p.xpath(".//w:t/text()", namespaces=NS)).strip()
        if text.lower().startswith("how the locator makes a difference"):
            found_how = True
            continue
        if found_how:
            drawings = p.xpath(".//*[local-name()='drawing' or local-name()='shape']", namespaces=NS)
            if drawings and not text:
                found_how = False
                continue
            pPr = p.xpath("./w:pPr", namespaces=NS)
            if pPr:
                for sp in pPr[0].xpath("./w:spacing", namespaces=NS):
                    sp.set(f"{{{W_NS}}}before", "40")
                    sp.set(f"{{{W_NS}}}after", "40")

    # 5. Section triggers requiring explicit pageBreakBefore
    pbb_triggers = [
        ("Software Specs", lambda t: "software specifications" in t.lower()),
        ("Hardware Specs", lambda t: "hardware specification" in t.lower()),
        ("Terms", lambda t: t.lower().startswith("terms and conditions")),
        ("Benefits", lambda t: "benefits of gps tracking system" in t.lower()),
        ("How Locator", lambda t: "how the locator makes a difference" in t.lower()),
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
                    if not prev_text and not prev_drawings and curr.getparent() == body:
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
                if not prev_text and not prev_drawings and curr.getparent() == body:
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
