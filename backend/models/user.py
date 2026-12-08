"""Model SQLAlchemy untuk tabel pengguna dan perannya."""

from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


def _utc_now() -> datetime:
    """Mengembalikan stempel waktu UTC saat ini dengan zona waktu eksplisit.

    Returns:
        Objek ``datetime`` bertimezone UTC.
    """
    return datetime.now(timezone.utc)


class User(Base):
    """Representasi tabel ``users`` untuk menyimpan akun Admin dan User Biasa.

    Attributes:
        id: Primary key numerik unik pengguna.
        name: Nama tampilan pengguna.
        email: Alamat email unik pengguna yang dipakai untuk masuk.
        password: Hash kata sandi pengguna.
        role: Peran otorisasi pengguna (``admin`` atau ``user``).
        created_at: Stempel waktu pembuatan akun.
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(256), unique=True, index=True, nullable=False)
    password: Mapped[str] = mapped_column(String(256), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="user")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
    )
