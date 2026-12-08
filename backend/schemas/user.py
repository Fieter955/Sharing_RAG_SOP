"""Skema Pydantic untuk registrasi, profil, dan pembaruan peran pengguna."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserRegister(BaseModel):
    """Skema payload pendaftaran akun baru sebagai pengguna biasa.

    Attributes:
        name: Nama lengkap pengguna (minimal 2 karakter).
        email: Alamat email valid yang belum terdaftar.
        password: Kata sandi akun (minimal 8 karakter).
    """

    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserResponse(BaseModel):
    """Skema respons publik untuk data pengguna tanpa kata sandi.

    Attributes:
        id: Identifier unik pengguna.
        name: Nama lengkap pengguna.
        email: Alamat email pengguna.
        role: Peran pengguna (``admin`` atau ``user``).
        created_at: Stempel waktu pembuatan akun.
    """

    id: int
    name: str
    email: EmailStr
    role: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserRoleUpdate(BaseModel):
    """Skema permintaan admin untuk mengubah peran pengguna.

    Attributes:
        role: Peran baru yang ditetapkan (``admin`` atau ``user``).
    """

    role: Literal["admin", "user"]
