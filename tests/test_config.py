import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_production_rejects_unsafe_defaults() -> None:
    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            secret_key="change-me-run-python-secrets-token-hex-32",
            cors_origins="https://admin.example.com",
        )

    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            secret_key="a" * 64,
            debug=True,
            cors_origins="https://admin.example.com",
        )

    with pytest.raises(ValidationError):
        Settings(
            environment="production",
            secret_key="a" * 64,
            cors_origins="*",
        )


def test_jwt_algorithm_is_restricted_to_hmac() -> None:
    with pytest.raises(ValidationError):
        Settings(jwt_algorithm="none")
