from __future__ import annotations

from sip.core.logging_config import configure_logging
from sip.core.settings import get_settings
from sip.pipeline.orchestration.scheduler import run_scheduler_forever


def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    run_scheduler_forever(settings)


if __name__ == "__main__":
    main()
