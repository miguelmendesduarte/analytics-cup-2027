import pytest
from loguru import logger

from src.core.config import LogLevel, Settings
from src.core.logging import configure_logging


def test_log_level_filters_lower_severity_messages(
    capsys: pytest.CaptureFixture[str],
) -> None:
    settings = Settings(log_level=LogLevel.WARNING)
    configure_logging(settings)
    try:
        logger.info("this should be suppressed")
        logger.warning("this should appear")
        captured = capsys.readouterr()
    finally:
        logger.remove()

    assert "this should be suppressed" not in captured.out
    assert "this should appear" in captured.out
