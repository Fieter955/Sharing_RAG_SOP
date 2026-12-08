"""Endpoint autentikasi async untuk pendaftaran pengguna baru dan login JWT."""

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_db
from schemas.auth import TokenResponse
from schemas.user import UserRegister, UserResponse
from services.auth import authenticate_user
from services.user import register_user

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: UserRegister,
    db: AsyncSession = Depends(get_db),
):
    """Mendaftarkan akun pengguna baru dengan peran bawaan sebagai user biasa.

    Args:
        payload: Data registrasi berisi nama, email, dan kata sandi.
        db: Sesi database SQLAlchemy async yang disuntikkan oleh FastAPI.

    Returns:
        Profil pengguna baru yang telah tersimpan di PostgreSQL.
    """
    return await register_user(payload, db)


@router.post("/login", response_model=TokenResponse)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """Mengautentikasi pengguna melalui email dan kata sandi untuk memperoleh token JWT.

    Args:
        form_data: Formulir OAuth2 berisi ``username`` (email) dan ``password``.
        db: Sesi database SQLAlchemy async yang disuntikkan oleh FastAPI.

    Returns:
        Token akses JWT bearer beserta ringkasan profil pengguna.
    """
    return await authenticate_user(form_data.username, form_data.password, db)
