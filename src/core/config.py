"""Application settings and configuration."""

from enum import StrEnum
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class LogLevel(StrEnum):
    CRITICAL = "CRITICAL"
    ERROR = "ERROR"
    WARNING = "WARNING"
    INFO = "INFO"
    DEBUG = "DEBUG"


class Settings(BaseSettings):
    """Application settings and configuration."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="forbid",
    )

    # Logging
    log_level: LogLevel = Field(
        default=LogLevel.INFO,
        description="Logging level for the application.",
    )
    log_format: str = Field(
        default="{time:DD/MM/YYYY HH:mm:ss} | {level} | {name} | {message}",
        description="Format for log messages.",
    )

    # Paths
    data_dir: Path = Field(
        default=Path(__file__).resolve().parents[2] / "data",
        description="Directory for storing application data.",
    )

    # Processing
    build_up_tail_seconds: float = Field(
        default=2.0,
        ge=0,
        description=(
            "Seconds kept after a build-up phase ends, so triggered presses that end the"
            " build-up are not cut off."
        ),
    )

    # Triggered press detection
    press_max_active: int = Field(
        default=3,
        ge=0,
        description="Most defending players that may be active while the defence holds shape.",
    )
    press_hold_seconds: float = Field(
        default=1.0,
        gt=0,
        description="How long the defence must hold shape before a triggered press.",
    )
    press_jog_kmh: float = Field(
        default=7.0,
        gt=0,
        description=(
            "About the walking/jogging boundary of Bradley et al. (2009), who start"
            " jogging at 7.2 km/h. Below it in any direction, a player holds"
            " position; at or above it forward, he is jogging forward."
        ),
    )
    press_sustain_seconds: float = Field(
        default=1.0,
        gt=0,
        description="How long a player must keep jogging forward to count as pressing.",
    )
    press_min_new: int = Field(
        default=2,
        ge=1,
        description=(
            "Fewest players who were holding position that must jog forward together."
        ),
    )
    press_window_seconds: float = Field(
        default=3.0,
        gt=0,
        description="Time after the hold within which the triggered press must form.",
    )
    press_gap_seconds: float = Field(
        default=10.0,
        ge=0,
        description="Shortest time between two triggered presses by the same team.",
    )
    press_restart_settle_seconds: float = Field(
        default=3.0,
        ge=0,
        description=(
            "Time after a restart before a triggered press may start, as everyone"
            " moves when play resumes."
        ),
    )

    @property
    def outputs_dir(self) -> Path:
        """Directory for the pipeline's results, rebuilt by `src.main`."""
        return self.data_dir / "outputs"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Retrieve the cached application settings.

    Call `get_settings.cache_clear()` to clear the cached settings if needed.

    Returns:
        Settings: The cached application settings instance.
    """
    return Settings()
