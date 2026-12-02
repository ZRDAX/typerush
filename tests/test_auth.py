from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import UUID

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import HTTPException

from backend.app.core import auth
from backend.app.core.config import Settings

USER_ID = UUID("4ca76d0b-45b6-4c68-a23f-5d5a10b240f1")
ISSUER = "https://typerush-test.supabase.co/auth/v1"


class FakeJwksClient:
    def __init__(self, key: ec.EllipticCurvePublicKey) -> None:
        self.key = key

    def get_signing_key_from_jwt(self, _: str) -> SimpleNamespace:
        return SimpleNamespace(key=self.key, algorithm_name="ES256")


def signed_token(private_key: ec.EllipticCurvePrivateKey, **claims: object) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(USER_ID),
        "iss": ISSUER,
        "aud": "authenticated",
        "role": "authenticated",
        "email": "player@example.com",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=5)).timestamp()),
        **claims,
    }
    return jwt.encode(payload, private_key, algorithm="ES256", headers={"kid": "test-key"})


@pytest.mark.asyncio
async def test_asymmetric_supabase_token_is_verified(monkeypatch: pytest.MonkeyPatch) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    monkeypatch.setattr(auth, "_jwks_client", lambda _: FakeJwksClient(private_key.public_key()))
    settings = Settings(
        supabase_url="https://typerush-test.supabase.co",
        supabase_jwt_issuer=ISSUER,
    )

    principal = await auth.verify_supabase_token(signed_token(private_key), settings)

    assert principal.id == USER_ID
    assert principal.email == "player@example.com"
    assert "access_token" not in repr(principal)


@pytest.mark.asyncio
async def test_custom_jwt_issuer_is_independent_from_connection_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    monkeypatch.setattr(auth, "_jwks_client", lambda _: FakeJwksClient(private_key.public_key()))
    settings = Settings(
        supabase_url="http://host.docker.internal:54321",
        supabase_jwt_issuer=ISSUER,
    )

    principal = await auth.verify_supabase_token(signed_token(private_key), settings)

    assert principal.id == USER_ID


@pytest.mark.asyncio
async def test_wrong_audience_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    monkeypatch.setattr(auth, "_jwks_client", lambda _: FakeJwksClient(private_key.public_key()))
    settings = Settings(
        supabase_url="https://typerush-test.supabase.co",
        supabase_jwt_issuer=ISSUER,
    )

    with pytest.raises(HTTPException) as error:
        await auth.verify_supabase_token(signed_token(private_key, aud="anon"), settings)

    assert error.value.status_code == 401


@pytest.mark.asyncio
async def test_wrong_role_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    monkeypatch.setattr(auth, "_jwks_client", lambda _: FakeJwksClient(private_key.public_key()))
    settings = Settings(
        supabase_url="https://typerush-test.supabase.co",
        supabase_jwt_issuer=ISSUER,
    )

    with pytest.raises(HTTPException) as error:
        await auth.verify_supabase_token(signed_token(private_key, role="anon"), settings)

    assert error.value.status_code == 401
