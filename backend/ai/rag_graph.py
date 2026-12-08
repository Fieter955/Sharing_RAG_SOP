"""Orkestrasi pipeline Retrieval-Augmented Generation async menggunakan LangGraph."""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from ai.llm import get_chat_llm
from ai.prompts import build_rag_messages
from ai.vectorstore import search_similar_chunks
from core.config import settings
from core.exceptions import ExternalServiceError
from schemas.chat import SourceChunk


class RAGState(TypedDict):
    """Struktur state yang mengalir antar node pada graf LangGraph RAG.

    Attributes:
        question: Pertanyaan pengguna yang sedang diproses.
        history: Riwayat percakapan sebelumnya pada sesi yang sama.
        retrieved_chunks: Daftar chunk hasil pencarian vektor Qdrant.
        answer: Jawaban akhir yang dihasilkan oleh model LLM.
    """

    question: str
    history: list[dict]
    retrieved_chunks: list[SourceChunk]
    answer: str


async def retrieve_node(state: RAGState) -> dict:
    """Mengambil potongan dokumen paling relevan dari Qdrant secara async sesuai ``RAG_TOP_K``.

    Args:
        state: State graf LangGraph saat ini.

    Returns:
        Dictionary pembaruan field ``retrieved_chunks``.
    """
    chunks = await search_similar_chunks(
        query=state["question"],
        top_k=settings.RAG_TOP_K,
    )
    return {"retrieved_chunks": chunks}


async def generate_node(state: RAGState) -> dict:
    """Menghasilkan jawaban LLM dari OpenRouter secara async berdasarkan chunk referensi.

    Args:
        state: State graf LangGraph berisi pertanyaan, riwayat, dan ``retrieved_chunks``.

    Returns:
        Dictionary pembaruan field ``answer``.

    Raises:
        ExternalServiceError: Jika pemanggilan ke API LLM OpenRouter gagal.
    """
    chunks = state.get("retrieved_chunks", [])
    if not chunks:
        return {
            "answer": (
                "Belum ada dokumen relevan yang terindeks di basis pengetahuan untuk menjawab "
                "pertanyaan Anda. Silakan minta Admin mengunggah dokumen terkait terlebih dahulu."
            )
        }

    messages = build_rag_messages(
        question=state["question"],
        chunks=chunks,
        history=state.get("history", []),
    )

    try:
        llm = get_chat_llm()
        response = await llm.ainvoke(messages)
        content = response.content if isinstance(response.content, str) else str(response.content)
        return {"answer": content.strip()}
    except ExternalServiceError:
        raise
    except Exception as exc:
        raise ExternalServiceError(
            f"Gagal menghasilkan jawaban dari OpenRouter: {exc}"
        ) from exc


def _build_rag_graph():
    """Merakit dan mengompilasi StateGraph LangGraph untuk alur retrieve dan generate.

    Returns:
        Graf LangGraph terkompilasi yang siap dijalankan.
    """
    workflow = StateGraph(RAGState)
    workflow.add_node("retrieve", retrieve_node)
    workflow.add_node("generate", generate_node)
    workflow.add_edge(START, "retrieve")
    workflow.add_edge("retrieve", "generate")
    workflow.add_edge("generate", END)
    return workflow.compile()


rag_graph = _build_rag_graph()


async def run_rag_pipeline(
    question: str,
    history: list[dict] | None = None,
) -> tuple[str, list[SourceChunk]]:
    """Menjalankan pipeline LangGraph RAG secara async dan non-blocking untuk satu pertanyaan.

    Args:
        question: Pertanyaan teks dari pengguna.
        history: Daftar riwayat pesan sebelumnya; opsional.

    Returns:
        Tuple berisi ``(answer, retrieved_chunks)`` dengan maksimal 3 chunk referensi.
    """
    final_state = await rag_graph.ainvoke(
        {
            "question": question,
            "history": history or [],
            "retrieved_chunks": [],
            "answer": "",
        }
    )
    return final_state["answer"], final_state["retrieved_chunks"]
