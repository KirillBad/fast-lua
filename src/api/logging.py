import logging
import logfire
from src.core.config import config


def setup_logging(level=logging.INFO):
    logfire.configure(
        send_to_logfire="if-token-present",
        token=config.LOGFIRE_TOKEN.get_secret_value() if config.LOGFIRE_TOKEN else None,
        console=False,
    )
    logfire.instrument_pydantic_ai()
    logging.basicConfig(
        level=level,
        datefmt="%Y-%m-%d %H:%M:%S",
        format="[%(asctime)s.%(msecs)03d] %(module)10s:%(lineno)-3d %(levelname)-8s - %(message)s",
    )
