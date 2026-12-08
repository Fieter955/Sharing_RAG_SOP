"""Utilitas kriptografi untuk hashing kata sandi dan pengelolaan token JWT."""

import asyncio
import atexit
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import threading
from weakref import WeakKeyDictionary

import jwt
from pwdlib import PasswordHash

from core.config import settings

password_hash = PasswordHash.recommended()
_password_executor: ThreadPoolExecutor | None = None
_password_executor_lock = threading.Lock()
_password_semaphores: WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore] = (
    WeakKeyDictionary()
)


def _get_password_executor() -> ThreadPoolExecutor:
    """Mengambil thread pool khusus operasi Argon2 agar tidak memenuhi executor bawaan asyncio.

    Returns:
        Instansi ``ThreadPoolExecutor`` berkapasitas terbatas per worker.
    """
    global _password_executor
    with _password_executor_lock:
        if _password_executor is None:
            max_workers = max(1, settings.PASSWORD_HASH_CONCURRENCY)
            _password_executor = ThreadPoolExecutor(
                max_workers=max_workers,
                thread_name_prefix="argon2-worker",
            )
        return _password_executor


def _get_password_semaphore() -> asyncio.Semaphore:
    """Mengambil semafor pembatas konkurensi Argon2 yang terikat pada event loop aktif.

    Returns:
        Instansi ``asyncio.Semaphore`` untuk event loop saat ini.
    """
    loop = asyncio.get_running_loop()
    semaphore = _password_semaphores.get(loop)
    if semaphore is None:
        semaphore = asyncio.Semaphore(max(1, settings.PASSWORD_HASH_CONCURRENCY))
        _password_semaphores[loop] = semaphore
    return semaphore


def close_password_executor() -> None:
    """Menutup thread pool khusus hashing kata sandi secara bersih saat aplikasi berhenti."""
    global _password_executor
    with _password_executor_lock:
        if _password_executor is not None:
            _password_executor.shutdown(wait=False, cancel_futures=True)
            _password_executor = None


atexit.register(close_password_executor)


def hash_password(password: str) -> str:
    """Menghasilkan hash kata sandi menggunakan algoritma Argon2.

    Args:
        password: Kata sandi teks polos yang akan di-hash.

    Returns:
        String hash kata sandi yang aman disimpan di database.
    """
    return password_hash.hash(password)


async def hash_password_async(password: str) -> str:
    """Menghasilkan hash kata sandi Argon2 di executor khusus berbatas agar non-blocking.

    Args:
        password: Kata sandi teks polos yang akan di-hash.

    Returns:
        String hash kata sandi yang aman disimpan di database.
    """
    async with _get_password_semaphore():
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(_get_password_executor(), hash_password, password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Memverifikasi kecocokan kata sandi teks polos terhadap hash tersimpan.

    Args:
        plain_password: Kata sandi teks polos masukan pengguna.
        hashed_password: Hash kata sandi yang tersimpan di database.

    Returns:
        Bernilai ``True`` jika cocok, atau ``False`` jika tidak cocok.
    """
    return password_hash.verify(plain_password, hashed_password)


async def verify_password_async(plain_password: str, hashed_password: str) -> bool:
    """Memverifikasi kecocokan kata sandi Argon2 di executor khusus berbatas agar non-blocking.

    Args:
        plain_password: Kata sandi teks polos masukan pengguna.
        hashed_password: Hash kata sandi yang tersimpan di database.

    Returns:
        Bernilai ``True`` jika cocok, atau ``False`` jika tidak cocok.
    """
    async with _get_password_semaphore():
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(
            _get_password_executor(),
            verify_password,
            plain_password,
            hashed_password,
        )


def create_access_token(data: dict, expired_delta: timedelta | None = None) -> str:
    """Membuat token akses JWT yang ditandatangani beserta waktu kedaluwarsa.

    Args:
        data: Muatan klaim JWT seperti ``sub`` dan ``role``.
        expired_delta: Durasi kedaluwarsa kustom; opsional.

    Returns:
        Token JWT terenkode dalam format string.
    """
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expired_delta or timedelta(minutes=settings.EXPIRED_TOKEN_ACCESS_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )


def decode_token(token: str) -> dict:
    """Mendekode dan memvalidasi tanda tangan token JWT.

    Args:
        token: Token JWT bearer dari permintaan pengguna.

    Returns:
        Dictionary payload klaim yang berada di dalam token.

    Raises:
        jwt.PyJWTError: Jika token tidak valid, rusak, atau telah kedaluwarsa.
    """
    return jwt.decode(
        token,
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM],
    )
