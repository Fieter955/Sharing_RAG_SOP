# Dokumentasi Arsitektur & Inventaris Kode SharingRAG

Dokumen ini menjadi sumber rujukan utama (*Single Source of Truth*) untuk mencegah duplikasi endpoint, fungsi backend, maupun komponen frontend di seluruh proyek **SharingRAG**.

---

## 1. Arsitektur & Isolasi Jaringan Docker Compose

Seluruh layanan dijalankan di dalam jaringan internal `rag_internal` (`driver: bridge`):

| Layanan | Image / Build | Port Internal (`expose`) | Port Host (`ports`) | Peran |
| :--- | :--- | :--- | :--- | :--- |
| `frontend` | `./frontend` (`node:22-alpine`) | `3000` | **`3012:3000`** | UI Next.js 15 & reverse-proxy ke backend FastAPI |
| `backend` | `./backend` (`python:3.12-slim`) | `8000` | **Tidak diekspos** | REST API FastAPI async (2 worker Uvicorn), chunker sub judul, dan LangGraph RAG |
| `postgres` | `postgres:16-alpine` | `5432` | **Tidak diekspos** | Basis data akun pengguna, metadata dokumen, dan riwayat chat |
| `qdrant` | `qdrant/qdrant:v1.13.6` | `6333` | **Tidak diekspos** | Vector database untuk chunk berbasis sub judul |

---

## 2. Daftar Endpoint Backend FastAPI

| Method | Path | Akses Peran | Fungsi & Handler |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Publik (internal Docker) | `api/routes/health.py::health_check` — Mengecek status layanan backend, model chat, dan `top_k`. |
| `POST` | `/auth/register` | Publik | `api/routes/auth.py::register` — Mendaftarkan akun baru dengan peran bawaan `user`. |
| `POST` | `/auth/login` | Publik | `api/routes/auth.py::login` — Autentikasi OAuth2 form (`username`, `password`) mengembalikan token JWT dan profil ringkas. |
| `GET` | `/users/me` | Terautentikasi | `api/routes/user.py::get_me` — Mengambil profil pengguna aktif tanpa kata sandi. |
| `GET` | `/users/` | `admin` | `api/routes/user.py::get_all_users` — Mengambil daftar seluruh pengguna terdaftar. |
| `PATCH` | `/users/{user_id}/role` | `admin` | `api/routes/user.py::change_user_role` — Mengubah peran pengguna (`admin`/`user`) tanpa memperbolehkan self-demotion. |
| `POST` | `/documents/upload` | `admin` | `api/routes/document.py::upload_document` — Mengunggah `.pdf`/`.docx`/`.txt` (maks 15 MB), memecah per sub judul di worker thread, dan menyimpan ke PostgreSQL + Qdrant secara non-blocking. |
| `GET` | `/documents/` | Terautentikasi | `api/routes/document.py::get_documents` — Mengambil daftar dokumen terindeks beserta daftar sub judulnya. |
| `DELETE` | `/documents/{document_id}` | `admin` | `api/routes/document.py::remove_document` — Menghapus dokumen dari Qdrant dan PostgreSQL secara async. |
| `POST` | `/chat/ask` | Terautentikasi | `api/routes/chat.py::ask_rag` — Menjalankan pipeline LangGraph RAG async (`top_k=3`) tanpa menahan lock DB saat LLM I/O dan mengembalikan jawaban + 3 referensi chunk. |
| `GET` | `/chat/sessions` | Terautentikasi | `api/routes/chat.py::get_sessions` — Mengambil riwayat sesi percakapan milik pengguna aktif. |
| `GET` | `/chat/sessions/{session_id}` | Terautentikasi | `api/routes/chat.py::get_session` — Mengambil seluruh pesan dan sitasi chunk pada satu sesi milik pengguna aktif. |
| `DELETE` | `/chat/sessions/{session_id}` | Terautentikasi | `api/routes/chat.py::remove_session` — Menghapus sesi percakapan milik pengguna aktif. |

---

## 3. Daftar Route Proxy Next.js (`frontend/src/app/api/`)

| Route Next.js | Target Backend FastAPI | Fungsi |
| :--- | :--- | :--- |
| `POST /api/auth/login` | `POST /auth/login` | Mengonversi JSON ke form OAuth2, menyimpan JWT di cookie `HttpOnly` (`sharingrag_token`), mengembalikan profil `user`. |
| `POST /api/auth/register` | `POST /auth/register` | Meneruskan payload registrasi akun `user` baru. |
| `POST /api/auth/logout` | — | Menghapus cookie `sharingrag_token`. |
| `GET /api/auth/me` | `GET /users/me` | Membaca cookie token lalu meneruskan stream profil pengguna aktif secara pass-through. |
| `ALL /api/[...path]` | `/{path}` (`documents`, `chat`, `users`, `health`) | Reverse-proxy tervalidasi allowlist dengan batas ukuran awal `16 MiB`, timeout per route (`AbortSignal`), pembatalan otomatis saat klien putus, serta streaming request & response pass-through tanpa *double JSON parse/stringify*. |

---

## 4. Inventaris Modul & Fungsi Backend (`backend/`)

### Layer `core/`
- `core/config.py`: `Settings` (`BaseSettings`) + `settings` untuk seluruh variabel lingkungan termasuk pool database async (`DB_POOL_SIZE=10`, `DB_MAX_OVERFLOW=15`, `DB_POOL_TIMEOUT`, `DB_POOL_RECYCLE`, `DB_STATEMENT_TIMEOUT_MS`), pembatas Argon2 (`PASSWORD_HASH_CONCURRENCY`), `EXTERNAL_HTTP_TIMEOUT`, `OPENROUTER_MAX_RETRIES`, `OPENROUTER_MAX_KEEPALIVE_CONNECTIONS`, `EMBEDDING_BATCH_SIZE`, `QDRANT_UPSERT_BATCH_SIZE`, `QDRANT_MAX_KEEPALIVE_CONNECTIONS`, dan konfigurasi isolasi Docling (`DOCLING_DO_OCR`, `DOCLING_TABLE_MODE`, `DOCLING_ARTIFACTS_PATH`, `DOCLING_USE_SUBPROCESS`, `DOCLING_CONCURRENCY`, `DOCLING_MAX_TASKS_PER_CHILD`).
- `core/exceptions.py`: `DomainException`, `DuplicateDataError`, `InvalidArgumentError`, `NotFoundError`, `InvalidCredentialsError`, `UnAuthorizedError`, `ForbiddenError`, `ExternalServiceError`.
- `core/security.py`: `_get_password_executor` (dedicated `ThreadPoolExecutor` berkapasitas terbatas), `_get_password_semaphore` (semafor per event loop), `close_password_executor`, `hash_password`, `hash_password_async`, `verify_password`, `verify_password_async`, `create_access_token`, `decode_token`.

### Layer `db/` & `models/`
- `db/base.py`: `Base(DeclarativeBase)`.
- `db/session.py`: `_build_async_database_url` (otomatis memetakan driver sync ke `asyncpg`/`aiosqlite`), `_create_engine` (dilengkapi `command_timeout` & `statement_timeout` untuk `asyncpg`), `engine` (`AsyncEngine`), `AsyncSessionLocal` (`async_sessionmaker`).
- `models/user.py`: `User`, `_utc_now`.
- `models/document.py`: `Document`, `_utc_now`.
- `models/chat.py`: `ChatSession` (indeks komposit `ix_chat_sessions_user_updated_id`), `ChatMessage` (indeks komposit `ix_chat_messages_session_created_id`), `_utc_now`.

### Layer `schemas/`
- `schemas/auth.py`: `AuthUserSummary`, `TokenResponse`, `TokenPayload`.
- `schemas/user.py`: `UserRegister`, `UserResponse`, `UserRoleUpdate`.
- `schemas/document.py`: `DocumentResponse`, `DocumentUploadResponse`, `DocumentDeleteResponse`.
- `schemas/chat.py`: `SourceChunk`, `ChatAskRequest`, `ChatMessageResponse`, `ChatSessionResponse`, `ChatSessionDetailResponse`, `ChatAskResponse`.

### Layer `ai/`
- `ai/chunker.py`: `_is_markdown_table_line`, `_is_markdown_table_separator`, `_detect_heading_level_from_text`, `_strip_existing_markdown_hashes`, `_build_docling_converter` (lazy import Docling), `_get_docling_converter`, `_get_docling_process_pool` (`spawn`, `max_tasks_per_child`), `_reset_docling_process_pool`, `_get_chunking_thread_pool`, `_get_chunking_semaphore`, `close_chunker_executors`, `run_chunking_async`, `_normalize_docling_markdown`, `_convert_with_docling_in_current_process`, `_docling_worker_convert`, `_convert_with_docling`, `_extract_pdf_markdown`, `_extract_docx_markdown`, `_extract_txt_markdown`, `extract_structured_markdown`, `_parse_body_blocks`, `_split_large_table`, `_split_section_preserving_tables`, `_build_heading_metadata`, `split_document_by_subheadings`, serta backend inferensi CPU `onnxruntime` untuk RapidOCR Docling (terdaftar di `backend/requirements.txt`).
- `ai/embeddings.py`: `_get_embeddings_http_client` (shared `httpx.AsyncClient` keep-alive tinggi), `validate_openrouter_key`, `_build_embeddings_client` (ter-cache `@lru_cache` + `chunk_size=EMBEDDING_BATCH_SIZE`), `get_embeddings`, `warmup_embeddings_client`, `close_embeddings_client`.
- `ai/vectorstore.py`: `_get_collection_lock` (per event loop), `get_qdrant_client` (shared `AsyncQdrantClient`, `check_compatibility=False`, `httpx.Limits`), `close_qdrant_client`, `ensure_collection` (cached `_collection_ready` + proteksi race `409`), `upsert_document_chunks` (`aembed_documents` + batched async upsert per 64 titik), `search_similar_chunks` (tanpa `collection_exists` berulang + self-healing `404`), `delete_document_chunks`.
- `ai/llm.py`: `_get_llm_http_client` (shared `httpx.AsyncClient` keep-alive tinggi), `_build_chat_llm` (ter-cache `@lru_cache`), `get_chat_llm`, `warmup_chat_llm_client`, `close_chat_llm_client`.
- `ai/prompts.py`: `SYSTEM_PROMPT`, `format_chunks_context`, `build_rag_messages`.
- `ai/rag_graph.py`: `RAGState`, `retrieve_node` (`async`), `generate_node` (`async` `ainvoke`), `_build_rag_graph`, `rag_graph`, `run_rag_pipeline` (`async` `ainvoke`).

### Layer `services/`
- `services/user.py`: `get_user_by_email`, `get_user_by_id`, `register_user` (melepas transaksi sebelum `hash_password_async`), `ensure_initial_admin` (idempoten, race-safe multi-worker, melepas transaksi sebelum hash), `list_users`, `update_user_role`.
- `services/auth.py`: `authenticate_user` (`async def`, mengekstrak ringkasan profil & melepas transaksi DB sebelum `verify_password_async`).
- `services/document.py`: `AsyncReadableUpload`, `read_upload_bytes_limited` (baca stream per 1 MiB & tolak dini jika > 15 MB), `_extract_unique_headings`, `ingest_document` (`async def`, isolasi chunking lewat `run_chunking_async`, commit metadata lalu upsert Qdrant dengan *compensating delete* jika gagal), `list_documents`, `delete_document` (melepas transaksi DB sebelum `delete_document_chunks`).
- `services/chat.py`: `_build_session_title`, `_get_owned_session`, `ask_question` (`async def`, memuat hanya 6 pesan riwayat terakhir tanpa kolom `sources`, melepas transaksi DB sebelum LLM I/O), `list_sessions`, `get_session_detail`, `delete_session`.

### Layer `api/` & `main.py`
- `api/deps.py`: `oauth2_scheme`, `get_db` (`AsyncGenerator[AsyncSession, None]`), `get_current_user` (`async`), `require_admin` (`async`).
- `api/routes/health.py`, `auth.py`, `user.py`, `document.py` (membaca stream unggahan via `read_upload_bytes_limited`), `chat.py` (seluruh handler `async def` dengan `Depends(...)` eksplisit).
- `main.py`: `lifespan` async (advisory lock PostgreSQL untuk inisialisasi tabel, indeks komposit, & admin awal; warm-up klien OpenRouter di worker thread; penutupan seluruh klien HTTP, Qdrant, chunker, password executor, dan `engine.dispose()` saat shutdown), `TrustedHostMiddleware`, 7 `@app.exception_handler` async untuk seluruh subclass `DomainException`, serta registrasi router via `app.include_router`.

---

## 5. Inventaris Halaman & Komponen Frontend (`frontend/src/`)

### Utilitas (`src/lib/`)
- `src/lib/types.ts`: Tipe kontrak data `User`, `DocumentItem`, `DocumentUploadResponse`, `SourceChunk`, `ChatMessage`, `ChatSession`, `ChatSessionDetail`, `ChatAskResponse`.
- `src/lib/backend-proxy.ts`: `TOKEN_COOKIE_NAME`, `MAX_PROXY_UPLOAD_BYTES`, `StreamingRequestInit`, `getBackendBaseUrl`, `getTokenFromCookie`, `normalizeBackendPath`, `resolveProxyTimeoutMs`, `createUpstreamSignal`, `createPassThroughResponse`, `buildProxyCatchResponse`, `buildBackendErrorResponse`.
- `src/lib/use-mobile-viewport.ts`: Hook `useMobileViewport` untuk sinkronisasi `window.visualViewport` (`viewportHeight`, `viewportOffsetTop`, `isKeyboardOpen`) serta penguncian scroll dokumen sementara halaman chat aktif agar input tidak tergeser atau menyisakan *white space* saat keyboard virtual mobile muncul.

### Halaman App Router (`src/app/`)
- `src/app/layout.tsx`: Root layout berlatar `bg-white` dengan konfigurasi `viewport` (`viewportFit: "cover"`, `interactiveWidget: "resizes-content"`), `min-h-dvh`, pairing font `Inter`, `Newsreader` (`--font-display`), dan `JetBrains Mono` (`--font-mono`), serta bahasa `id`.
- `src/app/globals.css`: Token `@theme inline`, kelas utilitas `.surface-aura`, `.surface-grid`, dan `.scrollbar-subtle`.
- `src/app/page.tsx`: Halaman utama Chat RAG dalam wadah layar penuh terkunci (`h-dvh w-full overflow-hidden`) dengan server-side guard ke `/login` jika belum masuk.
- `src/app/login/page.tsx`: Halaman masuk akun yang meneruskan flag `?registered=1` ke `<AuthForm />`.
- `src/app/register/page.tsx`: Halaman pendaftaran user biasa.
- `src/app/admin/page.tsx`: Halaman Panel Admin (server-side guard khusus role `admin`).

### Komponen UI (`src/components/`)
- `BrandLogo.tsx`: Logo monogram geometris SharingRAG beserta wordmark yang dipakai konsisten lintas halaman.
- `MarkdownRenderer.tsx`: Renderer jawaban AI dan kutipan chunk berbasis `react-markdown` + `remark-gfm` dengan opsi mode `compact` (heading, daftar, kutipan editorial, tabel responsif, inline code, dan fenced code block dengan tombol `Salin kode`).
- `RagProgressSteps.tsx`: Visualisasi 3 tahap proses RAG saat menunggu jawaban dari backend.
- `Navbar.tsx`: Bilah navigasi atas untuk halaman Panel Admin dengan `<BrandLogo />`, tautan `Tanya Jawab`, `Panel Admin`, avatar inisial pengguna, dan tombol `Keluar`.
- `AuthForm.tsx`: Formulir masuk & registrasi bergaya split-screen terang dengan panel visual full-bleed minimalis (`public/auth-visual.png`), notifikasi registrasi berhasil, dan toggle visibilitas kata sandi.
- `SourceChunkDropdown.tsx`: Strip kartu sumber horizontal (`[1]`–`[3]`) yang terhubung dengan dropdown interaktif wajib pada setiap jawaban LLM (hierarki sub judul, bar relevansi, kutipan teks/tabel chunk dirender lewat `<MarkdownRenderer compact />`, dan tombol `Salin kutipan`).
- `ChatSidebar.tsx`: Sidebar responsif (panel lipat di desktop dan *slide-over drawer* di mobile tanpa `h-dvh` statis serta input pencarian anti-zoom) dengan pencarian riwayat instan, pengelompokan waktu (*Hari Ini*, *Kemarin*, *7 Hari Terakhir*, *Sebelumnya*), panel lipat `Dokumen Pengetahuan` khusus `admin`, tautan `Panel Admin`, serta footer profil ber-avatar inisial.
- `ChatWorkspace.tsx`: Ruang tanya jawab layar penuh terkunci ke `visualViewport` (`useMobileViewport`), top-bar & *composer* terkunci sentuhan vertikal (`touch-none`), auto-scroll internal kontainer pesan, *Welcome Screen* minimalis dengan sapaan pengguna, stream pesan dengan `<MarkdownRenderer />` + tombol `Salin jawaban` + `<SourceChunkDropdown />`, `<RagProgressSteps />`, serta *composer* anti-zoom mobile dengan padding adaptif saat keyboard terbuka.
- `AdminDashboard.tsx`: Kontainer manajemen dengan 4 kartu KPI Summary Bento dan navigasi tab (`Basis Dokumen` & `Manajemen Pengguna`).
- `DocumentUploader.tsx`: Area unggah *drag-and-drop* `.pdf`, `.docx`, dan `.txt` (maks 15 MB) dengan kartu pratinjau berkas berwarna pastel per format dan status pemrosesan.
- `DocumentList.tsx`: Daftar dokumen terindeks dengan pencarian nama/sub judul, filter tipe berkas, ekspansi sub judul panjang, dan konfirmasi hapus inline.
- `UserManagement.tsx`: Pengaturan peran akun pengguna (`admin` / `user`) dilengkapi pencarian nama/email, filter peran, dan avatar inisial.
