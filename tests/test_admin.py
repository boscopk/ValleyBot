import pytest

from tests.conftest import FAKE_ADMIN, FAKE_USER

ADMIN_GETS = [
    "/api/v1/admin/users",
    "/api/v1/admin/stats",
    "/api/v1/admin/donations",
    "/api/v1/admin/feedback",
    "/api/v1/admin/metrics/usage",
    "/api/v1/admin/metrics/ai",
    "/api/v1/admin/metrics/donations",
    "/api/v1/admin/metrics/gaps",
]


@pytest.mark.parametrize("path", ADMIN_GETS)
def test_non_admin_forbidden(client, auth_as, mock_supabase, path):
    auth_as(FAKE_USER)
    assert client.get(path).status_code == 403


@pytest.mark.parametrize("path", ADMIN_GETS)
def test_admin_allowed(client, auth_as, mock_supabase, path):
    auth_as(FAKE_ADMIN)
    assert client.get(path).status_code == 200


def test_admin_stats_shape(client, auth_as, mock_supabase):
    auth_as(FAKE_ADMIN)
    body = client.get("/api/v1/admin/stats").json()
    assert body == {"total_users": 3, "total_chats": 7, "total_messages": 42}


def test_update_feedback_status(client, auth_as, mock_supabase):
    auth_as(FAKE_ADMIN)
    r = client.put("/api/v1/admin/feedback/fb-1", params={"status": "resolved"})
    assert r.status_code == 200
    assert r.json() == {"status": "success", "feedback_id": "fb-1"}
    mock_supabase["update_feedback_status"].assert_awaited()


def test_metrics_reject_out_of_range_days(client, auth_as, mock_supabase):
    auth_as(FAKE_ADMIN)
    assert client.get("/api/v1/admin/metrics/usage", params={"days": 0}).status_code == 422
    assert client.get("/api/v1/admin/metrics/usage", params={"days": 999}).status_code == 422


def test_metrics_usage_empty_has_full_series(client, auth_as, mock_supabase):
    auth_as(FAKE_ADMIN)
    body = client.get("/api/v1/admin/metrics/usage", params={"days": 7}).json()
    assert len(body["series"]) == 7
    assert body["totals"]["guest_questions"] == 0
