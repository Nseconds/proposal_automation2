from __future__ import annotations

import json
from pathlib import Path
from zipfile import ZipFile
from lxml import etree
from docx import Document

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "templates" / "raw"
REF = ROOT / "templates" / "reference"
OUT = ROOT / "docs" / "template_audit" / "audit_snapshot.json"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
WP_NS = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
NS = {"w": W_NS, "wp": WP_NS}


def audit_docx(path: Path) -> dict:
    doc = Document(path)
    tables = len(doc.tables)
    paragraphs = len(doc.paragraphs)
    fonts = set()
    for p in doc.paragraphs:
        for r in p.runs:
            if r.font.name:
                fonts.add(r.font.name)
    with ZipFile(path) as zf:
        xml_names = [n for n in zf.namelist() if n.startswith("word/") and n.endswith(".xml")]
        xml_blob = b"\n".join(zf.read(n) for n in xml_names)
        root = etree.fromstring(b"<root>" + xml_blob + b"</root>") if False else None
        main_xml = etree.fromstring(zf.read("word/document.xml"))
        vml_shapes = len(main_xml.xpath(".//v:shape", namespaces={"v": "urn:schemas-microsoft-com:vml"}))
        anchors = len(main_xml.xpath(".//wp:anchor", namespaces=NS))
    return {
        "docx": str(path.relative_to(ROOT)),
        "reference_pdf": str((REF / (path.stem + ".pdf")).relative_to(ROOT)),
        "tables": tables,
        "paragraphs": paragraphs,
        "fonts": sorted(fonts),
        "vml_shapes_in_document_xml": vml_shapes,
        "drawingml_anchors_in_document_xml": anchors,
    }


pairs = []
for docx in sorted(RAW.glob("*.docx")):
    pdf = REF / f"{docx.stem}.pdf"
    pairs.append(audit_docx(docx))

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps({"pairs": pairs}, indent=2), encoding="utf-8")
print(f"Wrote {OUT}")
