import json
import logging
import time

logger = logging.getLogger("sutradhar")


class StructuredFormatter(logging.Formatter):
    """Minimal JSON log formatter so production logs are machine readable."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        for key in ("request_id", "scenario_id", "duration_ms"):
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value
        return json.dumps(payload, default=str)


class Timer:
    """Context manager that logs the duration of a block."""

    def __init__(self, label: str, **context):
        self.label = label
        self.context = context
        self.start = 0.0

    def __enter__(self):
        self.start = time.perf_counter()
        return self

    def __exit__(self, *exc_info):
        duration_ms = round((time.perf_counter() - self.start) * 1000, 2)
        logger.info(
            "%s completed",
            self.label,
            extra={"duration_ms": duration_ms, **self.context},
        )