"""Structured JSON logging and request-scoped correlation context."""

import contextvars
import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any

request_id_ctx: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "request_id", default=None
)
organization_id_ctx: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "organization_id", default=None
)


class JsonLogFormatter(logging.Formatter):
    """Formats log records as single-line JSON for production observability."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        req_id = request_id_ctx.get()
        org_id = organization_id_ctx.get()
        if req_id:
            payload["request_id"] = req_id
        if org_id:
            payload["organization_id"] = org_id

        extra = getattr(record, "extra_data", None)
        if isinstance(extra, dict):
            payload.update(extra)

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger with structured JSON formatting."""
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLogFormatter())
    root.handlers = [handler]
    # Keep noisy SQLAlchemy engine logs quiet unless debugging
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
