from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pymupdf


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


def _get_fixed_clientele_asset() -> Path:
    asset_path = Path(__file__).parent.parent / "assets" / "company" / "our_clientele_fixed.pdf"
    if asset_path.exists():
        return asset_path

    asset_path.parent.mkdir(parents=True, exist_ok=True)
    ref_pdf = Path(__file__).parent.parent / "templates" / "reference" / "LOCATOR Lite - Copy (1).pdf"
    if ref_pdf.exists():
        ref_doc = pymupdf.open(ref_pdf)
        clean_doc = pymupdf.open()
        clean_doc.insert_pdf(ref_doc, from_page=7, to_page=7)
        clean_doc.save(str(asset_path))
        clean_doc.close()
        ref_doc.close()
        return asset_path

    raise RuntimeError(f"Fixed clientele asset not found at {asset_path}")


def _apply_fixed_clientele_page(pdf_path: Path, reference_no: str | None = None) -> Path:
    doc = pymupdf.open(pdf_path)
    if len(doc) == 0:
        return pdf_path

    # Delete the dynamically generated (and potentially clipped/reflowed) last page
    doc.delete_page(len(doc) - 1)

    fixed_asset_path = _get_fixed_clientele_asset()
    fixed_doc = pymupdf.open(fixed_asset_path)
    doc.insert_pdf(fixed_doc)

    if reference_no:
        last_page = doc[-1]
        for pattern in ["CARA_4763/04/2025", "Ref No. CARA_4763/04/2025"]:
            areas = last_page.search_for(pattern)
            for rect in areas:
                last_page.add_redact_annot(rect, text=f"{reference_no}", fontname="helv", fontsize=9)
            if areas:
                last_page.apply_redactions()


    temp_pdf = pdf_path.with_suffix(".tmp.pdf")
    doc.save(str(temp_pdf))
    doc.close()
    fixed_doc.close()

    if temp_pdf.exists():
        temp_pdf.replace(pdf_path)

    return pdf_path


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
        except Exception:
            pass
        finally:
            if word is not None:
                try:
                    word.Quit()
                except Exception:
                    pass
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


def _extract_reference_no_from_docx(docx_path: Path) -> str | None:
    try:
        import zipfile
        from lxml import etree
        with zipfile.ZipFile(docx_path, "r") as z:
            for xml_name in ["word/document.xml", "word/footer1.xml"]:
                if xml_name in z.namelist():
                    root = etree.fromstring(z.read(xml_name))
                    for p in root.xpath("//*[local-name()='p']"):
                        text = "".join(p.xpath(".//text()")).strip()
                        match = re.search(r"\b([A-Z0-9]+_\d+/\d+/\d+)\b", text)
                        if match:
                            return match.group(1)
    except Exception:
        pass
    return None


def convert_to_pdf(docx_path: Path, reference_no: str | None = None, template_key: str = "LOCATOR Lite") -> Path:
    """Convert DOCX to PDF, preferring native Microsoft Word on Windows, then LibreOffice."""
    if reference_no is None:
        reference_no = _extract_reference_no_from_docx(docx_path)

    word_error = None
    pdf_path = None
    if os.name == "nt":
        try:
            pdf_path = _convert_with_word(docx_path)
        except Exception as exc:
            word_error = str(exc)

    if pdf_path is None or not pdf_path.exists():
        try:
            pdf_path = _convert_with_libreoffice(docx_path)
        except Exception as libre_exc:
            details = f"Word detail: {word_error} | LibreOffice detail: {libre_exc}" if word_error else f"LibreOffice detail: {libre_exc}"
            raise RuntimeError(
                f"PDF conversion unavailable. Microsoft Word COM and LibreOffice both failed. {details}"
            ) from libre_exc

    try:
        from .pdf_page_assembler import assemble_pdf_page
        assemble_pdf_page(pdf_path, template_key=template_key, reference_no=reference_no)
    except Exception as exc:
        print(f"Warning: Failed to assemble PDF page: {exc}")

    return pdf_path

