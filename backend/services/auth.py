"""Layanan autentikasi pengguna async dan penerbitan token akses JWT."""

from sqlalchemy.ext.asyncio import AsyncSession

from core.exceptions import InvalidCredentialsError
from core.security import create_access_token, verify_password_async
from services.user import get_user_by_email


async def authenticate_user(email: str, password: str, db: AsyncSession) -> dict:
    """Memverifikasi kredensial pengguna secara non-blocking dan menghasilkan token JWT bearer.

    Args:
        email: Alamat email masukan pengguna.
        password: Kata sandi teks polos masukan pengguna.
        db: Sesi database SQLAlchemy async aktif.

    Returns:
        Dictionary sesuai skema ``TokenResponse`` berisi token dan profil pengguna.

    Raises:
        InvalidCredentialsError: Jika email tidak ditemukan atau kata sandi salah.
    """
    user = await get_user_by_email(email, db)
    if user is None:
        raise InvalidCredentialsError("Email atau kata sandi salah.")

    stored_password_hash = user.password
    user_email = user.email
    user_role = user.role
    user_summary = {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
    }
    if db.in_transaction():
        await db.rollback()

    is_valid = await verify_password_async(password, stored_password_hash)
    if not is_valid:
        raise InvalidCredentialsError("Email atau kata sandi salah.")

    access_token = create_access_token(
        data={
            "sub": user_email,
            "role": user_role,
        }
    )
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user_summary,
    }
