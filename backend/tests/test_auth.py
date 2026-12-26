from unittest.mock import MagicMock

import httpx
import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.core import auth
from app.core.database import get_db
from main import app

API_ROUTES = [
    (method, route.path.replace("{job_id}", "some-id"))
    for route in app.routes
    if isinstance(route, APIRoute) and route.path.startswith("/api")
    for method in route.methods
]
HEADERS = {"Authorization": "Bearer signed.token"}


@pytest.fixture
def db():
    mock = MagicMock()
    mock.query.return_value.order_by.return_value.limit.return_value.all.return_value = []
    app.dependency_overrides[get_db] = lambda: mock
    yield mock
    app.dependency_overrides.clear()


@pytest.fixture
def client(db):
    return TestClient(app)


def auth_service(monkeypatch, handler):
    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        auth.httpx,
        "AsyncClient",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
    )


def test_api_routes_are_covered():
    assert len(API_ROUTES) >= 5


@pytest.mark.parametrize("method,path", API_ROUTES)
def test_every_api_route_requires_a_session(client, db, method, path):
    assert client.request(method, path).status_code == 401
    db.query.assert_not_called()


def test_valid_session_is_accepted(client, monkeypatch):
    def handler(request):
        assert str(request.url) == "http://auth.test/api/verify-session"
        assert b"signed.token" in request.content
        return httpx.Response(200, json={"valid": True, "user": {"id": "1"}})

    auth_service(monkeypatch, handler)
    response = client.get("/api/jobs/status", headers=HEADERS)
    assert response.status_code == 200
    assert response.json() == []


def test_invalid_session_is_rejected(client, db, monkeypatch):
    auth_service(monkeypatch, lambda request: httpx.Response(401))
    assert client.get("/api/jobs/status", headers=HEADERS).status_code == 401
    db.query.assert_not_called()


def unreachable(request):
    raise httpx.ConnectError("down")


@pytest.mark.parametrize(
    "handler",
    [
        unreachable,
        lambda request: httpx.Response(500),
        lambda request: httpx.Response(200, text="not json"),
        lambda request: httpx.Response(200, json={}),
    ],
)
def test_access_is_denied_when_verification_fails(client, db, monkeypatch, handler):
    auth_service(monkeypatch, handler)
    assert client.get("/api/jobs/status", headers=HEADERS).status_code == 503
    db.query.assert_not_called()


def test_health_stays_public(client):
    assert client.get("/health").status_code == 200
