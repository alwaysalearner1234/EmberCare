from __future__ import annotations

import base64
import json
import time
import uuid
from typing import Any, Dict, Optional

from agent.schemas import WebMCPToolName
from agent.voice_pipeline import EmberCareVoicePipeline
from backend.src.db import EmberCareDynamoRepository
from backend.src.logger import log_event

CORS_HEADERS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Content-Type,Authorization",
    "Access-Control-Allow-Methods": "GET,POST,OPTIONS",
}

_default_repo = EmberCareDynamoRepository()
_default_pipeline = EmberCareVoicePipeline()


def _response(status_code: int, body: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": CORS_HEADERS,
        "body": json.dumps(body),
    }


def _parse_event_body(event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    raw = event.get("body")
    if raw is None:
        return {}
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        if not raw.strip():
            return {}
        try:
            parsed = json.loads(raw)
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None
    return None


def _request_id(event: Dict[str, Any], context: Any) -> str:
    if context is not None and getattr(context, "aws_request_id", None):
        return str(context.aws_request_id)
    return str(event.get("requestContext", {}).get("requestId") or uuid.uuid4().hex[:10])


def health_handler(event: Dict[str, Any], context: Any = None) -> Dict[str, Any]:
    return _response(200, {"ok": True, "service": "embercare-api", "frozen": True})


def mock_propose_handler(event: Dict[str, Any], context: Any = None) -> Dict[str, Any]:
    """Day 1 mock endpoint returning contract-compliant WebMCP proposal payloads."""
    t0 = time.perf_counter()
    req_id = _request_id(event, context)
    body = _parse_event_body(event)
    if body is None:
        log_event("mock_propose", req_id, 400, (time.perf_counter() - t0) * 1000, {"error": "invalid_json"})
        return _response(400, {"error": "Invalid JSON request body."})

    text = str(body.get("text") or "Book me a warm lunch for tomorrow")
    result = _default_pipeline.process_text_request(text)
    payload = result.to_dict()
    payload["mock"] = True
    log_event("mock_propose", req_id, 200, (time.perf_counter() - t0) * 1000, {"status": payload["status"]})
    return _response(200, payload)


def voice_propose_handler(
    event: Dict[str, Any],
    context: Any = None,
    pipeline: Optional[EmberCareVoicePipeline] = None,
) -> Dict[str, Any]:
    """Propose a WebMCP action from base64 audio bytes or spoken text."""
    t0 = time.perf_counter()
    req_id = _request_id(event, context)
    pipe = pipeline or _default_pipeline
    body = _parse_event_body(event)
    if body is None:
        log_event("voice_propose", req_id, 400, (time.perf_counter() - t0) * 1000, {"error": "invalid_json"})
        return _response(400, {"error": "Invalid JSON request body."})

    if "audio_base64" in body:
        try:
            audio_bytes = base64.b64decode(str(body["audio_base64"]), validate=True)
        except Exception:
            log_event("voice_propose", req_id, 400, (time.perf_counter() - t0) * 1000, {"error": "invalid_base64"})
            return _response(400, {"error": "Invalid base64 audio payload."})

        res = pipe.process_voice_bytes(
            audio_bytes=audio_bytes,
            filename=str(body.get("filename") or "request.webm"),
            mock_transcript_hint=body.get("mock_transcript_hint"),
            mock_confidence=float(body.get("mock_confidence", 0.96)),
        )
    else:
        text = str(body.get("text") or "")
        res = pipe.process_text_request(text)

    payload = res.to_dict()
    log_event("voice_propose", req_id, 200, (time.perf_counter() - t0) * 1000, {"status": payload["status"]})
    return _response(200, payload)


def webmcp_execute_handler(
    event: Dict[str, Any],
    context: Any = None,
    repo: Optional[EmberCareDynamoRepository] = None,
) -> Dict[str, Any]:
    """Execute a confirmed WebMCP tool call against DynamoDB."""
    t0 = time.perf_counter()
    req_id = _request_id(event, context)
    db = repo or _default_repo
    body = _parse_event_body(event)
    if body is None:
        log_event("webmcp_execute", req_id, 400, (time.perf_counter() - t0) * 1000, {"error": "invalid_json"})
        return _response(400, {"error": "Invalid JSON request body."})

    if body.get("confirmed") is not True:
        log_event("webmcp_execute", req_id, 400, (time.perf_counter() - t0) * 1000, {"error": "confirmation_required"})
        return _response(
            400,
            {
                "error": "Confirmation required before executing backend action.",
                "confirmed": False,
            },
        )

    tool_name = body.get("tool_name")
    params = body.get("parameters")
    if not isinstance(params, dict):
        log_event("webmcp_execute", req_id, 400, (time.perf_counter() - t0) * 1000, {"error": "invalid_parameters"})
        return _response(400, {"error": "Field 'parameters' must be an object."})

    try:
        if tool_name == WebMCPToolName.APPLY_WINTER_MEAL.value:
            for req_key in ("meal_type", "delivery_date", "delivery_time"):
                if not params.get(req_key):
                    return _response(400, {"error": f"Missing required parameter: {req_key}"})
            record = db.put_meal_booking(params)
            msg = (
                f"Confirmed! Your {params['meal_type'].replace('_', ' ')} is booked for "
                f"{params['delivery_date']} at {params['delivery_time']}."
            )
            log_event("webmcp_execute", req_id, 200, (time.perf_counter() - t0) * 1000, {"tool": tool_name, "record_id": record["record_id"]})
            return _response(200, {"executed": True, "tool_name": tool_name, "user_message": msg, "record": record})

        if tool_name == WebMCPToolName.BOOK_COMMUNITY_CHECK_IN.value:
            for req_key in ("check_in_type", "visit_date", "visit_time"):
                if not params.get(req_key):
                    return _response(400, {"error": f"Missing required parameter: {req_key}"})
            record = db.put_community_check_in(params)
            msg = (
                f"Confirmed! Your community check-in is scheduled for "
                f"{params['visit_date']} at {params['visit_time']}."
            )
            log_event("webmcp_execute", req_id, 200, (time.perf_counter() - t0) * 1000, {"tool": tool_name, "record_id": record["record_id"]})
            return _response(200, {"executed": True, "tool_name": tool_name, "user_message": msg, "record": record})

        if tool_name == WebMCPToolName.CHECK_LOCAL_WELFARE_NOTICE.value:
            notices = db.query_welfare_notices(
                district=str(params.get("district") or "local"),
                notice_category=str(params.get("notice_category") or "all"),
            )
            summary = "; ".join(f"{n['title']}: {n['message']}" for n in notices) or "No active winter notices."
            log_event("webmcp_execute", req_id, 200, (time.perf_counter() - t0) * 1000, {"tool": tool_name, "count": len(notices)})
            return _response(200, {"executed": True, "tool_name": tool_name, "user_message": summary, "notices": notices})

        log_event("webmcp_execute", req_id, 400, (time.perf_counter() - t0) * 1000, {"error": "unknown_tool"})
        return _response(400, {"error": f"Unsupported WebMCP tool: {tool_name}"})
    except Exception as exc:  # pragma: no cover
        log_event("webmcp_execute", req_id, 400, (time.perf_counter() - t0) * 1000, {"error": str(exc)})
        return _response(400, {"error": f"Request could not be processed: {exc}"})
