from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path


def _find_soffice() -> str | None:
    env_path = os.getenv("LIBREOFFICE_PATH")
    if env_path and Path(env_path).exists():
        return env_path

    candidates = [
        shutil.which("soffice"),
        shutil.which("libreoffice"),
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    return None


def _convert_with_word(docx_path: Path) -> Path | None:
    try:
        import win32com.client  # type: ignore
        import pythoncom  # type: ignore
    except ImportError:
        return None

    pythoncom.CoInitialize()
    pdf_path = docx_path.with_suffix(".pdf")
    word = None
    document = None
    try:
        word = win32com.client.DispatchEx("Word.Application")
        word.Visible = False
        word.DisplayAlerts = 0
        document = word.Documents.Open(str(docx_path.resolve()), ReadOnly=True)
        # wdExportFormatPDF = 17
        document.ExportAsFixedFormat(
            str(pdf_path.resolve()),
            17,
            OpenAfterExport=False,
            OptimizeFor=0,
            CreateBookmarks=0,
        )
        if not pdf_path.exists():
            raise RuntimeError("Microsoft Word completed but the PDF file was not found.")
        return pdf_path
    except Exception as exc:
        raise RuntimeError(f"Microsoft Word PDF conversion failed: {exc}") from exc
    finally:
        try:
            if document is not None:
                document.Close(False)
        finally:
            if word is not None:
                word.Quit()
            try:
                import pythoncom  # type: ignore
                pythoncom.CoUninitialize()
            except Exception:
                pass


def _convert_with_libreoffice(docx_path: Path) -> Path:
    soffice = _find_soffice()
    if not soffice:
        raise RuntimeError("LibreOffice was not found.")

    output_dir = docx_path.parent
    cmd = [
        soffice,
        "--headless",
        "--convert-to",
        "pdf",
        "--outdir",
        str(output_dir),
        str(docx_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(
            f"LibreOffice conversion failed. stdout={result.stdout!r} stderr={result.stderr!r}"
        )

    pdf_path = docx_path.with_suffix(".pdf")
    if not pdf_path.exists():
        raise RuntimeError("LibreOffice completed but the PDF file was not found.")
    return pdf_path


def convert_to_pdf(docx_path: Path) -> Path:
    """Convert DOCX to PDF, preferring native Microsoft Word on Windows, then LibreOffice."""
    word_error = None
    if os.name == "nt":
        try:
            result = _convert_with_word(docx_path)
            if result is not None:
                return result
        except Exception as exc:
            word_error = str(exc)

    try:
        return _convert_with_libreoffice(docx_path)
    except Exception as libre_exc:
        details = f"Word detail: {word_error} | LibreOffice detail: {libre_exc}" if word_error else f"LibreOffice detail: {libre_exc}"
        raise RuntimeError(
            f"PDF conversion unavailable. Microsoft Word COM and LibreOffice both failed. {details}"
        ) from libre_exc
