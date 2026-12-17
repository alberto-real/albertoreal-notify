from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_ok():
    assert client.get("/health").json() == {"status": "ok"}


def test_cors_allows_configured_origin():
    response = client.options(
        "/health",
        headers={
            "Origin": "https://albertoreal.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.headers["access-control-allow-origin"] == "https://albertoreal.com"


def test_root_answers_200_for_the_tunnel_smoke_test():
    assert client.get("/").status_code == 200
