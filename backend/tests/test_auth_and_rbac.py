"""Pengujian integrasi autentikasi, RBAC Admin vs User Biasa, dan manajemen dokumen."""

from core.config import settings


def _login_token(client, email: str, password: str) -> str:
    """Membantu masuk ke sistem dan mengembalikan token JWT bearer.

    Args:
        client: Instansi ``TestClient`` FastAPI.
        email: Email akun uji.
        password: Kata sandi akun uji.

    Returns:
        String token JWT akses.
    """
    response = client.post(
        "/auth/login",
        data={"username": email, "password": password},
    )
    assert response.status_code == 200
    return response.json()["access_token"]


def test_register_always_creates_standard_user_and_rbac_enforced(client, monkeypatch):
    """Memastikan pendaftar baru selalu berperan user dan diblokir dari endpoint admin.

    Args:
        client: Fixture ``TestClient`` FastAPI.
        monkeypatch: Fixture pytest untuk mengganti fungsi penyimpanan vektor async.
    """
    reg_res = client.post(
        "/auth/register",
        json={
            "name": "Budi Santoso",
            "email": "budi@example.com",
            "password": "Password123!",
        },
    )
    assert reg_res.status_code == 201
    assert reg_res.json()["role"] == "user"

    user_token = _login_token(client, "budi@example.com", "Password123!")
    admin_token = _login_token(
        client,
        settings.INITIAL_ADMIN_EMAIL,
        settings.INITIAL_ADMIN_PASSWORD,
    )

    me_res = client.get(
        "/users/me",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "budi@example.com"

    forbidden_users = client.get(
        "/users/",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert forbidden_users.status_code == 403

    forbidden_upload = client.post(
        "/documents/upload",
        headers={"Authorization": f"Bearer {user_token}"},
        files={"file": ("catatan.txt", b"# Judul\nIsi dokumen", "text/plain")},
    )
    assert forbidden_upload.status_code == 403

    captured_calls: list[tuple[int, str, int]] = []

    async def _fake_upsert(document_id: int, filename: str, chunks: list[dict]) -> None:
        """Mencatat pemanggilan upsert tiruan secara async tanpa mengakses Qdrant sungguhan.

        Args:
            document_id: ID dokumen yang diuji.
            filename: Nama berkas dokumen.
            chunks: Daftar chunk hasil pemotongan.
        """
        captured_calls.append((document_id, filename, len(chunks)))

    async def _fake_delete(document_id: int) -> None:
        """Menghapus vektor tiruan secara async tanpa mengakses Qdrant sungguhan.

        Args:
            document_id: ID dokumen yang dihapus.
        """
        pass

    monkeypatch.setattr("services.document.upsert_document_chunks", _fake_upsert)
    monkeypatch.setattr("services.document.delete_document_chunks", _fake_delete)

    upload_res = client.post(
        "/documents/upload",
        headers={"Authorization": f"Bearer {admin_token}"},
        files={
            "file": (
                "sop.txt",
                b"# Bab 1\nPendahuluan sistem.\n## 1.1 Tujuan\nMendukung pencarian.",
                "text/plain",
            )
        },
    )
    assert upload_res.status_code == 201
    doc_data = upload_res.json()["document"]
    assert doc_data["filename"] == "sop.txt"
    assert doc_data["chunk_count"] == 2
    assert len(captured_calls) == 1

    list_res = client.get(
        "/documents/",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    delete_by_user = client.delete(
        f"/documents/{doc_data['id']}",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert delete_by_user.status_code == 403

    delete_by_admin = client.delete(
        f"/documents/{doc_data['id']}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert delete_by_admin.status_code == 200
