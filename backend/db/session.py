"""Konfigurasi engine async dan session factory SQLAlchemy."""

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from core.config import settings


def _build_async_database_url(raw_url: str) -> str:
    """Mengonversi URL koneksi database sinkron menjadi URL driver async yang kompatibel.

    Args:
        raw_url: URL koneksi database mentah dari konfigurasi lingkungan.

    Returns:
        URL koneksi database dengan skema driver async (``asyncpg`` atau ``aiosqlite``).
    """
    if raw_url.startswith("postgresql+psycopg2://"):
        return raw_url.replace("postgresql+psycopg2://", "postgresql+asyncpg://", 1)
    if raw_url.startswith("postgresql://"):
        return raw_url.replace("postgresql://", "postgresql+asyncpg://", 1)
    if raw_url.startswith("postgres://"):
        return raw_url.replace("postgres://", "postgresql+asyncpg://", 1)
    if raw_url.startswith("sqlite:///") and not raw_url.startswith("sqlite+aiosqlite:///"):
        return raw_url.replace("sqlite:///", "sqlite+aiosqlite:///", 1)
    return raw_url


def _create_engine() -> AsyncEngine:
    """Membuat instansi ``AsyncEngine`` SQLAlchemy sesuai dialek database aktif.

    Returns:
        Instansi ``AsyncEngine`` yang telah dikonfigurasi untuk konkurensi non-blocking.
    """
    async_url = _build_async_database_url(settings.DATABASE_URL)
    if async_url.startswith("sqlite+"):
        return create_async_engine(
            async_url,
            connect_args={"check_same_thread": False},
        )
    return create_async_engine(
        async_url,
        pool_pre_ping=True,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_timeout=settings.DB_POOL_TIMEOUT,
        pool_recycle=settings.DB_POOL_RECYCLE,
        connect_args={
            "command_timeout": settings.DB_POOL_TIMEOUT,
            "server_settings": {
                "statement_timeout": str(settings.DB_STATEMENT_TIMEOUT_MS),
            },
        },
    )


engine = _create_engine()

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)
