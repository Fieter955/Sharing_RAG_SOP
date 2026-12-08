"""Konfigurasi fixture pytest async menggunakan SQLite aiosqlite terisolasi per kasus uji."""

import asyncio

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from api.deps import get_db
import main
from models.chat import ChatMessage, ChatSession
from models.document import Document
from models.user import User


@pytest.fixture()
def test_db_factory(tmp_path, monkeypatch):
    """Menyediakan engine dan session factory async terisolasi untuk setiap pengujian.

    Mengonfigurasi mode WAL SQLite agar banyak sesi async konkuren berjalan aman
    tanpa menulis berkas database ke direktori kerja proyek.

    Args:
        tmp_path: Fixture pytest untuk direktori sementara per pengujian.
        monkeypatch: Fixture pytest untuk mengganti engine dan session factory di ``main``.

    Yields:
        Tuple berisi ``(test_engine, TestingSessionLocal)`` siap pakai.
    """
    registered_models = (User, Document, ChatSession, ChatMessage)
    assert len(registered_models) == 4

    db_file = tmp_path / "test_sharingrag.db"
    test_engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 30},
    )

    @event.listens_for(test_engine.sync_engine, "connect")
    def _enable_sqlite_wal(dbapi_connection, _connection_record):
        """Mengaktifkan mode journal WAL dan busy timeout SQLite pada setiap koneksi baru.

        Args:
            dbapi_connection: Objek koneksi mentah DBAPI.
            _connection_record: Catatan koneksi pool SQLAlchemy yang tidak digunakan.
        """
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA busy_timeout=30000;")
        cursor.close()

    TestingSessionLocal = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )

    monkeypatch.setattr(main, "engine", test_engine)
    monkeypatch.setattr(main, "AsyncSessionLocal", TestingSessionLocal)

    async def _override_get_db():
        """Menyediakan sesi database async terisolasi sebagai pengganti ``get_db``.

        Yields:
            Sesi database ``AsyncSession`` pengujian.
        """
        async with TestingSessionLocal() as session:
            yield session

    main.app.dependency_overrides[get_db] = _override_get_db
    try:
        yield test_engine, TestingSessionLocal
    finally:
        main.app.dependency_overrides.clear()
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            asyncio.run(test_engine.dispose())


@pytest.fixture()
def client(test_db_factory):
    """Menyediakan FastAPI ``TestClient`` dengan siklus hidup async terinisialisasi.

    Args:
        test_db_factory: Fixture penyedia engine dan session factory async terisolasi.

    Yields:
        Objek ``TestClient`` siap pakai untuk menguji endpoint HTTP.
    """
    with TestClient(main.app, base_url="http://testserver") as test_client:
        yield test_client
