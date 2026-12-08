"""Deklarasi kelas dasar SQLAlchemy untuk seluruh model tabel."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Kelas dasar deklaratif SQLAlchemy yang diwarisi seluruh model database."""
