import asyncio
import logging
import ssl
from functools import lru_cache

import certifi
import jwt
from jwt import PyJWKClient
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.errors import APIError
from app.models import User

logger = logging.getLogger(__name__)


class OIDCVerifier:
    """Validates asymmetric OIDC access tokens against a configured JWKS URL."""

    def __init__(
        self,
        issuer: str,
        audience: str,
        jwks_url: str,
        algorithms: tuple[str, ...],
        clock_skew_seconds: int,
    ) -> None:
        if not issuer.startswith(("https://", "http://")):
            raise ValueError("OIDC issuer must be an absolute HTTP(S) URL.")
        if not jwks_url.startswith(("https://", "http://")):
            raise ValueError("OIDC JWKS URL must be an absolute HTTP(S) URL.")
        if not algorithms or any(
            algorithm not in {"RS256", "RS384", "RS512", "ES256", "ES384"}
            for algorithm in algorithms
        ):
            raise ValueError("Only asymmetric RSA and ECDSA JWT algorithms are allowed.")
        self.issuer = issuer
        self.audience = audience
        self.algorithms = algorithms
        self.clock_skew_seconds = clock_skew_seconds
        self._jwks = PyJWKClient(
            jwks_url,
            timeout=5,
            ssl_context=ssl.create_default_context(cafile=certifi.where()),
        )

    async def verify(self, token: str) -> str:
        if not token or len(token) > 16_384:
            raise APIError(
                401,
                "authentication_required",
                "A valid bearer access token is required.",
            )
        try:
            signing_key = await asyncio.to_thread(
                self._jwks.get_signing_key_from_jwt,
                token,
            )
        except jwt.PyJWKClientConnectionError as exc:
            logger.warning("OIDC signing keys are temporarily unavailable.")
            raise APIError(
                503,
                "identity_provider_unavailable",
                "Authentication is temporarily unavailable.",
            ) from exc
        except jwt.PyJWKClientError as exc:
            logger.info(
                "OIDC bearer token rejected during signing-key lookup (%s).",
                type(exc).__name__,
            )
            raise APIError(
                401,
                "authentication_required",
                "A valid bearer access token is required.",
            ) from exc
        except jwt.InvalidTokenError as exc:
            logger.info(
                "OIDC bearer token rejected before claim validation (%s).",
                type(exc).__name__,
            )
            raise APIError(
                401,
                "authentication_required",
                "A valid bearer access token is required.",
            ) from exc

        try:
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=list(self.algorithms),
                audience=self.audience,
                issuer=self.issuer,
                leeway=self.clock_skew_seconds,
                options={"require": ["exp", "sub"]},
            )
        except jwt.InvalidTokenError as exc:
            logger.info(
                "OIDC bearer token failed claim validation (%s).",
                type(exc).__name__,
            )
            raise APIError(
                401,
                "authentication_required",
                "A valid bearer access token is required.",
            ) from exc
        subject = claims.get("sub")
        if not isinstance(subject, str) or not subject.strip() or len(subject) > 255:
            logger.info("OIDC bearer token rejected for an invalid subject claim.")
            raise APIError(
                401,
                "authentication_required",
                "A valid bearer access token is required.",
            )
        return subject


@lru_cache(maxsize=8)
def get_oidc_verifier(
    issuer: str,
    audience: str,
    jwks_url: str,
    algorithms: tuple[str, ...],
    clock_skew_seconds: int,
) -> OIDCVerifier:
    return OIDCVerifier(
        issuer,
        audience,
        jwks_url,
        algorithms,
        clock_skew_seconds,
    )


async def resolve_user_id(
    session: AsyncSession,
    issuer: str,
    subject: str,
) -> User:
    """Map only verified issuer/subject claims to a local principal."""

    async with session.begin():
        statement = (
            insert(User)
            .values(issuer=issuer, subject=subject)
            .on_conflict_do_nothing(constraint="uq_users_issuer_subject")
            .returning(User.id)
        )
        inserted_id = (await session.execute(statement)).scalar_one_or_none()
        if inserted_id is not None:
            result = await session.execute(select(User).where(User.id == inserted_id))
        else:
            result = await session.execute(
                select(User).where(User.issuer == issuer, User.subject == subject)
            )
        user = result.scalar_one_or_none()
        if user is None:
            raise RuntimeError("Validated identity did not resolve to a local user.")
    return user
