from uuid import uuid4

from fastapi.testclient import TestClient

from app.api.dependencies import get_current_owner, get_db_session, get_settings
from app.api.v1.routes.courses import get_course_service
from app.core.config import settings
from app.main import app
from app.models import Course


def test_missing_bearer_token_is_rejected_with_standard_error_envelope():
    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_settings] = lambda: settings.model_copy(
        update={
            "oidc_issuer": "https://issuer.example/",
            "oidc_audience": "courselens-api",
            "oidc_jwks_url": "https://issuer.example/.well-known/jwks.json",
        }
    )
    try:
        with TestClient(app) as client:
            response = client.get(
                "/api/v1/courses",
            )
    finally:
        app.dependency_overrides = original_overrides

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "authentication_required"
    assert response.headers["www-authenticate"] == "Bearer"


def test_api_fails_closed_when_oidc_authentication_is_unconfigured():
    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_settings] = lambda: settings.model_copy(
        update={
            "oidc_issuer": None,
            "oidc_audience": None,
            "oidc_jwks_url": None,
        }
    )
    try:
        with TestClient(app) as client:
            response = client.get("/api/v1/courses")
    finally:
        app.dependency_overrides = original_overrides

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "oidc_auth_not_configured"


def test_course_create_route_uses_injected_service_and_response_envelope():
    owner_id = uuid4()
    original_overrides = app.dependency_overrides.copy()

    async def provide_session():
        yield object()

    class FakeCourseService:
        async def create_course(self, _session, request_owner_id, request):
            assert request_owner_id == owner_id
            return Course(
                id=uuid4(),
                owner_id=owner_id,
                title=request.title.strip(),
                description=request.description,
                sections=[],
            )

    app.dependency_overrides[get_db_session] = provide_session
    app.dependency_overrides[get_current_owner] = lambda: owner_id
    app.dependency_overrides[get_course_service] = FakeCourseService
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/courses",
                json={
                    "title": " Biology ",
                    "description": "Introductory course",
                    "sections": [],
                },
            )
    finally:
        app.dependency_overrides = original_overrides

    assert response.status_code == 201
    assert response.json()["data"]["title"] == "Biology"
    assert response.json()["data"]["sections"] == []


def test_request_validation_uses_standard_error_envelope_without_input_values():
    owner_id = uuid4()
    original_overrides = app.dependency_overrides.copy()

    async def provide_session():
        yield object()

    app.dependency_overrides[get_db_session] = provide_session
    app.dependency_overrides[get_current_owner] = lambda: owner_id
    try:
        with TestClient(app) as client:
            response = client.post("/api/v1/courses", json={"title": "   "})
    finally:
        app.dependency_overrides = original_overrides

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "request_validation_failed"
    assert "input" not in response.json()["error"]["details"][0]
