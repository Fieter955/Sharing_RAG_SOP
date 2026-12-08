"""Dependensi FastAPI async untuk sesi database, autentikasi JWT, dan otorisasi peran."""

from collections.abc import AsyncGenerator

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from core.exceptions import ForbiddenError, UnAuthorizedError
from core.security import decode_token
from db.session import AsyncSessionLocal
from models.user import User
from services.user import get_user_by_email

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Menyediakan sesi database SQLAlchemy async per permintaan HTTP dan menutupnya otomatis.

    Yields:
        Sesi database ``AsyncSession`` aktif untuk digunakan oleh layanan.
    """
    async with AsyncSessionLocal() as db:
        yield db


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Memvalidasi token JWT bearer dan mengambil entitas pengguna yang sedang masuk secara async.

    Args:
        token: Token JWT bearer yang diekstrak dari header ``Authorization``.
        db: Sesi database SQLAlchemy async yang disuntikkan oleh FastAPI.

    Returns:
        Objek ``User`` terautentikasi yang aktif.

    Raises:
        UnAuthorizedError: Jika token tidak valid, kedaluwarsa, atau pengguna tidak ditemukan.
    """
    try:
        payload = decode_token(token)
        email: str | None = payload.get("sub")
        if email is None:
            raise UnAuthorizedError("Token tidak valid.")
    except jwt.PyJWTError as exc:
        raise UnAuthorizedError("Token tidak valid atau telah kedaluwarsa.") from exc

    current_user = await get_user_by_email(email, db)
    if current_user is None:
        raise UnAuthorizedError("Pengguna tidak ditemukan.")

    return current_user


async def require_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    """Memastikan pengguna terautentikasi memiliki peran administrator.

    Args:
        current_user: Pengguna terautentikasi hasil dependensi ``get_current_user``.

    Returns:
        Objek ``User`` dengan peran ``admin``.

    Raises:
        ForbiddenError: Jika pengguna tidak memiliki peran ``admin``.
    """
    if current_user.role != "admin":
        raise ForbiddenError("Hak akses administrator diperlukan.")
    return current_user
