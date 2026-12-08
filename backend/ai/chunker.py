"""Ekstraksi teks, tabel, dan pemotongan chunk dokumen berbasis sub judul menggunakan Docling."""

import asyncio
import atexit
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from concurrent.futures.process import BrokenProcessPool
import functools
import io
import multiprocessing
from pathlib import Path
import re
import threading
from typing import Any
from weakref import WeakKeyDictionary

from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

from core.config import settings
from core.exceptions import ExternalServiceError, InvalidArgumentError

_HEADING_NUMBER_PATTERN = re.compile(r"^(\d+(?:\.\d+)*)[.)]?\s+(.+)$")
_CHAPTER_PATTERN = re.compile(
    r"^(?:bab|bagian|chapter|section)\s+[ivxlcdm\d]+(?:\s*[:.\-]\s*.*)?$",
    re.IGNORECASE,
)
_MARKDOWN_HEADING_PATTERN = re.compile(r"^(#{1,6})\s+(.+)$")
_MARKDOWN_TABLE_SEPARATOR_PATTERN = re.compile(
    r"^\|?(?:\s*:?-{3,}:?\s*\|)+\s*(?::?-{3,}:?\s*\|?)?$"
)
_EXCESS_BLANK_LINES_PATTERN = re.compile(r"\n{3,}")

_DOCLING_LOCK = threading.Lock()
_DOCLING_CONVERTER: Any = None
_DOCLING_POOL_LOCK = threading.Lock()
_DOCLING_PROCESS_POOL: ProcessPoolExecutor | None = None
_CHUNKING_THREAD_LOCK = threading.Lock()
_CHUNKING_THREAD_POOL: ThreadPoolExecutor | None = None
_CHUNKING_SEMAPHORES: WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore] = (
    WeakKeyDictionary()
)


def _is_markdown_table_line(line: str) -> bool:
    """Memeriksa apakah satu baris teks merupakan baris sel atau header tabel Markdown.

    Args:
        line: Baris teks yang sudah di-strip spasi tepinya.

    Returns:
        ``True`` jika baris memuat pemisah kolom tabel Markdown ``|``.
    """
    if not line or "|" not in line:
        return False
    if line.startswith("#") or line.startswith(">") or line.startswith("```"):
        return False
    pipe_count = line.count("|")
    return pipe_count >= 2 or (line.startswith("|") and line.endswith("|"))


def _is_markdown_table_separator(line: str) -> bool:
    """Memeriksa apakah baris teks merupakan garis pemisah header tabel Markdown GFM.

    Args:
        line: Baris teks yang sudah di-strip spasi tepinya.

    Returns:
        ``True`` jika baris cocok dengan pola separator tabel ``| --- | --- |``.
    """
    if not line or "|" not in line:
        return False
    return bool(_MARKDOWN_TABLE_SEPARATOR_PATTERN.match(line))


def _detect_heading_level_from_text(line: str) -> int | None:
    """Mendeteksi tingkat sub judul dari pola penulisan teks baris.

    Args:
        line: Baris teks yang sudah dirapikan.

    Returns:
        Tingkat heading (1 sampai 3) jika terdeteksi sebagai judul atau sub judul,
        atau ``None`` jika baris merupakan paragraf biasa atau baris tabel.
    """
    if not line or len(line) > 140 or _is_markdown_table_line(line):
        return None

    md_match = _MARKDOWN_HEADING_PATTERN.match(line)
    if md_match:
        return min(len(md_match.group(1)), 3)

    if _CHAPTER_PATTERN.match(line):
        return 1

    num_match = _HEADING_NUMBER_PATTERN.match(line)
    if num_match:
        numbering = num_match.group(1)
        title_part = num_match.group(2).strip()
        if len(title_part) <= 100 and not title_part.endswith("."):
            depth = min(numbering.count(".") + 1, 3)
            return depth

    words = line.split()
    if 1 <= len(words) <= 10 and line.isupper() and any(ch.isalpha() for ch in line):
        return 2

    return None


def _strip_existing_markdown_hashes(line: str) -> str:
    """Menghapus tanda pagar Markdown awal bila baris sudah berformat heading.

    Args:
        line: Baris teks kandidat judul.

    Returns:
        Teks judul bersih tanpa tanda pagar Markdown di awal.
    """
    md_match = _MARKDOWN_HEADING_PATTERN.match(line)
    if md_match:
        return md_match.group(2).strip()
    return line


def _build_docling_converter(
    do_ocr: bool,
    table_mode_value: str,
    artifacts_path: str,
) -> Any:
    """Membangun instansi ``DocumentConverter`` Docling secara lazy dengan ekstraksi tabel akurat.

    Args:
        do_ocr: Mengaktifkan OCR pada pipeline PDF untuk dokumen pindaian.
        table_mode_value: Mode ekstraksi struktur tabel (``accurate`` atau ``fast``).
        artifacts_path: Jalur direktori model Docling pra-unduh.

    Returns:
        Instansi ``DocumentConverter`` siap pakai untuk format PDF dan DOCX.
    """
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import (
        PdfPipelineOptions,
        RapidOcrOptions,
        TableFormerMode,
        TableStructureOptions,
    )
    from docling.document_converter import DocumentConverter, PdfFormatOption

    normalized_mode = table_mode_value.strip().lower()
    table_mode = (
        TableFormerMode.FAST
        if normalized_mode == "fast"
        else TableFormerMode.ACCURATE
    )

    pipeline_options = PdfPipelineOptions()
    pipeline_options.do_ocr = do_ocr
    pipeline_options.do_table_structure = True
    pipeline_options.table_structure_options = TableStructureOptions(
        mode=table_mode,
        do_cell_matching=True,
    )

    if do_ocr:
        pipeline_options.ocr_options = RapidOcrOptions()

    cleaned_artifacts = artifacts_path.strip()
    if cleaned_artifacts and Path(cleaned_artifacts).is_dir():
        pipeline_options.artifacts_path = Path(cleaned_artifacts)

    return DocumentConverter(
        allowed_formats=[InputFormat.PDF, InputFormat.DOCX],
        format_options={
            InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options),
        },
    )


def _get_docling_converter(
    do_ocr: bool,
    table_mode_value: str,
    artifacts_path: str,
) -> Any:
    """Mengambil singleton ``DocumentConverter`` secara lazy dan thread-safe di proses aktif.

    Args:
        do_ocr: Status aktivasi OCR Docling.
        table_mode_value: Mode struktur tabel Docling.
        artifacts_path: Lokasi direktori model Docling lokal.

    Returns:
        Instansi ``DocumentConverter`` tunggal per proses.
    """
    global _DOCLING_CONVERTER
    with _DOCLING_LOCK:
        if _DOCLING_CONVERTER is None:
            _DOCLING_CONVERTER = _build_docling_converter(
                do_ocr=do_ocr,
                table_mode_value=table_mode_value,
                artifacts_path=artifacts_path,
            )
        return _DOCLING_CONVERTER


def _get_docling_process_pool() -> ProcessPoolExecutor:
    """Mengambil ``ProcessPoolExecutor`` berbasis ``spawn`` untuk isolasi GIL dan memori Docling.

    Returns:
        Instansi ``ProcessPoolExecutor`` aktif berkapasitas 1 child process yang didaur ulang berkala.
    """
    global _DOCLING_PROCESS_POOL
    with _DOCLING_POOL_LOCK:
        if _DOCLING_PROCESS_POOL is None:
            spawn_ctx = multiprocessing.get_context("spawn")
            _DOCLING_PROCESS_POOL = ProcessPoolExecutor(
                max_workers=1,
                mp_context=spawn_ctx,
                max_tasks_per_child=max(1, settings.DOCLING_MAX_TASKS_PER_CHILD),
            )
        return _DOCLING_PROCESS_POOL


def _reset_docling_process_pool() -> None:
    """Menghentikan dan menghapus pool proses Docling setelah kegagalan child process."""
    global _DOCLING_PROCESS_POOL
    with _DOCLING_POOL_LOCK:
        if _DOCLING_PROCESS_POOL is not None:
            _DOCLING_PROCESS_POOL.shutdown(wait=False, cancel_futures=True)
            _DOCLING_PROCESS_POOL = None


def _get_chunking_thread_pool() -> ThreadPoolExecutor:
    """Mengambil thread pool khusus pemotongan dokumen agar tidak mengganggu executor bawaan asyncio.

    Returns:
        Instansi ``ThreadPoolExecutor`` berkapasitas 2 worker thread.
    """
    global _CHUNKING_THREAD_POOL
    with _CHUNKING_THREAD_LOCK:
        if _CHUNKING_THREAD_POOL is None:
            _CHUNKING_THREAD_POOL = ThreadPoolExecutor(
                max_workers=2,
                thread_name_prefix="chunker-worker",
            )
        return _CHUNKING_THREAD_POOL


def _get_chunking_semaphore() -> asyncio.Semaphore:
    """Mengambil semafor pembatas konkurensi pemrosesan dokumen pada event loop aktif.

    Returns:
        Instansi ``asyncio.Semaphore`` untuk membatasi jumlah unggahan diproses paralel.
    """
    loop = asyncio.get_running_loop()
    semaphore = _CHUNKING_SEMAPHORES.get(loop)
    if semaphore is None:
        semaphore = asyncio.Semaphore(max(1, settings.DOCLING_CONCURRENCY))
        _CHUNKING_SEMAPHORES[loop] = semaphore
    return semaphore


def close_chunker_executors() -> None:
    """Menutup seluruh process pool dan thread pool chunker secara bersih saat shutdown."""
    _reset_docling_process_pool()
    global _CHUNKING_THREAD_POOL
    with _CHUNKING_THREAD_LOCK:
        if _CHUNKING_THREAD_POOL is not None:
            _CHUNKING_THREAD_POOL.shutdown(wait=False, cancel_futures=True)
            _CHUNKING_THREAD_POOL = None


atexit.register(close_chunker_executors)


async def run_chunking_async(
    chunker_fn: Callable[..., list[dict]],
    **kwargs: Any,
) -> list[dict]:
    """Menjalankan fungsi chunking pada executor khusus tanpa memblokir event loop maupun default pool.

    Args:
        chunker_fn: Fungsi sinkron pemotong dokumen yang akan dieksekusi di luar event loop.
        **kwargs: Argumen kata kunci yang diteruskan ke ``chunker_fn``.

    Returns:
        Daftar chunk terstruktur hasil eksekusi ``chunker_fn``.
    """
    async with _get_chunking_semaphore():
        loop = asyncio.get_running_loop()
        task_fn = functools.partial(chunker_fn, **kwargs)
        return await loop.run_in_executor(_get_chunking_thread_pool(), task_fn)


def _normalize_docling_markdown(raw_markdown: str) -> str:
    """Menormalkan keluaran Markdown Docling tanpa merusak struktur baris tabel.

    Menghapus placeholder gambar kosong serta meratakan heading level 4 hingga 6
    menjadi ``###`` agar seluruh sub judul tertangkap oleh ``MarkdownHeaderTextSplitter``.

    Args:
        raw_markdown: Teks Markdown mentah hasil ``export_to_markdown()`` Docling.

    Returns:
        String Markdown bersih siap dipecah berdasarkan sub judul.
    """
    normalized_lines: list[str] = []
    for raw_line in raw_markdown.splitlines():
        stripped = raw_line.strip()
        if stripped == "<!-- image -->":
            continue

        if _is_markdown_table_line(stripped):
            normalized_lines.append(raw_line.rstrip())
            continue

        md_match = _MARKDOWN_HEADING_PATTERN.match(stripped)
        if md_match:
            level = min(len(md_match.group(1)), 3)
            title = md_match.group(2).strip()
            if title:
                normalized_lines.append(f"{'#' * level} {title}")
            continue

        normalized_lines.append(raw_line.rstrip())

    collapsed = _EXCESS_BLANK_LINES_PATTERN.sub("\n\n", "\n".join(normalized_lines))
    return collapsed.strip()


def _convert_with_docling_in_current_process(
    file_bytes: bytes,
    file_type: str,
    filename: str,
    do_ocr: bool,
    table_mode_value: str,
    artifacts_path: str,
) -> str:
    """Mengonversi berkas biner PDF atau DOCX menjadi Markdown pada proses saat ini.

    Args:
        file_bytes: Data biner berkas dokumen.
        file_type: Ekstensi berkas yang telah dinormalisasi (``pdf`` atau ``docx``).
        filename: Nama berkas opsional untuk membantu identifikasi format pada stream.
        do_ocr: Mengaktifkan OCR pada pipeline PDF.
        table_mode_value: Mode ekstraksi tabel Docling.
        artifacts_path: Lokasi direktori model Docling pra-unduh.

    Returns:
        Teks Markdown hasil ekstraksi Docling dengan struktur heading dan tabel utuh.

    Raises:
        InvalidArgumentError: Jika berkas rusak, gagal dikonversi, atau tidak memiliki teks.
    """
    from docling.datamodel.base_models import ConversionStatus, DocumentStream

    base_name = Path(filename).name.strip() if filename else ""
    if not base_name or not base_name.lower().endswith(f".{file_type}"):
        stream_name = f"document.{file_type}"
    else:
        stream_name = base_name

    converter = _get_docling_converter(
        do_ocr=do_ocr,
        table_mode_value=table_mode_value,
        artifacts_path=artifacts_path,
    )
    source_stream = DocumentStream(name=stream_name, stream=io.BytesIO(file_bytes))

    try:
        with _DOCLING_LOCK:
            conv_result = converter.convert(source_stream, raises_on_error=True)
    except Exception as exc:
        raise InvalidArgumentError(
            f"Berkas {file_type.upper()} tidak dapat diproses oleh Docling: {exc}"
        ) from exc

    if conv_result.status not in {ConversionStatus.SUCCESS, ConversionStatus.PARTIAL_SUCCESS}:
        raise InvalidArgumentError(
            f"Berkas {file_type.upper()} gagal diekstrak dengan status: {conv_result.status.value}."
        )

    raw_markdown = conv_result.document.export_to_markdown(image_placeholder="")
    cleaned_markdown = _normalize_docling_markdown(raw_markdown)
    if not cleaned_markdown:
        raise InvalidArgumentError(
            f"Berkas {file_type.upper()} tidak memiliki teks yang dapat diekstrak."
        )
    return cleaned_markdown


def _docling_worker_convert(
    file_bytes: bytes,
    file_type: str,
    filename: str,
    do_ocr: bool,
    table_mode_value: str,
    artifacts_path: str,
) -> str:
    """Fungsi entry point child process untuk menjalankan konversi Docling terisolasi dari GIL API.

    Args:
        file_bytes: Data biner berkas dokumen.
        file_type: Ekstensi berkas (``pdf`` atau ``docx``).
        filename: Nama berkas asli.
        do_ocr: Status aktivasi OCR Docling.
        table_mode_value: Mode ekstraksi tabel Docling.
        artifacts_path: Direktori model Docling pra-unduh.

    Returns:
        String Markdown bersih hasil konversi Docling.
    """
    return _convert_with_docling_in_current_process(
        file_bytes=file_bytes,
        file_type=file_type,
        filename=filename,
        do_ocr=do_ocr,
        table_mode_value=table_mode_value,
        artifacts_path=artifacts_path,
    )


def _convert_with_docling(file_bytes: bytes, file_type: str, filename: str = "") -> str:
    """Mengonversi berkas PDF atau DOCX menggunakan child process terisolasi atau proses aktif.

    Args:
        file_bytes: Data biner berkas dokumen.
        file_type: Ekstensi berkas yang telah dinormalisasi (``pdf`` atau ``docx``).
        filename: Nama berkas opsional untuk membantu identifikasi format pada stream.

    Returns:
        Teks Markdown hasil ekstraksi Docling dengan struktur heading dan tabel utuh.

    Raises:
        InvalidArgumentError: Jika berkas rusak, gagal dikonversi, atau tidak memiliki teks.
        ExternalServiceError: Jika child process Docling berhenti tak terduga saat pemrosesan.
    """
    if not settings.DOCLING_USE_SUBPROCESS:
        return _convert_with_docling_in_current_process(
            file_bytes=file_bytes,
            file_type=file_type,
            filename=filename,
            do_ocr=settings.DOCLING_DO_OCR,
            table_mode_value=settings.DOCLING_TABLE_MODE,
            artifacts_path=settings.DOCLING_ARTIFACTS_PATH,
        )

    pool = _get_docling_process_pool()
    try:
        future = pool.submit(
            _docling_worker_convert,
            file_bytes,
            file_type,
            filename,
            settings.DOCLING_DO_OCR,
            settings.DOCLING_TABLE_MODE,
            settings.DOCLING_ARTIFACTS_PATH,
        )
        return future.result()
    except InvalidArgumentError:
        raise
    except BrokenProcessPool as exc:
        _reset_docling_process_pool()
        raise ExternalServiceError(
            "Proses ekstraksi dokumen Docling terhenti tak terduga. Silakan unggah ulang dokumen."
        ) from exc


def _extract_pdf_markdown(file_bytes: bytes, filename: str = "document.pdf") -> str:
    """Mengekstrak isi berkas PDF termasuk tabel menjadi Markdown terstruktur melalui Docling.

    Args:
        file_bytes: Data biner berkas PDF yang diunggah.
        filename: Nama berkas asli untuk konteks stream.

    Returns:
        Teks Markdown dengan penanda ``#``, ``##``, ``###`` dan tabel Markdown GFM.

    Raises:
        InvalidArgumentError: Jika berkas PDF rusak atau tidak mengandung teks terbaca.
    """
    return _convert_with_docling(file_bytes=file_bytes, file_type="pdf", filename=filename)


def _extract_docx_markdown(file_bytes: bytes, filename: str = "document.docx") -> str:
    """Mengekstrak isi berkas DOCX beserta posisi tabel aslinya menjadi Markdown melalui Docling.

    Args:
        file_bytes: Data biner berkas DOCX yang diunggah.
        filename: Nama berkas asli untuk konteks stream.

    Returns:
        Teks Markdown dengan penanda heading dan tabel pada urutan sub judul aslinya.

    Raises:
        InvalidArgumentError: Jika berkas DOCX rusak atau kosong.
    """
    return _convert_with_docling(file_bytes=file_bytes, file_type="docx", filename=filename)


def _extract_txt_markdown(file_bytes: bytes) -> str:
    """Mengekstrak isi berkas teks polos menjadi Markdown sambil melindungi baris tabel.

    Args:
        file_bytes: Data biner berkas teks yang diunggah.

    Returns:
        Teks Markdown dengan heading yang terdeteksi tanpa merusak baris tabel Markdown.

    Raises:
        InvalidArgumentError: Jika berkas teks kosong.
    """
    try:
        raw_text = file_bytes.decode("utf-8")
    except UnicodeDecodeError:
        raw_text = file_bytes.decode("latin-1", errors="replace")

    lines = raw_text.splitlines()
    markdown_lines: list[str] = []
    idx = 0

    while idx < len(lines):
        current = lines[idx].strip()
        if not current:
            markdown_lines.append("")
            idx += 1
            continue

        if _is_markdown_table_line(current) or _is_markdown_table_separator(current):
            markdown_lines.append(current)
            idx += 1
            continue

        if idx + 1 < len(lines):
            next_line = lines[idx + 1].strip()
            if next_line and set(next_line) <= {"="} and len(next_line) >= 3:
                markdown_lines.append(f"\n# {current}\n")
                idx += 2
                continue
            if (
                next_line
                and set(next_line) <= {"-"}
                and len(next_line) >= 3
                and not _is_markdown_table_line(current)
            ):
                markdown_lines.append(f"\n## {current}\n")
                idx += 2
                continue

        level = _detect_heading_level_from_text(current)
        if level is not None:
            clean_title = _strip_existing_markdown_hashes(current)
            markdown_lines.append(f"\n{'#' * level} {clean_title}\n")
        else:
            markdown_lines.append(current)
        idx += 1

    result = _EXCESS_BLANK_LINES_PATTERN.sub("\n\n", "\n".join(markdown_lines)).strip()
    if not result:
        raise InvalidArgumentError("Berkas TXT kosong atau tidak memiliki teks terbaca.")
    return result


def extract_structured_markdown(
    file_bytes: bytes,
    file_type: str,
    filename: str = "",
) -> str:
    """Mengekstrak berkas PDF, DOCX, atau TXT menjadi teks Markdown berstruktur sub judul.

    Args:
        file_bytes: Isi biner berkas dokumen.
        file_type: Ekstensi berkas dalam huruf kecil (``pdf``, ``docx``, atau ``txt``).
        filename: Nama berkas asli opsional untuk stream Docling.

    Returns:
        String Markdown dengan penanda heading dan tabel GFM untuk proses chunking.

    Raises:
        InvalidArgumentError: Jika tipe berkas tidak didukung atau isi tidak terbaca.
    """
    normalized_type = file_type.lower().lstrip(".")
    if normalized_type == "pdf":
        return _extract_pdf_markdown(file_bytes, filename=filename or "document.pdf")
    if normalized_type == "docx":
        return _extract_docx_markdown(file_bytes, filename=filename or "document.docx")
    if normalized_type == "txt":
        return _extract_txt_markdown(file_bytes)
    raise InvalidArgumentError(f"Format berkas '.{normalized_type}' tidak didukung.")


def _parse_body_blocks(body: str) -> list[tuple[str, str]]:
    """Memisahkan teks satu sub judul menjadi blok paragraf dan blok tabel secara berurutan.

    Args:
        body: Isi teks Markdown di bawah satu sub judul.

    Returns:
        Daftar tuple ``(block_type, block_text)`` dengan ``block_type`` bernilai
        ``"table"`` atau ``"text"``.
    """
    lines = body.splitlines()
    blocks: list[tuple[str, str]] = []
    text_buffer: list[str] = []
    idx = 0

    while idx < len(lines):
        stripped = lines[idx].strip()
        next_stripped = lines[idx + 1].strip() if idx + 1 < len(lines) else ""

        if _is_markdown_table_line(stripped) and _is_markdown_table_separator(next_stripped):
            if text_buffer:
                text_block = "\n".join(text_buffer).strip()
                if text_block:
                    blocks.append(("text", text_block))
                text_buffer.clear()

            table_lines = [stripped, next_stripped]
            idx += 2
            while idx < len(lines):
                row_stripped = lines[idx].strip()
                if _is_markdown_table_line(row_stripped):
                    table_lines.append(row_stripped)
                    idx += 1
                else:
                    break
            blocks.append(("table", "\n".join(table_lines)))
            continue

        text_buffer.append(lines[idx])
        idx += 1

    if text_buffer:
        text_block = "\n".join(text_buffer).strip()
        if text_block:
            blocks.append(("text", text_block))

    return blocks


def _split_large_table(table_text: str, max_chunk_chars: int) -> list[str]:
    """Memecah tabel Markdown panjang per batas baris sambil mengulang header pada tiap potongan.

    Args:
        table_text: String tabel Markdown GFM lengkap (header, separator, dan baris data).
        max_chunk_chars: Batas maksimum karakter per potongan chunk.

    Returns:
        Daftar string tabel Markdown yang masing-masing diawali baris header dan separator.
    """
    rows = [row for row in table_text.splitlines() if row.strip()]
    if len(rows) <= 2 or len(table_text) <= max_chunk_chars:
        return [table_text]

    header_block = f"{rows[0]}\n{rows[1]}"
    data_rows = rows[2:]
    pieces: list[str] = []
    current_rows: list[str] = []
    current_len = len(header_block)

    for row in data_rows:
        candidate_len = current_len + 1 + len(row)
        if current_rows and candidate_len > max_chunk_chars:
            pieces.append("\n".join([header_block, *current_rows]))
            current_rows = [row]
            current_len = len(header_block) + 1 + len(row)
        else:
            current_rows.append(row)
            current_len = candidate_len

    if current_rows:
        pieces.append("\n".join([header_block, *current_rows]))

    return pieces or [table_text]


def _split_section_preserving_tables(body: str, max_chunk_chars: int) -> list[str]:
    """Memecah bagian teks melebihi batas karakter tanpa mematahkan baris atau header tabel.

    Args:
        body: Isi teks Markdown di bawah satu sub judul.
        max_chunk_chars: Batas maksimum karakter per chunk.

    Returns:
        Daftar potongan teks siap diindeks dengan struktur tabel tetap utuh.
    """
    if len(body) <= max_chunk_chars:
        return [body]

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=max_chunk_chars,
        chunk_overlap=200,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    blocks = _parse_body_blocks(body)
    expanded_units: list[str] = []

    for block_type, block_text in blocks:
        if block_type == "table":
            expanded_units.extend(_split_large_table(block_text, max_chunk_chars))
        elif len(block_text) > max_chunk_chars:
            expanded_units.extend(
                part.strip()
                for part in text_splitter.split_text(block_text)
                if part.strip()
            )
        else:
            expanded_units.append(block_text)

    merged_chunks: list[str] = []
    current_unit = ""

    for unit in expanded_units:
        if not current_unit:
            current_unit = unit
            continue

        candidate = f"{current_unit}\n\n{unit}"
        if len(candidate) <= max_chunk_chars:
            current_unit = candidate
        else:
            merged_chunks.append(current_unit)
            current_unit = unit

    if current_unit:
        merged_chunks.append(current_unit)

    return merged_chunks


def _build_heading_metadata(metadata: dict[str, str]) -> tuple[str, str]:
    """Menyusun nama sub judul utama dan jalur hierarki sub judul dari metadata splitter.

    Args:
        metadata: Dictionary metadata keluaran ``MarkdownHeaderTextSplitter``.

    Returns:
        Tuple berisi ``(heading, heading_hierarchy)``.
    """
    parts = [
        metadata[key].strip()
        for key in ("h1", "h2", "h3")
        if key in metadata and str(metadata[key]).strip()
    ]
    if not parts:
        return "Umum", "Umum"
    return parts[-1], " > ".join(parts)


def split_document_by_subheadings(
    file_bytes: bytes,
    filename: str,
    file_type: str,
    max_chunk_chars: int = 2000,
) -> list[dict]:
    """Memotong dokumen menjadi daftar chunk terstruktur berdasarkan sub judul dan tabel utuh.

    Menggunakan Docling untuk mengekstrak PDF/DOCX beserta tabelnya, lalu memecah setiap
    bagian pada batas sub judul dengan ``MarkdownHeaderTextSplitter`` serta menjaga
    keutuhan header kolom saat tabel panjang dipecah melebihi batas karakter.

    Args:
        file_bytes: Data biner berkas dokumen.
        filename: Nama berkas asli untuk metadata chunk.
        file_type: Ekstensi berkas (``pdf``, ``docx``, atau ``txt``).
        max_chunk_chars: Batas maksimum panjang teks per chunk dalam karakter.

    Returns:
        Daftar dictionary chunk berisi ``chunk_index``, ``heading``,
        ``heading_hierarchy``, ``content``, dan ``filename``.

    Raises:
        InvalidArgumentError: Jika dokumen kosong atau tidak menghasilkan chunk teks.
    """
    markdown_text = extract_structured_markdown(
        file_bytes=file_bytes,
        file_type=file_type,
        filename=filename,
    )

    header_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=[
            ("#", "h1"),
            ("##", "h2"),
            ("###", "h3"),
        ],
        strip_headers=True,
    )
    sections = header_splitter.split_text(markdown_text)

    if not sections:
        raise InvalidArgumentError("Dokumen tidak menghasilkan konten teks yang valid.")

    chunks: list[dict] = []
    chunk_index = 0

    for section in sections:
        body = section.page_content.strip()
        if not body:
            continue

        heading, hierarchy = _build_heading_metadata(section.metadata)
        sub_texts = _split_section_preserving_tables(body, max_chunk_chars)

        for sub_text in sub_texts:
            cleaned_sub = sub_text.strip()
            if not cleaned_sub:
                continue
            formatted_content = (
                f"[{hierarchy}]\n{cleaned_sub}"
                if hierarchy != "Umum"
                else cleaned_sub
            )
            chunks.append(
                {
                    "chunk_index": chunk_index,
                    "heading": heading,
                    "heading_hierarchy": hierarchy,
                    "content": formatted_content,
                    "filename": filename,
                }
            )
            chunk_index += 1

    if not chunks:
        raise InvalidArgumentError("Dokumen tidak memiliki bagian teks yang dapat diindeks.")

    return chunks
