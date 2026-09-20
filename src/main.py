"""Main entry point for the analytics-cup-2027 application."""

from .core.config import get_settings
from .core.logging import configure_logging


def main() -> None:
    settings = get_settings()
    configure_logging(settings)
    print("Hello from analytics-cup-2027!")
    print(f"Current log level: {settings.log_level}")


if __name__ == "__main__":
    main()
