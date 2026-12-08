"""Layanan bisnis async untuk pengelolaan akun, peran, dan inisialisasi admin awal."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from core.exceptions import DuplicateDataError, InvalidArgumentError, NotFoundError
from core.security import hash_password_async
from models.user import User
from schemas.user import UserRegister


async def get_user_by_email(email: str, db: AsyncSession) -> User | None:
    """Mencari pengguna berdasarkan alamat email secara case-insensitive dan async.

    Args:
        email: Alamat email yang dicari.
        db: Sesi database SQLAlchemy async aktif.

    Returns:
        Objek ``User`` jika ditemukan, atau ``None`` jika belum terdaftar.
    """
    normalized_email = email.strip().lower()
    result = await db.execute(select(User).where(User.email == normalized_email))
    return result.scalar_one_or_none()


async def get_user_by_id(user_id: int, db: AsyncSession) -> User | None:
    """Mencari pengguna berdasarkan primary key ID secara async.

    Args:
        user_id: Identifier unik pengguna.
        db: Sesi database SQLAlchemy async aktif.

    Returns:
        Objek ``User`` jika ditemukan, atau ``None``.
    """
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def register_user(payload: UserRegister, db: AsyncSession) -> User:
    """Mendaftarkan pengguna baru dengan peran bawaan sebagai user biasa secara non-blocking.

    Args:
        payload: Data pendaftaran berisi nama, email, dan kata sandi.
        db: Sesi database SQLAlchemy async aktif.

    Returns:
        Objek ``User`` yang baru tersimpan di database.

    Raises:
        DuplicateDataError: Jika alamat email sudah terdaftar sebelumnya.
    """
    normalized_email = payload.email.strip().lower()
    if await get_user_by_email(normalized_email, db) is not None:
        raise DuplicateDataError("Email sudah terdaftar.")

    if db.in_transaction():
        await db.rollback()

    hashed = await hash_password_async(payload.password)
    user = User(
        name=payload.name.strip(),
        email=normalized_email,
        password=hashed,
        role="user",
    )
    db.add(user)
    try:
        await db.commit()
        await db.refresh(user)
    except IntegrityError as exc:
        await db.rollback()
        raise DuplicateDataError("Email sudah terdaftar.") from exc
    return user


async def ensure_initial_admin(db: AsyncSession) -> User:
    """Memastikan akun administrator awal tersedia secara idempoten dan aman untuk multi-worker.

    Args:
        db: Sesi database SQLAlchemy async aktif.

    Returns:
        Objek ``User`` administrator awal yang sudah ada atau baru dibuat.
    """
    admin_email = settings.INITIAL_ADMIN_EMAIL.strip().lower()
    existing_user = await get_user_by_email(admin_email, db)
    if existing_user is not None:
        if existing_user.role != "admin":
            existing_user.role = "admin"
            await db.commit()
            await db.refresh(existing_user)
        return existing_user

    if db.in_transaction():
        await db.rollback()

    hashed = await hash_password_async(settings.INITIAL_ADMIN_PASSWORD)
    admin_user = User(
        name=settings.INITIAL_ADMIN_NAME.strip(),
        email=admin_email,
        password=hashed,
        role="admin",
    )
    db.add(admin_user)
    try:
        await db.commit()
        await db.refresh(admin_user)
        return admin_user
    except IntegrityError:
        await db.rollback()
        fallback_user = await get_user_by_email(admin_email, db)
        if fallback_user is not None:
            return fallback_user
        raise


async def list_users(db: AsyncSession) -> list[User]:
    """Mengambil seluruh daftar pengguna terurut dari yang terbaru secara async.

    Args:
        db: Sesi database SQLAlchemy async aktif.

    Returns:
        Daftar seluruh objek ``User`` di sistem.
    """
    result = await db.execute(
        select(User).order_by(User.created_at.desc(), User.id.desc())
    )
    return list(result.scalars().all())


async def update_user_role(
    user_id: int,
    new_role: str,
    acting_admin: User,
    db: AsyncSession,
) -> User:
    """Mengubah peran seorang pengguna antara ``admin`` dan ``user`` secara async.

    Args:
        user_id: ID pengguna yang perannya akan diperbarui.
        new_role: Peran target (``admin`` atau ``user``).
        acting_admin: Objek admin yang melakukan perubahan peran.
        db: Sesi database SQLAlchemy async aktif.

    Returns:
        Objek ``User`` yang telah diperbarui perannya.

    Raises:
        NotFoundError: Jika pengguna target tidak ditemukan.
        InvalidArgumentError: Jika admin mencoba menurunkan perannya sendiri.
    """
    target_user = await get_user_by_id(user_id, db)
    if target_user is None:
        raise NotFoundError("Pengguna tidak ditemukan.")

    if target_user.id == acting_admin.id and new_role != "admin":
        raise InvalidArgumentError(
            "Administrator tidak dapat menurunkan perannya sendiri."
        )

    target_user.role = new_role
    await db.commit()
    await db.refresh(target_user)
    return target_user
