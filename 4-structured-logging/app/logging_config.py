import logging
import re
import sys

import structlog
from structlog.types import EventDict, WrappedLogger


_configured = False
_safe_identifier = re.compile(r"[A-Za-z0-9_-]{1,64}", re.ASCII)
_sensitive_fields = {"password", "token", "api_key", "authorization", "secret"}


def safe_device_id(value: str) -> str:
    return value if _safe_identifier.fullmatch(value) else "[redacted]"


def redact_sensitive_fields(
    logger: WrappedLogger, method_name: str, event_dict: EventDict
) -> EventDict:
    for key in event_dict:
        if key.lower() in _sensitive_fields:
            event_dict[key] = "***"
    return event_dict


def configure_logging() -> None:
    global _configured
    if _configured:
        return

    logger = logging.getLogger("netpulse")
    logger.setLevel(logging.INFO)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(message)s"))
        logger.addHandler(handler)
    logger.propagate = False

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="iso", utc=True),
            redact_sensitive_fields,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=False,
    )
    _configured = True
