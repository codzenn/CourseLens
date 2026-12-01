import asyncio
import ssl
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from app.api.errors import APIError
from app.api.oidc import OIDCVerifier


@pytest.fixture
def signing_keys():
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return private_key, private_key.public_key()


def create_verifier(public_key) -> OIDCVerifier:
    verifier = OIDCVerifier(
        issuer="https://identity.example/",
        audience="courselens-api",
        jwks_url="https://identity.example/.well-known/jwks.json",
        algorithms=("RS256",),
        clock_skew_seconds=0,
    )
    verifier._jwks = SimpleNamespace(
        get_signing_key_from_jwt=lambda _token: SimpleNamespace(key=public_key)
    )
    return verifier


def create_token(private_key, **overrides) -> str:
    now = datetime.now(UTC)
    claims = {
        "iss": "https://identity.example/",
        "aud": "courselens-api",
        "sub": "provider|user-123",
        "iat": now,
        "exp": now + timedelta(minutes=5),
        **overrides,
    }
    return jwt.encode(claims, private_key, algorithm="RS256", headers={"kid": "test"})


def test_oidc_access_token_resolves_only_verified_subject(signing_keys):
    private_key, public_key = signing_keys
    verifier = create_verifier(public_key)

    subject = asyncio.run(verifier.verify(create_token(private_key)))

    assert subject == "provider|user-123"


def test_oidc_jwks_client_uses_verified_system_trust_context():
    verifier = OIDCVerifier(
        issuer="https://identity.example/",
        audience="courselens-api",
        jwks_url="https://identity.example/.well-known/jwks.json",
        algorithms=("RS256",),
        clock_skew_seconds=0,
    )

    assert verifier._jwks.ssl_context.verify_mode == ssl.CERT_REQUIRED
    assert verifier._jwks.ssl_context.check_hostname
    assert verifier._jwks.ssl_context.get_ca_certs()


@pytest.mark.parametrize(
    "claims",
    [
        {"aud": "another-api"},
        {"iss": "https://attacker.example/"},
        {"exp": datetime.now(UTC) - timedelta(minutes=1)},
    ],
)
def test_oidc_rejects_wrong_audience_issuer_or_expired_token(
    signing_keys,
    claims,
    caplog,
):
    caplog.set_level("INFO", logger="app.api.oidc")
    private_key, public_key = signing_keys
    verifier = create_verifier(public_key)

    with pytest.raises(APIError) as error:
        asyncio.run(verifier.verify(create_token(private_key, **claims)))

    assert error.value.status_code == 401
    assert error.value.code == "authentication_required"
    assert "OIDC bearer token failed claim validation" in caplog.text


def test_oidc_rejects_tokens_signed_with_unconfigured_algorithm(signing_keys):
    _, public_key = signing_keys
    verifier = create_verifier(public_key)
    token = jwt.encode(
        {
            "iss": "https://identity.example/",
            "aud": "courselens-api",
            "sub": "provider|user-123",
            "exp": datetime.now(UTC) + timedelta(minutes=5),
        },
        "not-an-rsa-key-with-enough-bytes-for-hmac",
        algorithm="HS256",
        headers={"kid": "test"},
    )

    with pytest.raises(APIError) as error:
        asyncio.run(verifier.verify(token))

    assert error.value.status_code == 401
