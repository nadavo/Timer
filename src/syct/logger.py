import logging
from time import localtime, strftime
from typing import Optional

DEFAULT_TIME_FORMAT = "%H:%M:%S"
DEFAULT_LOGGER_NAME = "syct"


def init_logger(
    logger: Optional[logging.Logger] = None,
    level: int = logging.INFO,
    name: str = DEFAULT_LOGGER_NAME,
    time_format: str = DEFAULT_TIME_FORMAT,
) -> logging.Logger:
    """Return a configured logger, leaving any user-supplied logger unmodified."""
    if logger is not None:
        return logger

    resolved_logger = logging.getLogger(name)
    if resolved_logger.level == logging.NOTSET or level < resolved_logger.level:
        resolved_logger.setLevel(level)

    formatter = logging.Formatter(
        "{levelname} - {asctime} - {message}",
        datefmt=time_format,
        style="{",
    )
    if not resolved_logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(formatter)
        setattr(handler, "_syct_default", True)
        resolved_logger.addHandler(handler)
        resolved_logger.propagate = False
    else:
        for handler in resolved_logger.handlers:
            if getattr(handler, "_syct_default", False):
                handler.setFormatter(formatter)
    return resolved_logger


def get_default_timestamp(time_format: str = DEFAULT_TIME_FORMAT) -> str:
    """Return a formatted wall-clock timestamp prefix."""
    return f"{strftime(time_format, localtime())} -"
