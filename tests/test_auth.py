import io

from tests.conftest import FAKE_USER


def test_me_requires_auth(client):
    assert client.get("/api/v1/auth/me").status_code == 401


def test_me_returns_profile(client, auth_as):
    auth_as(FAKE_USER)
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 200
    assert r.json()["username"] == "fazendeiro"


def test_update_profile_ok(client, auth_as, mock_supabase):
    auth_as(FAKE_USER)
    r = client.put("/api/v1/auth/profile", json={"bio": "olá"})
    assert r.status_code == 200
    mock_supabase["update_profile"].assert_awaited()


def test_update_profile_db_failure_is_503_retryable(client, auth_as, mock_supabase):
    auth_as(FAKE_USER)
    mock_supabase["update_profile"].return_value = None
    r = client.put("/api/v1/auth/profile", json={"bio": "olá"})
    assert r.status_code == 503
    assert r.json()["code"] == "db_unavailable" and r.json()["retryable"] is True


def test_old_feedback_endpoint_removed(client, auth_as, mock_supabase):
    auth_as(FAKE_USER)
    r = client.post("/api/v1/auth/feedback", json={"type": "bug", "content": "resposta cortada"})
    assert r.status_code in (404, 405)


def test_old_donation_endpoint_removed(client, auth_as, mock_supabase):
    # Registrava "doação" sem pagamento nenhum; substituído por /donations/pix.
    auth_as(FAKE_USER)
    r = client.post("/api/v1/auth/donation", json={"amount": 15.0, "payment_method": "pix"})
    assert r.status_code in (404, 405)


def test_avatar_rejects_non_image(client, auth_as, mock_supabase):
    auth_as(FAKE_USER)
    r = client.post(
        "/api/v1/auth/avatar",
        files={"file": ("x.txt", io.BytesIO(b"nope"), "text/plain")},
    )
    assert r.status_code == 400
