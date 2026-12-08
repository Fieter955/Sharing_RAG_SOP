"""Endpoint manajemen pengguna async untuk profil aktif dan pengaturan peran oleh admin."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user, get_db, require_admin
from models.user import User
from schemas.user import UserResponse, UserRoleUpdate
from services.user import list_users, update_user_role

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserResponse)
async def get_me(
    current_user: User = Depends(get_current_user),
):
    """Mengambil profil akun pengguna yang sedang masuk.

    Args:
        current_user: Pengguna terautentikasi yang melakukan permintaan.

    Returns:
        Data profil pengguna aktif tanpa kata sandi.
    """
    return current_user


@router.get("/", response_model=list[UserResponse])
async def get_all_users(
    _: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Mengambil daftar seluruh pengguna terdaftar khusus untuk administrator.

    Args:
        _: Pengguna administrator terverifikasi.
        db: Sesi database SQLAlchemy async yang disuntikkan oleh FastAPI.

    Returns:
        Daftar seluruh pengguna beserta peran masing-masing.
    """
    return await list_users(db)


@router.patch("/{user_id}/role", response_model=UserResponse)
async def change_user_role(
    user_id: int,
    payload: UserRoleUpdate,
    acting_admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Memperbarui peran pengguna target antara ``admin`` dan ``user`` oleh administrator.

    Args:
        user_id: ID pengguna target yang akan diubah perannya.
        payload: Objek payload berisi peran baru.
        acting_admin: Administrator terautentikasi yang melakukan perubahan.
        db: Sesi database SQLAlchemy async yang disuntikkan oleh FastAPI.

    Returns:
        Objek profil pengguna dengan peran yang telah diperbarui.
    """
    return await update_user_role(
        user_id=user_id,
        new_role=payload.role,
        acting_admin=acting_admin,
        db=db,
    )
