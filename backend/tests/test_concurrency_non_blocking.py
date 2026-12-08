"""Pengujian konkurensi async dan pembuktian bebas event-loop blocking untuk 50 pengguna."""

import asyncio
import time

import httpx
from langchain_core.messages import AIMessage
import pytest
from qdrant_client.http.exceptions import UnexpectedResponse
from sqlalchemy import select

import ai.vectorstore as vectorstore
import core.security as security
from core.config import settings
from core.exceptions import ExternalServiceError, InvalidArgumentError
from db.base import Base
from main import app
from models.document import Document
from schemas.chat import ChatAskRequest, SourceChunk
from services.auth import authenticate_user
from services.chat import ask_question
from services.document import delete_document, ingest_document, read_upload_bytes_limited
from services.user import ensure_initial_admin, register_user
from schemas.user import UserRegister


async def _init_async_test_db(test_db_factory) -> None:
    """Menginisialisasi tabel dan akun admin awal pada engine database async pengujian.

    Args:
        test_db_factory: Fixture pasangan ``(test_engine, TestingSessionLocal)``.
    """
    test_engine, session_factory = test_db_factory
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with session_factory() as db:
        await ensure_initial_admin(db)


@pytest.mark.asyncio
async def test_fifty_concurrent_chat_requests_are_non_blocking(test_db_factory, monkeypatch):
    """Memastikan 50 permintaan chat bersamaan selesai konkuren tanpa memblokir event loop.

    Args:
        test_db_factory: Fixture penyedia engine dan session factory async terisolasi.
        monkeypatch: Fixture pytest untuk memalsukan pencarian Qdrant dan panggilan OpenRouter.
    """
    await _init_async_test_db(test_db_factory)
    test_engine, _ = test_db_factory

    async def _fake_search(query: str, top_k: int = 3) -> list[SourceChunk]:
        """Mensimulasikan latensi retrieval Qdrant async tanpa memblokir loop.

        Args:
            query: Pertanyaan pengguna.
            top_k: Jumlah chunk teratas yang diambil.

        Returns:
            Daftar 3 ``SourceChunk`` tiruan.
        """
        await asyncio.sleep(0.05)
        return [
            SourceChunk(
                document_id=1,
                filename="panduan.pdf",
                heading=f"Sub Judul {idx + 1}",
                heading_hierarchy=f"Bab 1 > Sub Judul {idx + 1}",
                chunk_index=idx,
                score=0.95 - (idx * 0.03),
                content=f"Konten chunk referensi ke-{idx + 1} untuk pengujian konkurensi.",
            )
            for idx in range(top_k)
        ]

    class _FakeAsyncLLM:
        """Tiruan klien LLM async dengan simulasi jeda jaringan I/O."""

        async def ainvoke(self, messages):
            """Mensimulasikan panggilan LLM async berdurasi 250 ms tanpa memblokir event loop.

            Args:
                messages: Daftar pesan masukan ke LLM.

            Returns:
                Objek ``AIMessage`` tiruan.
            """
            await asyncio.sleep(0.25)
            return AIMessage(content="Jawaban ringkas terverifikasi untuk uji konkurensi.")

    monkeypatch.setattr("ai.rag_graph.search_similar_chunks", _fake_search)
    monkeypatch.setattr("ai.rag_graph.get_chat_llm", lambda: _FakeAsyncLLM())

    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as async_client:
            reg_res = await async_client.post(
                "/auth/register",
                json={
                    "name": "Penguji Konkurensi",
                    "email": "konkuren@example.com",
                    "password": "Password123!",
                },
            )
            assert reg_res.status_code == 201

            login_res = await async_client.post(
                "/auth/login",
                data={"username": "konkuren@example.com", "password": "Password123!"},
            )
            assert login_res.status_code == 200
            token = login_res.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            async def _send_chat(index: int) -> httpx.Response:
                """Mengirim satu permintaan tanya jawab RAG untuk pengguna ke-``index``.

                Args:
                    index: Nomor urut permintaan konkuren.

                Returns:
                    Objek ``httpx.Response`` dari endpoint ``/chat/ask``.
                """
                return await async_client.post(
                    "/chat/ask",
                    headers=headers,
                    json={"question": f"Pertanyaan konkuren nomor {index}?"},
                )

            async def _ping_health() -> tuple[int, float]:
                """Mengukur responsivitas endpoint ``/health`` di tengah beban 50 chat aktif.

                Returns:
                    Tuple ``(status_code, durasi_detik)`` permintaan health check.
                """
                ping_start = time.perf_counter()
                res = await async_client.get("/health")
                return res.status_code, time.perf_counter() - ping_start

            started_at = time.perf_counter()
            chat_tasks = [_send_chat(idx) for idx in range(50)]
            health_tasks = [_ping_health() for _ in range(5)]
            results = await asyncio.gather(*chat_tasks, *health_tasks)
            total_elapsed = time.perf_counter() - started_at

            chat_responses = results[:50]
            health_results = results[50:]

            for res in chat_responses:
                assert res.status_code == 200
                body = res.json()
                assert body["session_id"] > 0
                assert len(body["sources"]) == 3

            for status_code, ping_duration in health_results:
                assert status_code == 200
                assert ping_duration < 1.0

            assert total_elapsed < 5.0
    finally:
        await test_engine.dispose()


@pytest.mark.asyncio
async def test_document_upload_offloads_chunking_without_blocking_health(test_db_factory, monkeypatch):
    """Memastikan pemotongan dokumen di-offload ke worker thread tanpa memblokir endpoint lain.

    Args:
        test_db_factory: Fixture penyedia engine dan session factory async terisolasi.
        monkeypatch: Fixture pytest untuk mensimulasikan fungsi chunker CPU-bound.
    """
    await _init_async_test_db(test_db_factory)
    test_engine, _ = test_db_factory

    def _slow_sync_chunker(
        file_bytes: bytes,
        filename: str,
        file_type: str,
        max_chunk_chars: int,
    ) -> list[dict]:
        """Mensimulasikan pemrosesan PDF/DOCX sinkron yang berat secara CPU selama 300 ms.

        Args:
            file_bytes: Data biner berkas dokumen.
            filename: Nama berkas asli.
            file_type: Ekstensi berkas dokumen.
            max_chunk_chars: Batas karakter maksimum per chunk.

        Returns:
            Daftar satu chunk tiruan untuk pengujian.
        """
        time.sleep(0.3)
        return [
            {
                "heading": "Bab Uji",
                "heading_hierarchy": "Bab Uji",
                "chunk_index": 0,
                "content": "Isi dokumen uji non-blocking.",
            }
        ]

    async def _fake_upsert(document_id: int, filename: str, chunks: list[dict]) -> None:
        """Melewati pemanggilan Qdrant sungguhan selama pengujian offload thread.

        Args:
            document_id: ID dokumen.
            filename: Nama berkas.
            chunks: Daftar chunk dokumen.
        """
        await asyncio.sleep(0.01)

    monkeypatch.setattr("services.document.split_document_by_subheadings", _slow_sync_chunker)
    monkeypatch.setattr("services.document.upsert_document_chunks", _fake_upsert)

    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as async_client:
            login_res = await async_client.post(
                "/auth/login",
                data={
                    "username": settings.INITIAL_ADMIN_EMAIL,
                    "password": settings.INITIAL_ADMIN_PASSWORD,
                },
            )
            assert login_res.status_code == 200
            admin_token = login_res.json()["access_token"]

            upload_task = asyncio.create_task(
                async_client.post(
                    "/documents/upload",
                    headers={"Authorization": f"Bearer {admin_token}"},
                    files={"file": ("berat.txt", b"# Bab Uji\nIsi dokumen.", "text/plain")},
                )
            )
            await asyncio.sleep(0.05)

            health_start = time.perf_counter()
            health_res = await async_client.get("/health")
            health_elapsed = time.perf_counter() - health_start

            upload_res = await upload_task
            assert upload_res.status_code == 201
            assert health_res.status_code == 200
            assert health_elapsed < 0.2
    finally:
        await test_engine.dispose()


@pytest.mark.asyncio
async def test_fifty_concurrent_chats_keep_event_loop_lag_minimal(test_db_factory, monkeypatch):
    """Memastikan 50 request chat konkuren tidak menimbulkan event-loop lag yang berarti.

    Args:
        test_db_factory: Fixture penyedia engine dan session factory async terisolasi.
        monkeypatch: Fixture pytest untuk memalsukan retrieval Qdrant dan OpenRouter LLM.
    """
    await _init_async_test_db(test_db_factory)
    test_engine, _ = test_db_factory

    async def _fake_search(query: str, top_k: int = 3) -> list[SourceChunk]:
        """Mensimulasikan retrieval Qdrant async ringan tanpa memblokir event loop.

        Args:
            query: Pertanyaan pencarian.
            top_k: Jumlah chunk teratas.

        Returns:
            Daftar ``SourceChunk`` tiruan sebanyak ``top_k``.
        """
        await asyncio.sleep(0.04)
        return [
            SourceChunk(
                document_id=1,
                filename="kebijakan.pdf",
                heading=f"Bagian {idx + 1}",
                heading_hierarchy=f"Bab 1 > Bagian {idx + 1}",
                chunk_index=idx,
                score=0.95 - (idx * 0.02),
                content=f"Konten referensi ke-{idx + 1}.",
            )
            for idx in range(top_k)
        ]

    class _FakeAsyncLLM:
        """Tiruan klien LLM async untuk menguji jitter event loop."""

        async def ainvoke(self, messages):
            """Mensimulasikan generasi jawaban async tanpa memblokir loop.

            Args:
                messages: Daftar pesan masukan ke LLM.

            Returns:
                Objek ``AIMessage`` tiruan.
            """
            await asyncio.sleep(0.15)
            return AIMessage(content="Jawaban non-blocking terverifikasi.")

    monkeypatch.setattr("ai.rag_graph.search_similar_chunks", _fake_search)
    monkeypatch.setattr("ai.rag_graph.get_chat_llm", lambda: _FakeAsyncLLM())

    loop = asyncio.get_running_loop()
    stop_monitor = asyncio.Event()
    max_lag = 0.0

    async def _monitor_loop_lag() -> None:
        """Mengukur keterlambatan jadwal event loop setiap 10 milidetik."""
        nonlocal max_lag
        expected = loop.time() + 0.01
        while not stop_monitor.is_set():
            await asyncio.sleep(0.01)
            now = loop.time()
            lag = max(0.0, now - expected)
            if lag > max_lag:
                max_lag = lag
            expected = now + 0.01

    transport = httpx.ASGITransport(app=app)
    monitor_task = asyncio.create_task(_monitor_loop_lag())
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as async_client:
            await async_client.post(
                "/auth/register",
                json={
                    "name": "Penguji Lag",
                    "email": "lagtest@example.com",
                    "password": "Password123!",
                },
            )
            login_res = await async_client.post(
                "/auth/login",
                data={"username": "lagtest@example.com", "password": "Password123!"},
            )
            token = login_res.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            responses = await asyncio.gather(
                *[
                    async_client.post(
                        "/chat/ask",
                        headers=headers,
                        json={"question": f"Pertanyaan lag monitor ke-{idx}?"},
                    )
                    for idx in range(50)
                ]
            )
            for res in responses:
                assert res.status_code == 200
    finally:
        stop_monitor.set()
        await monitor_task
        await test_engine.dispose()

    assert max_lag < 0.5


@pytest.mark.asyncio
async def test_fifty_concurrent_logins_bounded_and_release_db_transaction(test_db_factory, monkeypatch):
    """Memastikan 50 login paralel dibatasi semafor Argon2, tidak menahan DB, dan tidak memblokir health.

    Args:
        test_db_factory: Fixture penyedia engine dan session factory async terisolasi.
        monkeypatch: Fixture pytest untuk memantau transaksi DB saat verifikasi sandi.
    """
    await _init_async_test_db(test_db_factory)
    test_engine, session_factory = test_db_factory

    async with session_factory() as db:
        await register_user(
            UserRegister(
                name="Pengguna Burst",
                email="burst@example.com",
                password="Password123!",
            ),
            db,
        )

    observed_in_tx: list[bool] = []
    original_verify = security.verify_password_async

    async with session_factory() as direct_db:
        async def _spy_verify(plain_password: str, hashed_password: str) -> bool:
            """Merekam status transaksi DB sebelum menjalankan verifikasi Argon2.

            Args:
                plain_password: Kata sandi teks polos masukan pengguna.
                hashed_password: Hash kata sandi tersimpan.

            Returns:
                Hasil verifikasi kata sandi boolean.
            """
            observed_in_tx.append(direct_db.in_transaction())
            return await original_verify(plain_password, hashed_password)

        monkeypatch.setattr("services.auth.verify_password_async", _spy_verify)
        auth_result = await authenticate_user("burst@example.com", "Password123!", direct_db)
        assert auth_result["user"]["email"] == "burst@example.com"
        assert observed_in_tx == [False]

    monkeypatch.undo()
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as async_client:
            login_tasks = [
                async_client.post(
                    "/auth/login",
                    data={"username": "burst@example.com", "password": "Password123!"},
                )
                for _ in range(50)
            ]
            health_tasks = [async_client.get("/health") for _ in range(5)]
            results = await asyncio.gather(*login_tasks, *health_tasks)

            for res in results[:50]:
                assert res.status_code == 200
            for res in results[50:]:
                assert res.status_code == 200
    finally:
        await test_engine.dispose()


@pytest.mark.asyncio
async def test_ingest_document_releases_tx_before_qdrant_and_compensates_on_failure(
    test_db_factory,
    monkeypatch,
):
    """Memastikan unggah dokumen melepas transaksi DB sebelum Qdrant dan menghapus baris jika gagal.

    Args:
        test_db_factory: Fixture penyedia engine dan session factory async terisolasi.
        monkeypatch: Fixture pytest untuk memalsukan ``upsert_document_chunks``.
    """
    await _init_async_test_db(test_db_factory)
    test_engine, session_factory = test_db_factory

    async with session_factory() as db:
        admin_user = await ensure_initial_admin(db)
        tx_state_during_upsert: list[bool] = []

        async def _failing_upsert(document_id: int, filename: str, chunks: list[dict]) -> None:
            """Memeriksa status transaksi lalu mensimulasikan kegagalan Qdrant/OpenRouter.

            Args:
                document_id: ID dokumen yang sedang diindeks.
                filename: Nama berkas dokumen.
                chunks: Daftar chunk dokumen.

            Raises:
                ExternalServiceError: Selalu dilempar untuk menguji compensating delete.
            """
            tx_state_during_upsert.append(db.in_transaction())
            raise ExternalServiceError("Simulasi Qdrant gagal saat upsert.")

        monkeypatch.setattr("services.document.upsert_document_chunks", _failing_upsert)

        with pytest.raises(ExternalServiceError):
            await ingest_document(
                file_bytes=b"# Bab 1\nKonten uji compensating delete.",
                filename="gagal.txt",
                admin_user=admin_user,
                db=db,
            )

        assert tx_state_during_upsert == [False]
        remaining = await db.execute(select(Document))
        assert remaining.scalars().all() == []

    await test_engine.dispose()


@pytest.mark.asyncio
async def test_delete_document_releases_tx_before_qdrant_delete(test_db_factory, monkeypatch):
    """Memastikan penghapusan dokumen melepas transaksi DB sebelum menghapus vektor di Qdrant.

    Args:
        test_db_factory: Fixture penyedia engine dan session factory async terisolasi.
        monkeypatch: Fixture pytest untuk memantau status transaksi selama penghapusan vektor.
    """
    await _init_async_test_db(test_db_factory)
    test_engine, session_factory = test_db_factory

    async with session_factory() as db:
        admin_user = await ensure_initial_admin(db)

        async def _noop_upsert(document_id: int, filename: str, chunks: list[dict]) -> None:
            """Melewati upsert Qdrant sungguhan saat menyiapkan dokumen uji.

            Args:
                document_id: ID dokumen.
                filename: Nama berkas.
                chunks: Daftar chunk dokumen.
            """
            pass

        monkeypatch.setattr("services.document.upsert_document_chunks", _noop_upsert)
        doc = await ingest_document(
            file_bytes=b"# Judul\nIsi dokumen untuk uji hapus.",
            filename="hapus.txt",
            admin_user=admin_user,
            db=db,
        )

        tx_state_during_delete: list[bool] = []

        async def _spy_delete(document_id: int) -> None:
            """Mencatat status transaksi DB saat menghapus titik vektor di Qdrant.

            Args:
                document_id: ID dokumen target.
            """
            tx_state_during_delete.append(db.in_transaction())

        monkeypatch.setattr("services.document.delete_document_chunks", _spy_delete)
        deleted_id = await delete_document(doc.id, db)

        assert deleted_id == doc.id
        assert tx_state_during_delete == [False]

    await test_engine.dispose()


@pytest.mark.asyncio
async def test_read_upload_bytes_limited_rejects_oversized_stream_early():
    """Memastikan pembacaan stream upload berhenti lebih awal saat ukuran melewati batas."""

    class _FakeOversizedUpload:
        """Tiruan stream berkas unggahan bertahap untuk memantau jumlah pembacaan."""

        def __init__(self):
            """Menginisialisasi penghitung chunk baca dan status penutupan stream."""
            self.read_calls = 0
            self.closed = False

        async def read(self, size: int = -1) -> bytes:
            """Mengembalikan blok biner 1 MiB per pemanggilan tanpa batas hingga ditolak.

            Args:
                size: Ukuran baca yang diminta pemanggil.

            Returns:
                Blok byte berukuran 1 MiB.
            """
            self.read_calls += 1
            return b"x" * (1024 * 1024)

        async def close(self) -> None:
            """Menandai stream telah ditutup secara bersih."""
            self.closed = True

    fake_upload = _FakeOversizedUpload()
    with pytest.raises(InvalidArgumentError):
        await read_upload_bytes_limited(fake_upload, max_bytes=2 * 1024 * 1024)

    assert fake_upload.read_calls == 3
    assert fake_upload.closed is True


@pytest.mark.asyncio
async def test_search_similar_chunks_caches_collection_check_and_recovers_404(monkeypatch):
    """Memastikan pemeriksaan koleksi Qdrant di-cache dan pulih otomatis jika koleksi hilang (404).

    Args:
        monkeypatch: Fixture pytest untuk memalsukan klien Qdrant dan embedding OpenRouter.
    """
    vectorstore._collection_ready = False

    class _FakePoint:
        """Tiruan titik vektor keluaran ``query_points`` Qdrant."""

        def __init__(self):
            """Menginisialisasi skor dan payload chunk tiruan."""
            self.score = 0.91
            self.payload = {
                "document_id": 1,
                "filename": "uji.txt",
                "heading": "Sub Judul",
                "heading_hierarchy": "Bab 1 > Sub Judul",
                "chunk_index": 0,
                "content": "Konten hasil cache.",
            }

    class _FakeQueryResponse:
        """Tiruan objek respons ``query_points`` Qdrant."""

        def __init__(self, points):
            """Menyimpan daftar titik hasil pencarian.

            Args:
                points: Daftar titik hasil kemiripan vektor.
            """
            self.points = points

    class _FakeEmbeddings:
        """Tiruan klien embedding OpenRouter async."""

        async def aembed_query(self, query: str) -> list[float]:
            """Mengembalikan vektor query tiruan berdimensi tetap.

            Args:
                query: Teks pertanyaan pengguna.

            Returns:
                Daftar float vektor tiruan.
            """
            return [0.1, 0.2, 0.3]

    class _FakeQdrantClient:
        """Tiruan ``AsyncQdrantClient`` untuk menghitung pemanggilan ``collection_exists``."""

        def __init__(self):
            """Menginisialisasi penghitung pemanggilan dan mode kegagalan 404."""
            self.exists_calls = 0
            self.raise_404 = False

        async def collection_exists(self, collection_name: str) -> bool:
            """Mencatat jumlah pemeriksaan eksistensi koleksi Qdrant.

            Args:
                collection_name: Nama koleksi Qdrant target.

            Returns:
                Selalu ``True`` untuk simulasi koleksi tersedia.
            """
            self.exists_calls += 1
            return True

        async def query_points(self, **kwargs):
            """Mengembalikan hasil pencarian atau melempar 404 saat mode uji diaktifkan.

            Args:
                **kwargs: Argumen kueri Qdrant.

            Returns:
                Instansi ``_FakeQueryResponse`` berisi satu titik tiruan.

            Raises:
                UnexpectedResponse: Saat ``raise_404`` bernilai ``True``.
            """
            if self.raise_404:
                raise UnexpectedResponse(
                    status_code=404,
                    reason_phrase="Not Found",
                    content=b"Collection not found",
                    headers={},
                )
            return _FakeQueryResponse([_FakePoint()])

    fake_client = _FakeQdrantClient()
    monkeypatch.setattr("ai.vectorstore.get_qdrant_client", lambda: fake_client)
    monkeypatch.setattr("ai.vectorstore.get_embeddings", lambda: _FakeEmbeddings())

    first = await vectorstore.search_similar_chunks("pertanyaan satu", top_k=3)
    second = await vectorstore.search_similar_chunks("pertanyaan dua", top_k=3)
    assert len(first) == 1
    assert len(second) == 1
    assert fake_client.exists_calls == 1

    fake_client.raise_404 = True
    missing = await vectorstore.search_similar_chunks("pertanyaan tiga", top_k=3)
    assert missing == []
    assert vectorstore._collection_ready is False


@pytest.mark.asyncio
async def test_ask_question_only_passes_last_six_history_messages(test_db_factory, monkeypatch):
    """Memastikan ``ask_question`` hanya memuat 6 pesan terakhir untuk konteks LLM.

    Args:
        test_db_factory: Fixture penyedia engine dan session factory async terisolasi.
        monkeypatch: Fixture pytest untuk menangkap riwayat yang diteruskan ke pipeline RAG.
    """
    await _init_async_test_db(test_db_factory)
    test_engine, session_factory = test_db_factory

    captured_histories: list[list[dict]] = []

    async def _fake_pipeline(question: str, history: list[dict] | None = None):
        """Mencatat riwayat yang diterima pipeline lalu mengembalikan jawaban tiruan.

        Args:
            question: Pertanyaan terbaru.
            history: Daftar riwayat percakapan yang dikirim dari service.

        Returns:
            Tuple jawaban tiruan dan satu chunk referensi.
        """
        captured_histories.append(list(history or []))
        return (
            f"Jawaban: {question}",
            [
                SourceChunk(
                    document_id=1,
                    filename="panduan.txt",
                    heading="Ringkasan",
                    heading_hierarchy="Ringkasan",
                    chunk_index=0,
                    score=0.9,
                    content="Referensi ringkas.",
                )
            ],
        )

    monkeypatch.setattr("services.chat.run_rag_pipeline", _fake_pipeline)

    async with session_factory() as db:
        user = await register_user(
            UserRegister(
                name="Penguji Riwayat",
                email="history6@example.com",
                password="Password123!",
            ),
            db,
        )

        session_id: int | None = None
        for idx in range(5):
            res = await ask_question(
                user=user,
                payload=ChatAskRequest(
                    session_id=session_id,
                    question=f"Pertanyaan ke-{idx + 1}",
                ),
                db=db,
            )
            session_id = res.session_id

        assert len(captured_histories) == 5
        assert len(captured_histories[-1]) == 6
        assert captured_histories[-1][0]["content"] == "Pertanyaan ke-2"
        assert captured_histories[-1][-1]["content"] == "Jawaban: Pertanyaan ke-4"

    await test_engine.dispose()
