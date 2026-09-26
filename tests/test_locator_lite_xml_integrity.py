from pathlib import Path
import zipfile
from app.parser import parse_quotation
from app.document_engine import generate_document


def test_xml_package_integrity(tmp_path: Path):
    raw = '''
*Quotation*
*category* : lite
Client name : INTEGRITY TEST CUSTOMER
Region : Dubai
Sales Person : Ajmal Roshan
Implementation Type : locator
Quantity : 2
Price :
Hw : 270
Subs : 320
Renewal:
320
Contact Name : Mr. Test
'''
    proposal = parse_quotation(raw)
    out_docx = generate_document(proposal)
    assert out_docx.exists()

    master_path = Path("templates/masters/LOCATOR Lite - Copy (1).docx")

    # Inspect all files in master zip vs generated zip
    with zipfile.ZipFile(master_path, "r") as master_zip, zipfile.ZipFile(out_docx, "r") as gen_zip:
        master_files = set(master_zip.namelist())
        gen_files = set(gen_zip.namelist())

        # 1. File set must match exactly
        assert master_files == gen_files, f"Zip contents differ! Extra: {gen_files - master_files}, Missing: {master_files - gen_files}"

        changed_files = []
        for name in master_zip.namelist():
            master_data = master_zip.read(name)
            gen_data = gen_zip.read(name)
            if master_data != gen_data:
                changed_files.append(name)

        # 2. ONLY word/document.xml and word/footer1.xml should change!
        assert set(changed_files) == {"word/document.xml", "word/footer1.xml"}, f"Unexpected files modified in zip package: {changed_files}"

