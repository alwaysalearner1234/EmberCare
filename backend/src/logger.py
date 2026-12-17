from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

_logger = logging.getLogger("embercare.backend")
if not _logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    _logger.addHandler(_handler)
_logger.setLevel(logging.INFO)


def log_event(
    event_name: str,
    request_id: str,
    status_code: int,
    latency_ms: float,
    details: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "service": "embercare-api",
        "event": event_name,
        "request_id": request_id,
        "status_code": status_code,
        "latency_ms": round(latency_ms, 2),
        "details": details or {},
    }
    _logger.info(json.dumps(payload))
    return payload
