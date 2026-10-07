import pymupdf
from pathlib import Path
import pytest

from app.config import TEMPLATE_MAP
from app.pdf_page_assembler import _get_clean_clientele_asset


@pytest.mark.parametrize("template_key", list(TEMPLATE_MAP.keys()))
def test_global_white_box_regression(template_key):
    """Verify clean clientele asset for each template retains its original blue footer and contains zero vector rectangle artifacts."""
    clean_asset_path = _get_clean_clientele_asset(template_key=template_key)
    assert clean_asset_path.exists(), f"Clean asset PDF for {template_key} does not exist at {clean_asset_path}"

    doc = pymupdf.open(clean_asset_path)
    assert len(doc) >= 1, f"Expected at least 1 page in clean asset PDF for {template_key}"

    page = doc[0]
    page_rect = page.rect
    assert abs(page_rect.width - 595.32) < 2.0, f"{template_key} asset width expected ~595.32 pt, got {page_rect.width}"
    assert abs(page_rect.height - 841.92) < 2.0, f"{template_key} asset height expected ~841.92 pt, got {page_rect.height}"

    # Sample pixel color in former text region at pt (500, 827) and bottom edge pt (500, 840)
    pix = page.get_pixmap(dpi=150)
    scale = 150 / 72.0
    px = int(500 * scale)
    py = int(827 * scale)
    py_edge = int(840 * scale)
    c_rgb = pix.pixel(px, py)[:3]
    c_edge = pix.pixel(px, py_edge)[:3]

    # Verify original blue footer background is preserved (Blue channel > 180, Red channel < 50)
    assert c_rgb[2] > 180 and c_rgb[0] < 50, (
        f"Expected original blue footer color in {template_key} asset at (500, 827), got RGB {c_rgb}"
    )
    assert c_edge[2] > 180 and c_edge[0] < 50, (
        f"Expected original blue footer color at bottom edge of {template_key} asset at (500, 840), got RGB {c_edge}"
    )

    # Verify vector drawings on final page do not contain any white box or outline rectangles
    drawings = page.get_drawings()
    assert len(drawings) == 0, f"Expected 0 vector drawings on final Clientele page of {template_key}, got {len(drawings)}: {drawings}"

    doc.close()

