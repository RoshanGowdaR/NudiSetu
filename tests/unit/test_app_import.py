"""Unit test: Verify that NudiSetu application and core modules import successfully."""

import pytest


def test_app_import():
    """Verify application imports and exposes the FastAPI app object."""
    from nudisetu.main import app
    assert app is not None
    assert app.title == "NudiSetu Backend"
    assert app.version == "0.1.0"


def test_storage_package_import():
    """Verify storage package exports core components."""
    from nudisetu import storage
    assert hasattr(storage, "Base")
    assert hasattr(storage, "get_engine")
    assert hasattr(storage, "get_sessionmaker")
    assert hasattr(storage, "get_db_session")
    assert hasattr(storage, "check_database_health")
    assert hasattr(storage, "close_engine")


def test_config_package_import():
    """Verify config package exports Settings and get_settings."""
    from nudisetu.config import Settings, get_settings
    assert Settings is not None
    assert callable(get_settings)
