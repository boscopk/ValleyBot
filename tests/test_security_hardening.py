"""Upload de avatar, validação de perfil e teto de tamanho de requisição."""
import io

import pytest

from backend.auth.avatar import MAX_AVATAR_BYTES, sniff_image
from backend.rate_limit import avatar_limiter
from tests.conftest import FAKE_USER

AVATAR = "/api/v1/auth/avatar"
PROFILE = "/api/v1/auth/profile"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


@pytest.fixture(autouse=True)
def _reset():
    avatar_limiter._hits.clear()
    yield
    avatar_limiter._hits.clear()


@pytest.fixture
def mock_upload(monkeypatch):
    from unittest.mock import AsyncMock

    m = AsyncMock(return_value="https://test.supabase.co/storage/v1/object/public/avatars/u.png?v=1")
    monkeypatch.setattr("backend.auth.routes.upload_user_avatar", m)
    return m


@pytest.mark.parametrize(
    "head,expected",
    [
        (b"\x89PNG\r\n\x1a\nxxxx", ("image/png", "png")),
        (b"\xff\xd8\xff\xe0xxxx", ("image/jpeg", "jpg")),
        (b"GIF89axxxx", ("image/gif", "gif")),
        (b"RIFF\x00\x00\x00\x00WEBPxxxx", ("image/webp", "webp")),
        (b"<svg xmlns=", None),
        (b"<html><script>", None),
    ],
)
def test_sniff_image(head, expected):
    assert sniff_image(head) == expected


def test_avatar_type_comes_from_content_not_client(client, auth_as, mock_supabase, mock_upload):
    """Cliente diz que é PNG chamado ../../x.html, mas é HTML: recusado."""
    auth_as(FAKE_USER)
    r = client.post(
        AVATAR, files={"file": ("../../x.html", io.BytesIO(b"<html><script>"), "image/png")}
    )
    assert r.status_code == 400
    mock_upload.assert_not_awaited()


def test_avatar_ext_ignores_filename(client, auth_as, mock_supabase, mock_upload):
    auth_as(FAKE_USER)
    r = client.post(AVATAR, files={"file": ("../../evil.php", io.BytesIO(PNG), "text/plain")})
    assert r.status_code == 200
    user_id, content, mime, ext = mock_upload.await_args.args
    assert (user_id, mime, ext) == (FAKE_USER["id"], "image/png", "png")
    assert content == PNG


def test_avatar_too_large_is_413(client, auth_as, mock_supabase, mock_upload):
    auth_as(FAKE_USER)
    big = PNG + b"\x00" * (MAX_AVATAR_BYTES + 1)
    r = client.post(AVATAR, files={"file": ("a.png", io.BytesIO(big), "image/png")})
    assert r.status_code == 413
    mock_upload.assert_not_awaited()


def test_avatar_rate_limited(client, auth_as, mock_supabase, mock_upload, monkeypatch):
    auth_as(FAKE_USER)
    monkeypatch.setattr(avatar_limiter, "max_hits", 1)
    files = lambda: {"file": ("a.png", io.BytesIO(PNG), "image/png")}  # noqa: E731
    assert client.post(AVATAR, files=files()).status_code == 200
    assert client.post(AVATAR, files=files()).status_code == 429


@pytest.mark.parametrize(
    "payload",
    [
        {"username": "ab"},
        {"username": "x" * 21},
        {"bio": "x" * 281},
        {"avatar_url": "https://evil.example.com/pixel.png"},
        {"avatar_url": "http://test.supabase.co/a.png"},  # sem https
        {"avatar_url": "https://test.supabase.co.evil.com/a.png"},
        {"avatar_url": "javascript:alert(1)"},
    ],
)
def test_profile_rejects_invalid(client, auth_as, mock_supabase, payload):
    auth_as(FAKE_USER)
    assert client.put(PROFILE, json=payload).status_code == 422
    mock_supabase["update_profile"].assert_not_awaited()


@pytest.mark.parametrize(
    "url",
    [
        "https://test.supabase.co/storage/v1/object/public/avatars/u.png?v=1",
        "https://lh3.googleusercontent.com/a/ABC123=s96-c",
    ],
)
def test_profile_accepts_trusted_avatar(client, auth_as, mock_supabase, url):
    auth_as(FAKE_USER)
    assert client.put(PROFILE, json={"avatar_url": url}).status_code == 200


def test_profile_strips_username(client, auth_as, mock_supabase):
    auth_as(FAKE_USER)
    assert client.put(PROFILE, json={"username": "  abby  "}).status_code == 200
    assert mock_supabase["update_profile"].await_args.args[1]["username"] == "abby"


def test_oversized_json_body_is_413_with_cors(client):
    r = client.post(
        "/api/v1/chat/send",
        content=b'{"message":"' + b"a" * (1024 * 1024 + 10) + b'"}',
        headers={"Content-Type": "application/json", "Origin": "http://localhost:5173"},
    )
    assert r.status_code == 413
    assert "grande demais" in r.json()["detail"]


def test_chunked_oversized_body_is_413(client):
    def gen():
        for _ in range(20):
            yield b"a" * (100 * 1024)

    r = client.post(
        "/api/v1/feedback", content=gen(), headers={"Content-Type": "application/json"}
    )
    assert r.status_code == 413


def test_normal_requests_unaffected(client, auth_as, mock_llm):
    auth_as(None)
    assert client.post("/api/v1/chat/send", json={"message": "como pescar?"}).status_code == 200
