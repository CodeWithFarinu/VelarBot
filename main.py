"""Trading bot process entry point (normally launched by control.py).

    python main.py
"""

from velarbot.container import ServiceContainer
from velarbot.runtime.logging_setup import configure_logging


def main() -> None:
    configure_logging()
    ServiceContainer().bot.run()


if __name__ == "__main__":
    main()
