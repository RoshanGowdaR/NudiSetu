"""Unit tests for NudiSetu configuration and credential security."""

import pytest
from pydantic import ValidationError
from nudisetu.config import Settings


def test_settings_default_values():
    """Verify default configuration values."""
    settings = Settings(
        postgres_password="test_secret_password_123"
    )
    assert settings.host == "127.0.0.1"
    assert settings.port == 8000
    assert settings.environment == "development"
    assert settings.postgres_db == "nudisetu_db"
    assert settings.postgres_user == "nudisetu_user"
    assert settings.db_pool_size == 5


def test_settings_rejects_non_localhost_binding():
    """Verify host validator strictly rejects non-localhost addresses in local dev."""
    with pytest.raises(ValidationError) as exc_info:
        Settings(host="0.0.0.0", postgres_password="dummy")
    assert "local development mode" in str(exc_info.value)

    with pytest.raises(ValidationError) as exc_info:
        Settings(host="192.168.1.100", postgres_password="dummy")
    assert "local development mode" in str(exc_info.value)


def test_settings_rejects_invalid_port():
    """Verify port validation rejects out-of-range port numbers."""
    with pytest.raises(ValidationError):
        Settings(postgres_port=0, postgres_password="dummy")

    with pytest.raises(ValidationError):
        Settings(postgres_port=70000, postgres_password="dummy")


def test_settings_rejects_invalid_pool_size():
    """Verify connection pool constraints are validated."""
    with pytest.raises(ValidationError):
        Settings(db_pool_size=0, postgres_password="dummy")

    with pytest.raises(ValidationError):
        Settings(db_pool_size=100, postgres_password="dummy")


def test_safe_database_url_creation():
    """Verify SQLAlchemy URL is safely created without string concatenation."""
    settings = Settings(
        postgres_user="test_user",
        postgres_password="p@ssword#with%special!chars",
        postgres_host="127.0.0.1",
        postgres_port=5432,
        postgres_db="test_db",
    )
    async_url = settings.get_database_url(async_driver=True)
    assert async_url.drivername == "postgresql+asyncpg"
    assert async_url.username == "test_user"
    assert async_url.host == "127.0.0.1"
    assert async_url.port == 5432
    assert async_url.database == "test_db"
    # Verify password is correctly stored inside the URL object
    assert async_url.password == "p@ssword#with%special!chars"

    sync_url = settings.get_database_url(async_driver=False)
    assert sync_url.drivername == "postgresql"


def test_credentials_not_exposed_in_repr():
    """Verify SecretStr masks sensitive credentials in repr and string outputs."""
    raw_secret = "super_secret_unleakable_password_xyz"
    settings = Settings(postgres_password=raw_secret)

    repr_str = repr(settings)
    assert raw_secret not in repr_str
    assert "**********" in repr_str or "SecretStr" in repr_str
