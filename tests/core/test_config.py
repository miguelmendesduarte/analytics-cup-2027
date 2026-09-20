import pytest
from pydantic import ValidationError

from src.core.config import LogLevel, Settings, get_settings


def test_defaults() -> None:
    settings = Settings()
    assert settings.log_level == LogLevel.INFO
    assert "{message}" in settings.log_format


def test_log_level_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("log_level", "DEBUG")
    assert Settings().log_level == LogLevel.DEBUG


def test_unknown_env_var_is_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("not_a_setting", "whatever")
    Settings()


def test_unknown_field_forbidden() -> None:
    with pytest.raises(ValidationError):
        Settings.model_validate({"not_a_setting": "whatever"})


def test_get_settings_is_cached() -> None:
    get_settings.cache_clear()
    assert get_settings() is get_settings()
    get_settings.cache_clear()
