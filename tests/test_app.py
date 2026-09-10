def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_root(client):
    r = client.get("/")
    body = r.json()
    assert r.status_code == 200
    assert body["docs"] == "/docs"
    assert body["version"]


def test_openapi_paths_are_versioned(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert "/api/v1/chat/send" in paths
    assert "/api/v1/auth/me" in paths
    assert "/api/v1/admin/stats" in paths
    # nada de negócio fora do prefixo
    business = [p for p in paths if p not in ("/", "/health")]
    assert all(p.startswith("/api/v1/") for p in business)


def test_legacy_unversioned_route_is_gone(client):
    assert client.post("/chat/send", json={"message": "oi"}).status_code == 404
