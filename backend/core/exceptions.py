"""Hierarki exception domain untuk memisahkan logika bisnis dari lapisan HTTP."""


class DomainException(Exception):
    """Kelas dasar untuk seluruh kesalahan domain pada aplikasi.

    Attributes:
        detail: Pesan penjelasan kesalahan yang dapat ditampilkan ke pengguna.
    """

    def __init__(self, detail: str):
        """Menginisialisasi exception domain dengan pesan detail.

        Args:
            detail: Pesan deskriptif mengenai kesalahan yang terjadi.
        """
        self.detail = detail
        super().__init__(detail)


class DuplicateDataError(DomainException):
    """Kesalahan saat data unik seperti email sudah terdaftar di sistem."""


class InvalidArgumentError(DomainException):
    """Kesalahan saat masukan atau parameter bisnis tidak memenuhi validasi."""


class NotFoundError(DomainException):
    """Kesalahan saat entitas yang diminta tidak ditemukan di penyimpanan."""


class InvalidCredentialsError(DomainException):
    """Kesalahan saat kombinasi email dan kata sandi tidak cocok."""


class UnAuthorizedError(DomainException):
    """Kesalahan saat token autentikasi tidak ada, rusak, atau kedaluwarsa."""


class ForbiddenError(DomainException):
    """Kesalahan saat pengguna terautentikasi tidak memiliki hak akses peran."""


class ExternalServiceError(DomainException):
    """Kesalahan saat komunikasi dengan Qdrant atau OpenRouter mengalami kegagalan."""
