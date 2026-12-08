"""Konfigurasi aplikasi backend yang dimuat dari variabel lingkungan."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Menyimpan seluruh pengaturan lingkungan untuk layanan SharingRAG.

    Attributes:
        DATABASE_URL: URL koneksi SQLAlchemy ke basis data PostgreSQL.
        SECRET_KEY: Kunci rahasia untuk menandatangani token JWT.
        ALGORITHM: Algoritma kriptografi JWT yang digunakan.
        EXPIRED_TOKEN_ACCESS_MINUTES: Masa berlaku token akses dalam menit.
        ALLOWED_HOST: Daftar nama host yang diizinkan oleh TrustedHostMiddleware.
        INITIAL_ADMIN_NAME: Nama lengkap akun administrator awal saat inisialisasi.
        INITIAL_ADMIN_EMAIL: Alamat email akun administrator awal.
        INITIAL_ADMIN_PASSWORD: Kata sandi akun administrator awal.
        QDRANT_URL: Alamat HTTP layanan vektor Qdrant di jaringan internal.
        QDRANT_COLLECTION: Nama koleksi Qdrant untuk menyimpan chunk dokumen.
        OPENROUTER_API_KEY: Kunci API OpenRouter untuk LLM dan embedding.
        OPENROUTER_BASE_URL: URL dasar API OpenRouter yang kompatibel dengan OpenAI.
        OPENROUTER_CHAT_MODEL: Nama model LLM pada OpenRouter untuk generasi jawaban.
        OPENROUTER_EMBEDDING_MODEL: Nama model embedding pada OpenRouter.
        RAG_TOP_K: Jumlah chunk paling relevan yang diambil setiap pertanyaan.
        MAX_UPLOAD_SIZE_MB: Batas maksimum ukuran file dokumen unggahan dalam megabyte.
        CHUNK_MAX_CHARS: Batas maksimum karakter per chunk sebelum dipecah lanjutan.
        DOCLING_DO_OCR: Mengaktifkan OCR pada pipeline PDF Docling untuk halaman atau gambar pindaian.
        DOCLING_TABLE_MODE: Mode struktur tabel Docling (``accurate`` atau ``fast``).
        DOCLING_ARTIFACTS_PATH: Lokasi direktori model Docling pra-unduh di sistem berkas.
        DB_POOL_SIZE: Jumlah koneksi persisten pada pool database PostgreSQL async.
        DB_MAX_OVERFLOW: Jumlah koneksi tambahan maksimum di atas ``DB_POOL_SIZE``.
        DB_POOL_TIMEOUT: Batas waktu tunggu koneksi pool database dalam detik.
        DB_POOL_RECYCLE: Usia maksimum koneksi pool sebelum didaur ulang dalam detik.
        DB_STATEMENT_TIMEOUT_MS: Batas waktu eksekusi per kueri PostgreSQL dalam milidetik.
        PASSWORD_HASH_CONCURRENCY: Batas maksimum operasi Argon2 paralel per worker.
        EXTERNAL_HTTP_TIMEOUT: Batas waktu tunggu panggilan HTTP ke Qdrant dan OpenRouter dalam detik.
        OPENROUTER_MAX_RETRIES: Jumlah percobaan ulang maksimum saat panggilan OpenRouter gagal sementara.
        OPENROUTER_MAX_KEEPALIVE_CONNECTIONS: Jumlah maksimum koneksi keep-alive ke OpenRouter.
        EMBEDDING_BATCH_SIZE: Jumlah teks per batch saat mengirim embedding ke OpenRouter.
        QDRANT_UPSERT_BATCH_SIZE: Jumlah titik vektor per batch saat upsert ke Qdrant.
        QDRANT_MAX_KEEPALIVE_CONNECTIONS: Jumlah maksimum koneksi keep-alive ke Qdrant.
        DOCLING_USE_SUBPROCESS: Mengisolasi konversi Docling ke child process terpisah agar bebas GIL.
        DOCLING_CONCURRENCY: Batas maksimum tugas chunking dokumen paralel per worker.
        DOCLING_MAX_TASKS_PER_CHILD: Jumlah maksimum tugas Docling sebelum child process didaur ulang.
    """

    DATABASE_URL: str = "sqlite:///./sharingrag_local.db"
    SECRET_KEY: str = "sharingrag-default-dev-secret-key-change-me-32"
    ALGORITHM: str = "HS256"
    EXPIRED_TOKEN_ACCESS_MINUTES: int = 1440
    ALLOWED_HOST: list[str] = ["localhost", "127.0.0.1", "backend", "testserver"]

    INITIAL_ADMIN_NAME: str = "Administrator"
    INITIAL_ADMIN_EMAIL: str = "admin@gmail.com"
    INITIAL_ADMIN_PASSWORD: str = "admin123"

    QDRANT_URL: str = "http://qdrant:6333"
    QDRANT_API_KEY: str = ""
    QDRANT_COLLECTION: str = "sharing_rag_chunks"

    OPENROUTER_API_KEY: str = "sk-or-v1-replace-with-your-key"
    OPENROUTER_BASE_URL: str = "https://openrouter.ai/api/v1"
    OPENROUTER_CHAT_MODEL: str = "deepseek/deepseek-v4.1-flash-1017"
    OPENROUTER_EMBEDDING_MODEL: str = "openai/text-embedding-3-small"

    RAG_TOP_K: int = 3
    MAX_UPLOAD_SIZE_MB: int = 15
    CHUNK_MAX_CHARS: int = 2000
    DOCLING_DO_OCR: bool = True
    DOCLING_TABLE_MODE: str = "accurate"
    DOCLING_ARTIFACTS_PATH: str = ""
    DOCLING_USE_SUBPROCESS: bool = True
    DOCLING_CONCURRENCY: int = 1
    DOCLING_MAX_TASKS_PER_CHILD: int = 5

    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 15
    DB_POOL_TIMEOUT: int = 30
    DB_POOL_RECYCLE: int = 1800
    DB_STATEMENT_TIMEOUT_MS: int = 15000
    PASSWORD_HASH_CONCURRENCY: int = 4
    EXTERNAL_HTTP_TIMEOUT: float = 60.0
    OPENROUTER_MAX_RETRIES: int = 1
    OPENROUTER_MAX_KEEPALIVE_CONNECTIONS: int = 60
    EMBEDDING_BATCH_SIZE: int = 64
    QDRANT_UPSERT_BATCH_SIZE: int = 64
    QDRANT_MAX_KEEPALIVE_CONNECTIONS: int = 60

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
