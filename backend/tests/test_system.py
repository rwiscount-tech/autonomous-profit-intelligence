import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.main import create_app


@pytest.fixture
def client():
    with TestClient(create_app(Settings(app_environment="test"))) as test_client:
        yield test_client


def test_liveness(client):
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "alive"}
    assert response.headers["X-Request-ID"]


def test_database_readiness(client):
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_database_unavailable():
    settings = Settings(postgres_host="127.0.0.1", postgres_port=1)
    with TestClient(create_app(settings)) as client:
        response = client.get("/health/ready")
        assert response.status_code == 503
        assert response.json() == {
            "error": {
                "message": "Service Unavailable",
                "request_id": response.headers["X-Request-ID"],
            }
        }
        assert client.get("/health/live").status_code == 200


def test_system_info(client):
    response = client.get("/api/v1/system/info")
    assert response.status_code == 200
    assert response.json() == {
        "name": "Autonomous Profit Intelligence Engine",
        "version": "0.1.0",
        "environment": "test",
        "execution_mode": "demonstration",
    }


def test_system_info_excludes_secrets(monkeypatch):
    secrets = {
        "POSTGRES_PASSWORD": "private-db-password",
        "POSTGRES_HOST": "private-db-host",
        "POSTGRES_USER": "private-db-user",
        "POSTGRES_DB": "private-db-name",
        "OPENAI_API_KEY": "private-external-key",
    }
    for name, value in secrets.items():
        monkeypatch.setenv(name, value)
    with TestClient(create_app(Settings())) as client:
        response = client.get("/api/v1/system/info")
    assert response.status_code == 200
    assert all(value not in response.text for value in secrets.values())


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("APP_ENVIRONMENT", "unknown"),
        ("EXECUTION_MODE", "live"),
        ("LOG_LEVEL", "verbose"),
        ("POSTGRES_PORT", "65536"),
        ("POSTGRES_PASSWORD", ""),
    ],
)
def test_configuration_rejects_invalid_values(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError):
        Settings()
