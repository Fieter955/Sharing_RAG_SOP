"""Skema Pydantic untuk pertanyaan RAG, sitasi chunk referensi, dan sesi chat."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SourceChunk(BaseModel):
    """Representasi satu potongan chunk dokumen yang menjadi referensi jawaban LLM.

    Attributes:
        document_id: ID dokumen sumber di basis data.
        filename: Nama berkas dokumen sumber.
        heading: Sub judul terdekat tempat chunk berada.
        heading_hierarchy: Jalur hierarki sub judul lengkap (misalnya ``Bab 1 > Latar Belakang``).
        chunk_index: Nomor urut chunk di dalam dokumen.
        score: Skor kemiripan kosinus dari pencarian vektor Qdrant.
        content: Isi teks chunk yang dipakai sebagai konteks jawaban.
    """

    document_id: int
    filename: str
    heading: str
    heading_hierarchy: str
    chunk_index: int
    score: float
    content: str


class ChatAskRequest(BaseModel):
    """Skema permintaan pengguna untuk mengajukan pertanyaan ke pipeline RAG.

    Attributes:
        question: Pertanyaan teks yang diajukan kepada sistem RAG.
        session_id: ID sesi percakapan yang ada; kosongkan untuk membuat sesi baru.
    """

    question: str = Field(min_length=1, max_length=4000)
    session_id: int | None = None


class ChatMessageResponse(BaseModel):
    """Skema satu pesan dalam riwayat percakapan beserta referensi chunk.

    Attributes:
        id: Identifier unik pesan.
        role: Peran pengirim pesan (``user`` atau ``assistant``).
        content: Teks pertanyaan atau jawaban yang dihasilkan.
        sources: Daftar referensi chunk (maksimal 3 chunk) yang mendukung jawaban.
        created_at: Waktu pesan dibuat.
    """

    id: int
    role: str
    content: str
    sources: list[SourceChunk]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChatSessionResponse(BaseModel):
    """Skema ringkas daftar sesi percakapan milik pengguna.

    Attributes:
        id: Identifier unik sesi percakapan.
        title: Judul ringkas sesi percakapan.
        created_at: Waktu pembuatan sesi.
        updated_at: Waktu aktivitas pesan terakhir di dalam sesi.
    """

    id: int
    title: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ChatSessionDetailResponse(BaseModel):
    """Skema detail sesi percakapan beserta seluruh urutan pesannya.

    Attributes:
        id: Identifier unik sesi percakapan.
        title: Judul sesi percakapan.
        created_at: Waktu pembuatan sesi.
        updated_at: Waktu pembaruan terakhir sesi.
        messages: Daftar pesan terurut dari awal hingga akhir percakapan.
    """

    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[ChatMessageResponse]


class ChatAskResponse(BaseModel):
    """Skema respons pertanyaan RAG berisi ID sesi, jawaban LLM, dan chunk referensi.

    Attributes:
        session_id: ID sesi percakapan tempat pesan disimpan.
        session_title: Judul sesi percakapan aktif.
        answer: Teks jawaban dari model LLM OpenRouter.
        sources: Daftar referensi chunk sumber (maksimal 3 chunk) untuk dropdown UI.
        assistant_message_id: ID pesan jawaban asisten yang tersimpan di database.
    """

    session_id: int
    session_title: str
    answer: str
    sources: list[SourceChunk]
    assistant_message_id: int
