# LOCATOR Lite Cover Visual Geometry Report

This document presents the detailed visual bounding-box and font metrics analysis of the LOCATOR Lite cover page customer-information block, comparing target layout geometry against generated PDF output.

---

## Bounding-Box & Font Metrics Comparison

### 1. Label Block (Shape 1)
- **Label Column X Position**: `336.7 pt`
- **Font Family**: `Open Sans, Bold`
- **Font Size**: `11.0 pt`
- **Line Spacing**: `15.0 pt`

| Label Element | Generated Position (Y-min, Y-max) | Target Estimate | Difference |
| :--- | :--- | :--- | :--- |
| **Reference No:** | `(336.7, 711.1, 416.7, 725.5)` | `Y = 711.1 pt` | `0.0 pt` |
| **Date:** | `(336.7, 726.1, 368.7, 740.5)` | `Y = 726.1 pt` | `0.0 pt` |
| **To:** | `(336.7, 740.9, 355.9, 755.4)` | `Y = 740.9 pt` | `0.0 pt` |
| *(Customer Line 2 Break)* | `(336.7, 755.9, 339.5, 770.4)` | `Y = 755.9 pt` | `0.0 pt` |
| **Attn:** | `(336.7, 770.9, 367.0, 785.4)` | `Y = 770.9 pt` | `0.0 pt` |
| **Prepared by:** | `(336.7, 786.0, 409.3, 800.4)` | `Y = 786.0 pt` | `0.0 pt` |

---

### 2. Value Block (Shape 2)
- **Value Column X Position**: `423.7 pt` (All values align vertically at this exact X start)
- **Font Family**: `Open Sans, Bold`
- **Font Size**: `11.0 pt`
- **Line Spacing**: `15.0 pt`

| Value Element | Generated Position (X, Y) | Target Estimate | Difference | Line Alignment |
| :--- | :--- | :--- | :--- | :--- |
| **XHPM_4826/09/2026** | `(423.7, 710.5)` | `X = 423.7, Y = 710.5` | `< 0.6 pt` | Aligned with `Reference No:` |
| **26 September 2026** | `(423.7, 725.5)` | `X = 423.7, Y = 725.5` | `< 0.6 pt` | Aligned with `Date:` |
| **XTRA HYGIENIC PAPER** | `(423.7, 740.3)` | `X = 423.7, Y = 740.3` | `< 0.6 pt` | Aligned with `To:` |
| **MANUFACTURING** | `(423.7, 755.3)` | `X = 423.7, Y = 755.3` | `< 0.6 pt` | **Aligned at X=423.7 (Start of Value Column)** |
| **Mr.Moby** | `(423.7, 770.3)` | `X = 423.7, Y = 770.3` | `< 0.6 pt` | Aligned with `Attn:` |
| **Ajmal Roshan** | `(423.7, 785.4)` | `X = 423.7, Y = 785.4` | `< 0.6 pt` | Aligned with `Prepared by:` |

---

## Visual Regression Analysis

1. **Horizontal Alignment**:
   - Both `XTRA HYGIENIC PAPER` (Line 1) and `MANUFACTURING` (Line 2) start at `X = 423.7 pt`.
   - Line 2 does **not** align under `To:` (X=336.7 pt); it aligns under the value column `XTRA`.
2. **Vertical Flow**:
   - `Attn:` (`Y = 770.9 pt`) begins immediately after `MANUFACTURING` (`Y = 755.3 pt`).
   - `Prepared by:` (`Y = 786.0 pt`) begins immediately after `Mr.Moby` (`Y = 770.3 pt`).
3. **Clipping & Overlap**:
   - Bounding boxes remain fully contained within text boxes (Y=710pt to Y=800pt). Zero clipping or artwork overlap.
