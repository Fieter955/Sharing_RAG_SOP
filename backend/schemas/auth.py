"""Skema Pydantic untuk kontrak data autentikasi dan token JWT."""

from pydantic import BaseModel, ConfigDict, EmailStr


class AuthUserSummary(BaseModel):
    """Ringkasan profil pengguna yang disertakan pada respons login.

    Attributes:
        id: Identifier unik pengguna.
        name: Nama lengkap pengguna.
        email: Alamat email pengguna.
        role: Peran pengguna (``admin`` atau ``user``).
    """

    id: int
    name: str
    email: EmailStr
    role: str

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    """Respons autentikasi berisi token JWT dan profil ringkas pengguna.

    Attributes:
        access_token: Token JWT bearer untuk otorisasi permintaan.
        token_type: Jenis skema otorisasi, bernilai ``bearer``.
        user: Informasi ringkas akun yang berhasil masuk.
    """

    access_token: str
    token_type: str
    user: AuthUserSummary


class TokenPayload(BaseModel):
    """Payload klaim yang diekstrak dari token JWT.

    Attributes:
        sub: Subjek token berupa alamat email pengguna.
        role: Peran pengguna yang tersimpan di dalam token.
    """

    sub: str | None = None
    role: str | None = None
