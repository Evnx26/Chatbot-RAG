import io

import pytest
from docx import Document

from app.knowledge.extract import UnreadableFile, extract_text


def docx_bytes(build) -> bytes:
    document = Document()
    build(document)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def test_docx_tables_are_extracted_in_document_order():
    def build(document):
        document.add_paragraph("Panduan ukuran kaos pria")
        table = document.add_table(rows=3, cols=3)
        rows = [("Ukuran", "Lebar dada", "Panjang"), ("M", "52 cm", "70 cm"), ("L", "55 cm", "72 cm")]
        for r, values in enumerate(rows):
            for c, value in enumerate(values):
                table.cell(r, c).text = value
        document.add_paragraph("Pilih satu ukuran lebih besar jika ragu.")

    text = extract_text("ukuran.docx", docx_bytes(build))
    lines = text.split("\n")
    assert lines == [
        "Panduan ukuran kaos pria",
        "Ukuran | Lebar dada | Panjang",
        "M | 52 cm | 70 cm",
        "L | 55 cm | 72 cm",
        "Pilih satu ukuran lebih besar jika ragu.",
    ]


def test_a_merged_table_cell_appears_once_per_row():
    def build(document):
        table = document.add_table(rows=1, cols=3)
        merged = table.cell(0, 0).merge(table.cell(0, 1))
        merged.text = "Kaos pria"
        table.cell(0, 2).text = "Katun"

    assert extract_text("m.docx", docx_bytes(build)) == "Kaos pria | Katun"


def test_docx_without_text_is_unreadable():
    with pytest.raises(UnreadableFile):
        extract_text("kosong.docx", docx_bytes(lambda document: None))


def test_utf8_text_with_and_without_bom():
    assert extract_text("a.txt", "Retur 7 hari – bisa".encode("utf-8")) == "Retur 7 hari – bisa"
    assert extract_text("a.txt", b"\xef\xbb\xbf" + "Halo".encode("utf-8")) == "Halo"  # BOM removed


def test_windows_1252_text_is_decoded_instead_of_garbled():
    # What Notepad saves as "ANSI": curly quotes and an en dash are single bytes here.
    data = "Pesanan “baru” tiba 2–4 hari, café".encode("cp1252")
    assert extract_text("a.txt", data) == "Pesanan “baru” tiba 2–4 hari, café"


def test_utf16_text_with_a_bom_is_decoded():
    assert extract_text("a.txt", "Halo dunia".encode("utf-16")) == "Halo dunia"


def test_undecodable_bytes_are_rejected_not_stored_as_garbage():
    # 0x81 and 0x8d are undefined in cp1252 and invalid as UTF-8.
    with pytest.raises(UnreadableFile):
        extract_text("a.txt", b"abc \x81\x8d\x8f def")
