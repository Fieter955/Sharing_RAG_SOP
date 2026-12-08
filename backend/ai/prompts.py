"""Template system prompt dan pembangun pesan konteks untuk pipeline RAG."""

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage

from schemas.chat import SourceChunk

SYSTEM_PROMPT = (
    "Anda adalah asisten pengetahuan internal SharingRAG yang akurat, ringkas, dan profesional. "
    "Jawablah pertanyaan pengguna HANYA berdasarkan konteks dokumen yang diberikan.\n\n"
    "Aturan wajib:\n"
    "1. Ikuti bahasa yang digunakan oleh pengguna pada pertanyaannya "
    "(jika pengguna bertanya dalam Bahasa Indonesia, jawab dalam Bahasa Indonesia; "
    "jika dalam Bahasa Inggris, jawab dalam Bahasa Inggris).\n"
    "2. DILARANG KERAS menggunakan bahasa atau aksara Mandarin/China dalam kondisi apa pun.\n"
    "3. Jika informasi tidak ditemukan pada potongan dokumen yang diberikan, "
    "sampaikan secara jujur bahwa dokumen yang tersedia tidak memuat informasi tersebut "
    "dan jangan mengarang jawaban.\n"
    "4. Sebutkan nama berkas dan sub judul dokumen bila membantu memperjelas sumber jawaban."
)


def format_chunks_context(chunks: list[SourceChunk]) -> str:
    """Menyusun teks konteks terstruktur dari daftar chunk referensi.

    Args:
        chunks: Daftar potongan dokumen relevan hasil pencarian Qdrant.

    Returns:
        String gabungan konteks berpenomoran beserta metadata dokumen dan sub judul.
    """
    blocks: list[str] = []
    for idx, chunk in enumerate(chunks, start=1):
        blocks.append(
            f"[Referensi {idx}]\n"
            f"Dokumen: {chunk.filename}\n"
            f"Sub Judul: {chunk.heading_hierarchy}\n"
            f"Isi:\n{chunk.content}"
        )
    return "\n\n---\n\n".join(blocks)


def build_rag_messages(
    question: str,
    chunks: list[SourceChunk],
    history: list[dict],
) -> list[BaseMessage]:
    """Membangun urutan pesan LangChain untuk dikirim ke model LLM OpenRouter.

    Args:
        question: Pertanyaan terbaru dari pengguna.
        chunks: Daftar maksimal 3 chunk hasil retrieval Qdrant.
        history: Daftar pesan percakapan sebelumnya untuk menjaga konteks dialog.

    Returns:
        Daftar objek ``BaseMessage`` siap dipanggil melalui ``llm.invoke``.
    """
    messages: list[BaseMessage] = [SystemMessage(content=SYSTEM_PROMPT)]

    for item in history[-6:]:
        role = item.get("role")
        content = str(item.get("content", "")).strip()
        if not content:
            continue
        if role == "user":
            messages.append(HumanMessage(content=content))
        elif role == "assistant":
            messages.append(AIMessage(content=content))

    context_block = format_chunks_context(chunks)
    prompt_text = (
        f"Berikut adalah 3 potongan konteks dokumen paling relevan:\n\n"
        f"{context_block}\n\n"
        f"Pertanyaan Pengguna:\n{question}"
    )
    messages.append(HumanMessage(content=prompt_text))
    return messages
