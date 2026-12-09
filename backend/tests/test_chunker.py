"""Pengujian unit untuk ekstraksi dan pemotongan chunk berbasis sub judul serta tabel."""

import io

import docx
import fitz
import pytest

from ai.chunker import split_document_by_subheadings
from core.exceptions import InvalidArgumentError


def _create_sample_docx() -> bytes:
    """Membuat berkas DOCX contoh di memori berisi beberapa heading dan sub judul.

    Returns:
        Data biner berkas DOCX valid.
    """
    document = docx.Document()
    document.add_heading("Panduan Kerja Perusahaan", level=1)
    document.add_paragraph("Dokumen ini menjelaskan kebijakan internal perusahaan.")
    document.add_heading("Jam Operasional", level=2)
    document.add_paragraph("Jam kerja standar dimulai pukul 09.00 hingga 17.00 WIB.")
    document.add_heading("Kebijakan Cuti Tahunan", level=2)
    document.add_paragraph("Setiap karyawan memperoleh hak cuti 12 hari kerja per tahun.")
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _create_docx_with_table_between_sections() -> bytes:
    """Membuat berkas DOCX berisi tabel di antara dua sub judul untuk menguji urutan dokumen.

    Returns:
        Data biner berkas DOCX valid dengan tabel di bawah sub judul ``Daftar Harga``.
    """
    document = docx.Document()
    document.add_heading("Katalog Layanan", level=1)
    document.add_heading("Daftar Harga", level=2)
    document.add_paragraph("Berikut rincian tarif paket layanan tahunan:")

    table = document.add_table(rows=3, cols=3)
    headers = ["Paket", "Kuota Pengguna", "Biaya"]
    rows_data = [
        ["Starter", "10 Akun", "Rp500.000"],
        ["Enterprise", "100 Akun", "Rp3.500.000"],
    ]
    for col_idx, title in enumerate(headers):
        table.rows[0].cells[col_idx].text = title
    for row_offset, row_values in enumerate(rows_data, start=1):
        for col_idx, cell_val in enumerate(row_values):
            table.rows[row_offset].cells[col_idx].text = cell_val

    document.add_heading("Penutup", level=2)
    document.add_paragraph("Hubungi tim penjualan untuk aktivasi kontrak khusus.")

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _create_sample_pdf() -> bytes:
    """Membuat berkas PDF contoh di memori dengan variasi ukuran font untuk judul dan sub judul.

    Returns:
        Data biner berkas PDF valid.
    """
    pdf_doc = fitz.open()
    page = pdf_doc.new_page()
    page.insert_text((72, 72), "Manual Sistem RAG", fontsize=20)
    page.insert_text((72, 110), "Pengenalan singkat sistem manajemen pengetahuan.", fontsize=11)
    page.insert_text((72, 145), "Arsitektur Vektor", fontsize=15)
    page.insert_text((72, 175), "Qdrant menyimpan embedding dari setiap sub judul dokumen.", fontsize=11)
    page.insert_text((72, 210), "Keamanan Jaringan", fontsize=15)
    page.insert_text((72, 240), "Backend dan database hanya berjalan pada jaringan internal Docker.", fontsize=11)
    pdf_bytes = pdf_doc.tobytes()
    pdf_doc.close()
    return pdf_bytes


def _create_pdf_with_bordered_table() -> bytes:
    """Membuat berkas PDF berisi heading, paragraf, dan tabel bergaris di memori.

    Returns:
        Data biner berkas PDF valid berisi tabel struktur sel lengkap.
    """
    pdf_doc = fitz.open()
    page = pdf_doc.new_page()
    page.insert_text((60, 64), "Laporan Inventaris", fontsize=18)
    page.insert_text((60, 100), "Ringkasan aset perangkat keras kantor pusat.", fontsize=11)
    page.insert_text((60, 134), "Daftar Perangkat", fontsize=14)

    table_rows = [
        ["Kode", "Perangkat", "Jumlah"],
        ["AST-01", "Laptop Kerja", "25 Unit"],
        ["AST-02", "Server GPU", "4 Unit"],
    ]
    x_positions = [60, 180, 380, 500]
    y_top = 152
    row_height = 28

    for row_idx, row in enumerate(table_rows):
        y0 = y_top + (row_idx * row_height)
        y1 = y0 + row_height
        for col_idx, cell_text in enumerate(row):
            x0 = x_positions[col_idx]
            x1 = x_positions[col_idx + 1]
            page.draw_rect(fitz.Rect(x0, y0, x1, y1), color=(0, 0, 0), width=1)
            page.insert_text((x0 + 8, y0 + 18), cell_text, fontsize=11)

    pdf_bytes = pdf_doc.tobytes()
    pdf_doc.close()
    return pdf_bytes


def _create_scanned_image_pdf() -> bytes:
    """Membuat berkas PDF pindaian berbasis gambar tanpa lapisan teks digital.

    Returns:
        Data biner berkas PDF yang hanya berisi citra raster halaman untuk memicu OCR.
    """
    source_pdf = fitz.open()
    source_page = source_pdf.new_page(width=595, height=400)
    source_page.insert_text((60, 80), "PANDUAN OCR SHARINGRAG", fontsize=22)
    source_page.insert_text(
        (60, 140),
        "Dokumen pindaian ini harus terbaca melalui RapidOCR ONNX Runtime.",
        fontsize=14,
    )
    pixmap = source_page.get_pixmap(dpi=200)
    image_bytes = pixmap.tobytes("png")
    source_pdf.close()

    scanned_pdf = fitz.open()
    scanned_page = scanned_pdf.new_page(width=595, height=400)
    scanned_page.insert_image(scanned_page.rect, stream=image_bytes)
    pdf_bytes = scanned_pdf.tobytes()
    scanned_pdf.close()
    return pdf_bytes


def test_split_txt_by_subheadings():
    """Memastikan berkas TXT terpotong akurat mengikuti batas sub judul Markdown."""
    sample_txt = (
        "# Kebijakan Keamanan\n"
        "Semua akses wajib menggunakan token.\n\n"
        "## Autentikasi\n"
        "Pengguna masuk memakai email dan kata sandi terenkripsi.\n\n"
        "## Otorisasi Admin\n"
        "Hanya admin yang berhak mengunggah dokumen baru."
    ).encode("utf-8")

    chunks = split_document_by_subheadings(
        file_bytes=sample_txt,
        filename="keamanan.txt",
        file_type="txt",
    )

    assert len(chunks) == 3
    assert chunks[0]["heading"] == "Kebijakan Keamanan"
    assert chunks[1]["heading"] == "Autentikasi"
    assert chunks[1]["heading_hierarchy"] == "Kebijakan Keamanan > Autentikasi"
    assert chunks[2]["heading"] == "Otorisasi Admin"


def test_split_txt_preserves_markdown_table_without_false_headings():
    """Memastikan baris tabel Markdown dan separator di berkas TXT tidak dianggap heading."""
    sample_txt = (
        "# Rekap Anggaran\n"
        "Tabel alokasi anggaran tahunan:\n\n"
        "| Divisi | Anggaran | Status |\n"
        "| --- | --- | --- |\n"
        "| INFRASTRUKTUR | Rp120.000.000 | Disetujui |\n"
        "| KEAMANAN | Rp80.000.000 | Disetujui |\n"
    ).encode("utf-8")

    chunks = split_document_by_subheadings(
        file_bytes=sample_txt,
        filename="anggaran.txt",
        file_type="txt",
    )

    assert len(chunks) == 1
    assert chunks[0]["heading"] == "Rekap Anggaran"
    assert "| Divisi | Anggaran | Status |" in chunks[0]["content"]
    assert "| INFRASTRUKTUR | Rp120.000.000 | Disetujui |" in chunks[0]["content"]


def test_split_large_table_repeats_header_across_overflow_chunks():
    """Memastikan tabel panjang yang melebihi batas karakter mengulang header kolom di tiap chunk."""
    rows = "\n".join(
        f"| ITEM-{idx:02d} | Deskripsi perangkat ke-{idx} untuk pengujian tabel | {idx * 10} |"
        for idx in range(1, 15)
    )
    sample_txt = (
        "# Inventaris Gudang\n"
        "| Kode | Keterangan | Stok |\n"
        "| --- | --- | --- |\n"
        f"{rows}\n"
    ).encode("utf-8")

    chunks = split_document_by_subheadings(
        file_bytes=sample_txt,
        filename="inventaris.txt",
        file_type="txt",
        max_chunk_chars=300,
    )

    assert len(chunks) >= 2
    for chunk in chunks:
        assert "| Kode | Keterangan | Stok |" in chunk["content"]
        assert "| --- | --- | --- |" in chunk["content"]


def test_split_docx_by_subheadings():
    """Memastikan berkas DOCX terpotong per heading style dengan hierarki lengkap."""
    docx_bytes = _create_sample_docx()
    chunks = split_document_by_subheadings(
        file_bytes=docx_bytes,
        filename="panduan.docx",
        file_type="docx",
    )

    headings = [chunk["heading"] for chunk in chunks]
    assert "Panduan Kerja Perusahaan" in headings
    assert "Jam Operasional" in headings
    assert "Kebijakan Cuti Tahunan" in headings


def test_split_docx_keeps_table_under_correct_subheading():
    """Memastikan tabel DOCX tetap berada di bawah sub judul aslinya dalam format Markdown."""
    docx_bytes = _create_docx_with_table_between_sections()
    chunks = split_document_by_subheadings(
        file_bytes=docx_bytes,
        filename="katalog.docx",
        file_type="docx",
    )

    price_chunks = [chunk for chunk in chunks if chunk["heading"] == "Daftar Harga"]
    closing_chunks = [chunk for chunk in chunks if chunk["heading"] == "Penutup"]

    assert len(price_chunks) == 1
    assert len(closing_chunks) == 1

    price_content = price_chunks[0]["content"]
    assert "|" in price_content
    assert "Paket" in price_content
    assert "Starter" in price_content
    assert "Rp3.500.000" in price_content
    assert "Starter" not in closing_chunks[0]["content"]


def test_split_pdf_by_subheadings():
    """Memastikan berkas PDF diekstrak Docling dan terpotong sesuai sub judul."""
    pdf_bytes = _create_sample_pdf()
    chunks = split_document_by_subheadings(
        file_bytes=pdf_bytes,
        filename="manual.pdf",
        file_type="pdf",
    )

    combined = "\n".join(chunk["content"] for chunk in chunks)
    assert "Manual Sistem RAG" in combined or any(
        "Manual Sistem RAG" in chunk["heading"] for chunk in chunks
    )
    assert "Qdrant menyimpan embedding" in combined
    assert "Backend dan database" in combined


def test_split_pdf_extracts_bordered_table_as_markdown():
    """Memastikan Docling mengekstrak tabel bergaris pada PDF menjadi tabel Markdown utuh."""
    pdf_bytes = _create_pdf_with_bordered_table()
    chunks = split_document_by_subheadings(
        file_bytes=pdf_bytes,
        filename="laporan.pdf",
        file_type="pdf",
    )

    combined = "\n".join(chunk["content"] for chunk in chunks)
    assert "|" in combined
    assert "---" in combined
    assert "AST-01" in combined
    assert "Laptop Kerja" in combined
    assert "Server GPU" in combined


def test_split_scanned_pdf_extracts_text_with_rapidocr():
    """Memastikan PDF pindaian tanpa text layer berhasil diekstrak oleh RapidOCR dan ONNX Runtime."""
    pdf_bytes = _create_scanned_image_pdf()
    chunks = split_document_by_subheadings(
        file_bytes=pdf_bytes,
        filename="pindaian.pdf",
        file_type="pdf",
    )

    combined = "\n".join(
        f"{chunk['heading']}\n{chunk['content']}" for chunk in chunks
    ).upper()
    assert "SHARINGRAG" in combined
    assert "ONNX" in combined


def test_split_unsupported_extension_raises_error():
    """Memastikan ekstensi berkas selain PDF, DOCX, atau TXT ditolak."""
    with pytest.raises(InvalidArgumentError):
        split_document_by_subheadings(
            file_bytes=b"isi berkas",
            filename="data.csv",
            file_type="csv",
        )
