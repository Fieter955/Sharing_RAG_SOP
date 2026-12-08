"""Pengujian pipeline LangGraph RAG async, batasan top-3 chunk, dan isolasi sesi chat."""

from langchain_core.messages import AIMessage

from schemas.chat import SourceChunk


def _register_and_login(client, name: str, email: str, password: str) -> str:
    """Mendaftarkan pengguna baru lalu mengembalikan token akses JWT-nya.

    Args:
        client: Instansi ``TestClient`` FastAPI.
        name: Nama lengkap pengguna uji.
        email: Email akun uji.
        password: Kata sandi akun uji.

    Returns:
        String token akses JWT bearer.
    """
    client.post(
        "/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    login_res = client.post(
        "/auth/login",
        data={"username": email, "password": password},
    )
    return login_res.json()["access_token"]


def test_rag_ask_returns_top_3_chunks_and_isolates_sessions(client, monkeypatch):
    """Memastikan pipeline LangGraph async mengambil maksimal 3 chunk dan mengisolasi sesi.

    Args:
        client: Fixture ``TestClient`` FastAPI.
        monkeypatch: Fixture pytest untuk memalsukan Qdrant dan OpenRouter LLM.
    """
    recorded_top_k: list[int] = []

    async def _fake_search(query: str, top_k: int = 3) -> list[SourceChunk]:
        """Mengembalikan 3 sumber chunk tiruan secara async sekaligus mencatat nilai ``top_k``.

        Args:
            query: Pertanyaan pencarian.
            top_k: Batas jumlah chunk teratas yang diminta.

        Returns:
            Daftar ``SourceChunk`` tiruan sebanyak ``top_k``.
        """
        recorded_top_k.append(top_k)
        return [
            SourceChunk(
                document_id=1,
                filename="kebijakan.pdf",
                heading="Cuti Tahunan",
                heading_hierarchy="Bab 2 > Cuti Tahunan",
                chunk_index=0,
                score=0.91,
                content="Karyawan tetap berhak atas 12 hari cuti tahunan.",
            ),
            SourceChunk(
                document_id=1,
                filename="kebijakan.pdf",
                heading="Prosedur Pengajuan",
                heading_hierarchy="Bab 2 > Prosedur Pengajuan",
                chunk_index=1,
                score=0.87,
                content="Pengajuan cuti diajukan minimal 3 hari sebelumnya.",
            ),
            SourceChunk(
                document_id=1,
                filename="kebijakan.pdf",
                heading="Persetujuan Atasan",
                heading_hierarchy="Bab 2 > Persetujuan Atasan",
                chunk_index=2,
                score=0.82,
                content="Persetujuan diberikan oleh manajer langsung.",
            ),
        ][:top_k]

    class _FakeLLM:
        """Tiruan klien LLM OpenRouter async untuk pengujian deterministik."""

        async def ainvoke(self, messages):
            """Mengembalikan pesan balasan tiruan berbahasa Indonesia secara async.

            Args:
                messages: Daftar pesan input yang diteruskan ke LLM.

            Returns:
                Objek ``AIMessage`` tiruan.
            """
            return AIMessage(
                content="Berdasarkan dokumen kebijakan.pdf, karyawan mendapat 12 hari cuti tahunan."
            )

    monkeypatch.setattr("ai.rag_graph.search_similar_chunks", _fake_search)
    monkeypatch.setattr("ai.rag_graph.get_chat_llm", lambda: _FakeLLM())

    token_user_a = _register_and_login(client, "Andi", "andi@example.com", "Password123!")
    token_user_b = _register_and_login(client, "Sari", "sari@example.com", "Password123!")

    ask_res = client.post(
        "/chat/ask",
        headers={"Authorization": f"Bearer {token_user_a}"},
        json={"question": "Berapa hari jatah cuti tahunan?"},
    )
    assert ask_res.status_code == 200
    body = ask_res.json()
    assert recorded_top_k == [3]
    assert len(body["sources"]) == 3
    assert body["sources"][0]["heading"] == "Cuti Tahunan"
    assert "12 hari cuti" in body["answer"]

    session_id = body["session_id"]

    detail_a = client.get(
        f"/chat/sessions/{session_id}",
        headers={"Authorization": f"Bearer {token_user_a}"},
    )
    assert detail_a.status_code == 200
    messages = detail_a.json()["messages"]
    assert len(messages) == 2
    assert len(messages[1]["sources"]) == 3

    detail_b = client.get(
        f"/chat/sessions/{session_id}",
        headers={"Authorization": f"Bearer {token_user_b}"},
    )
    assert detail_b.status_code == 404


def test_rag_ask_followup_with_existing_session_id(client, monkeypatch):
    """Memastikan permintaan lanjutan dengan ``session_id`` sukses tanpa error ORM expired.

    Args:
        client: Fixture ``TestClient`` FastAPI.
        monkeypatch: Fixture pytest untuk memalsukan pipeline RAG async.
    """
    observed_histories: list[list[dict]] = []

    async def _fake_search(query: str, top_k: int = 3) -> list[SourceChunk]:
        """Mengembalikan chunk referensi tiruan secara async.

        Args:
            query: Pertanyaan pengguna.
            top_k: Batas chunk yang diambil.

        Returns:
            Daftar ``SourceChunk`` tiruan.
        """
        return [
            SourceChunk(
                document_id=1,
                filename="kebijakan.pdf",
                heading="Jam Kerja",
                heading_hierarchy="Kebijakan > Jam Kerja",
                chunk_index=0,
                score=0.92,
                content="Jam kerja berlaku Senin sampai Jumat pukul 09.00-17.00 WIB.",
            )
        ][:top_k]

    async def _fake_rag_pipeline(question: str, history: list[dict]):
        """Mencatat riwayat percakapan yang diterima pipeline lalu mengembalikan jawaban tiruan.

        Args:
            question: Pertanyaan terbaru pengguna.
            history: Riwayat percakapan sebelumnya pada sesi yang sama.

        Returns:
            Tuple berisi jawaban tiruan dan daftar chunk referensi.
        """
        observed_histories.append(list(history))
        chunks = await _fake_search(question, top_k=1)
        return f"Jawaban untuk: {question}", chunks

    monkeypatch.setattr("services.chat.run_rag_pipeline", _fake_rag_pipeline)

    token = _register_and_login(client, "Rina", "rina@example.com", "Password123!")

    first_res = client.post(
        "/chat/ask",
        headers={"Authorization": f"Bearer {token}"},
        json={"question": "Jam berapa mulai kerja?"},
    )
    assert first_res.status_code == 200
    session_id = first_res.json()["session_id"]

    second_res = client.post(
        "/chat/ask",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "session_id": session_id,
            "question": "Apakah berlaku sampai hari Jumat?",
        },
    )
    assert second_res.status_code == 200
    second_body = second_res.json()
    assert second_body["session_id"] == session_id
    assert len(observed_histories) == 2
    assert len(observed_histories[0]) == 0
    assert len(observed_histories[1]) == 2
    assert observed_histories[1][0]["role"] == "user"
    assert observed_histories[1][1]["role"] == "assistant"

    detail_res = client.get(
        f"/chat/sessions/{session_id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert detail_res.status_code == 200
    assert len(detail_res.json()["messages"]) == 4
