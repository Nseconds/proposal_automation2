# Proposal Automation — Working Phase 1 Project

This package is the current working foundation for the proposal automation project.

## Current working scope

- Gradio local frontend
- Fixed quotation-format parser
- Pydantic proposal models
- Deterministic calculation engine
- LOCATOR Lite document adapter
- Dynamic extra quotation rows
- Optional-item handling
- Discount-item handling
- Renewal amount handling
- DOCX generation
- PDF generation using Microsoft Word COM on Windows when available, with LibreOffice fallback
- All 7 original DOCX templates preserved in `templates/raw/`
- All 7 correct-layout reference PDFs preserved in `templates/reference/`
- LOCATOR Lite working master in `templates/masters/`
- A-to-Z project documentation in `docs/`

## Intentionally not implemented yet

- External LLM/AI integration
- SQL/database
- Remaining six template adapters
- Dashcam dynamic image insertion
- Automatic reference serial-number management
- Full visual QA automation

## Run

Windows:

```powershell
.\start.bat
```

Or:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

The application opens a local Gradio UI.

## Important template rule

Never modify files under `templates/raw/` or `templates/reference/`.

The reference PDFs are the visual source of truth. The DOCX files are the editable source templates.

## Next implementation step

Complete template-safe targeted editing for LOCATOR Lite, validate generated PDF layout against `templates/reference/LOCATOR Lite.pdf`, then generalize the approach to the other six templates.
