from fastapi.testclient import TestClient

from app.api.dependencies import get_settings
from app.core.config import settings
from app.main import app

client = TestClient(app)


def test_health_check():
    response = client.get("/health")

    assert response.status_code == 200

    assert response.json() == {
        "status": "healthy",
        "service": "courselens-api",
        "version": "0.1.0",
    }


def test_readiness_fails_closed_when_oidc_is_not_configured():
    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_settings] = lambda: settings.model_copy(
        update={
            "oidc_issuer": None,
            "oidc_audience": None,
            "oidc_jwks_url": None,
        }
    )
    try:
        response = client.get("/health/ready")
    finally:
        app.dependency_overrides = original_overrides

    assert response.status_code == 503
    assert response.json() == {
        "status": "not_ready",
        "reason": "authentication_not_configured",
    }


def test_metrics_endpoint_reports_http_metrics():
    response = client.get("/internal/metrics")

    assert response.status_code == 200
    assert "courselens_http_requests_total" in response.text
