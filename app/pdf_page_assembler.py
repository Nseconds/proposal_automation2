from __future__ import annotations

import re
from pathlib import Path

import pymupdf

from .config import ROOT, TEMPLATE_MAP


def _get_clean_clientele_asset(template_key: str = "LOCATOR Lite") -> Path:
    template_info = TEMPLATE_MAP.get(template_key, TEMPLATE_MAP["LOCATOR Lite"])
    ref_rel = template_info.get("reference_pdf", "templates/reference/LOCATOR Lite - Copy (1).pdf")
    ref_pdf = ROOT / ref_rel

    slug = template_key.lower().replace(" ", "_").replace("(", "").replace(")", "")
    clean_asset_path = ROOT / "assets" / "company" / f"our_clientele_clean_{slug}.pdf"
    if clean_asset_path.exists():
        return clean_asset_path

    clean_asset_path.parent.mkdir(parents=True, exist_ok=True)
    if not ref_pdf.exists():
        raise FileNotFoundError(f"Canonical reference PDF not found at {ref_pdf}")

    ref_doc = pymupdf.open(ref_pdf)
    last_page_idx = len(ref_doc) - 1

    clean_doc = pymupdf.open()
    clean_doc.insert_pdf(ref_doc, from_page=last_page_idx, to_page=last_page_idx)
    page = clean_doc[0]

    # 1. Remove reference text blocks cleanly, filling with sampled background color to prevent white box artifacts
    pix = page.get_pixmap(dpi=150)
    scale = 150 / 72.0
    blocks = page.get_text("blocks")
    for b in blocks:
        text_content = b[4]
        if any(kw in text_content for kw in ["CARA", "Ref No", "TC_", "STL_", "XHPM_", "TW_"]):
            line_rect = pymupdf.Rect(b[:4])
            sample_x = max(0, int((line_rect.x0 - 10) * scale))
            sample_y = int((line_rect.y0 + line_rect.height / 2) * scale)
            c_rgb = pix.pixel(sample_x, sample_y)
            bg_fill = (c_rgb[0] / 255.0, c_rgb[1] / 255.0, c_rgb[2] / 255.0)
            page.add_redact_annot(line_rect, text="", fill=bg_fill)
    page.apply_redactions()

    # 2. Eliminate the embedded white box inside the footer banner image asset
    for img_info in page.get_images():
        xref = img_info[0]
        base_img = clean_doc.extract_image(xref)
        w, h = base_img["width"], base_img["height"]
        if w > 1000 and 150 < h < 400:
            import io
            import numpy as np
            from PIL import Image

            pil_img = Image.open(io.BytesIO(base_img["image"])).convert("RGBA")
            arr = np.array(pil_img)

            sub_right = arr[int(h * 0.7):, int(w * 0.6):, :3]
            white_mask = (sub_right[:, :, 0] > 220) & (sub_right[:, :, 1] > 220) & (sub_right[:, :, 2] > 220)

            if white_mask.sum() > 50:
                sample_y = int(h * 0.85)
                sample_x = int(w * 0.20)
                blue_pixel = arr[sample_y, sample_x].copy()

                arr[int(h * 0.7):, int(w * 0.6):, :3][white_mask] = blue_pixel[:3]
                if arr.shape[2] == 4:
                    arr[int(h * 0.7):, int(w * 0.6):, 3][white_mask] = 255

                fixed_pil_img = Image.fromarray(arr)
                img_byte_arr = io.BytesIO()
                fixed_pil_img.save(img_byte_arr, format="PNG")
                page.replace_image(xref, stream=img_byte_arr.getvalue())

    clean_doc.save(str(clean_asset_path), garbage=4, deflate=True)
    clean_doc.close()
    ref_doc.close()
    return clean_asset_path


def assemble_pdf_page(
    generated_pdf_path: Path,
    template_key: str = "LOCATOR Lite",
    reference_no: str | None = None,
) -> Path:
    """Assembles the final customer-facing PDF by inserting the clean static approved 'Our Clientele' page

    directly. Preserves preceding pages (1..N-1) untouched and validates final page dimensions.
    Ensures NO reference number, dynamic proposal info, or white masking boxes appear on the final page.
    """
    if not generated_pdf_path.exists():
        raise FileNotFoundError(f"Generated PDF not found: {generated_pdf_path}")

    clean_asset_path = _get_clean_clientele_asset(template_key=template_key)

    doc = pymupdf.open(generated_pdf_path)
    total_pages = len(doc)
    if total_pages == 0:
        return generated_pdf_path

    clean_static_doc = pymupdf.open(clean_asset_path)
    ref_clientele_page = clean_static_doc[0]
    ref_rect = ref_clientele_page.rect

    # Inspect last page content to determine if it is an empty/trailing template page
    last_page = doc[-1]
    last_text = last_page.get_text().strip().lower()

    body_keywords = [
        "how the locator", "additional locator", "benefits of gps", "confirmation and acceptance",
        "terms and conditions", "hardware specification", "software specifications",
        "quotation", "proposal for"
    ]

    has_body_content = any(kw in last_text for kw in body_keywords)

    if not has_body_content:
        # Delete empty trailing template page (page N)
        doc.delete_page(total_pages - 1)

    # Insert the clean static approved PDF page directly (no runtime redaction/overlay)
    doc.insert_pdf(clean_static_doc)

    # Validate final page dimensions match reference page dimensions (A4 standard: 595.32 x 841.92 pt)
    final_page = doc[-1]
    final_rect = final_page.rect

    width_diff = abs(final_rect.width - ref_rect.width)
    height_diff = abs(final_rect.height - ref_rect.height)
    if width_diff > 2.0 or height_diff > 2.0:
        clean_static_doc.close()
        doc.close()
        raise ValueError(
            f"Page dimension mismatch! Expected ({ref_rect.width:.2f} x {ref_rect.height:.2f}), got ({final_rect.width:.2f} x {final_rect.height:.2f})"
        )

    temp_pdf = generated_pdf_path.with_suffix(".assembled.tmp.pdf")
    doc.save(str(temp_pdf), garbage=4, deflate=True)

    clean_static_doc.close()
    doc.close()

    if temp_pdf.exists():
        temp_pdf.replace(generated_pdf_path)

    return generated_pdf_path
