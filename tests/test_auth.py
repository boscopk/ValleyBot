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


def test_update_profile_db_failure_is_500(client, auth_as, mock_supabase):
    auth_as(FAKE_USER)
    mock_supabase["update_profile"].return_value = None
    r = client.put("/api/v1/auth/profile", json={"bio": "olá"})
    assert r.status_code == 500


def test_feedback_created(client, auth_as, mock_supabase):
    auth_as(FAKE_USER)
    r = client.post(
        "/api/v1/auth/feedback",
        json={"type": "bug", "title": "x", "content": "resposta cortada"},
    )
    assert r.status_code == 201
    mock_supabase["create_user_feedback"].assert_awaited()


def test_donation_created(client, auth_as, mock_supabase):
    auth_as(FAKE_USER)
    r = client.post(
        "/api/v1/auth/donation", json={"amount": 15.0, "payment_method": "pix"}
    )
    assert r.status_code == 201


def test_donation_rejects_nonpositive_amount(client, auth_as, mock_supabase):
    auth_as(FAKE_USER)
    r = client.post(
        "/api/v1/auth/donation", json={"amount": 0, "payment_method": "pix"}
    )
    assert r.status_code == 422


def test_avatar_rejects_non_image(client, auth_as, mock_supabase):
    auth_as(FAKE_USER)
    r = client.post(
        "/api/v1/auth/avatar",
        files={"file": ("x.txt", io.BytesIO(b"nope"), "text/plain")},
    )
    assert r.status_code == 400
