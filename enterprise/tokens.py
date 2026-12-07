
from datetime import datetime, timedelta, timezone

import jwt

from shared.config import (
    JWT_SECRET_KEY,
    JWT_ALGORITHM,
    JWT_EXPIRY_MINUTES,
)


def validate_secret_key():
    if len(JWT_SECRET_KEY) < 32:
        raise RuntimeError(
            "JWT secret key is missing or too short"
        )


def create_access_token(employee_id: int) -> str:
    validate_secret_key()

    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(employee_id),
        "iat": now,
        "exp": now + timedelta(
            minutes=JWT_EXPIRY_MINUTES
        ),
    }

    return jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM,
    )


def decode_access_token(token: str) -> int:
    validate_secret_key()

    payload = jwt.decode(
        token,
        JWT_SECRET_KEY,
        algorithms=[JWT_ALGORITHM],
        options={
            "require": ["sub", "iat", "exp"]
        },
    )

    return int(payload["sub"])
