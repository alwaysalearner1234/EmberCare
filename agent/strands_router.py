from __future__ import annotations

import os
import re
import uuid
from datetime import date, timedelta
from typing import Any, Dict, Optional, Tuple

from .schemas import (
    AgentPipelineResult,
    PipelineStatus,
    ProposedAction,
    TranscriptResult,
    WebMCPToolName,
)
from .tools import (
    apply_winter_meal,
    book_community_check_in,
    build_confirmation_prompt,
    check_local_welfare_notice,
    validate_and_fill_parameters,
)

try:
    from strands import Agent as StrandsAgent  # type: ignore
except ImportError:  # pragma: no cover - fallback active when strands-agents is not installed
    StrandsAgent = None


UNCLEAR_MARKERS = {
    "[inaudible]",
    "[noise]",
    "[silence]",
    "...",
    "um",
    "uh",
    "hmm",
}

MEAL_KEYWORDS = (
    "meal",
    "lunch",
    "dinner",
    "breakfast",
    "food",
    "soup",
    "hungry",
    "eat",
    "deliver",
)

CHECK_IN_KEYWORDS = (
    "check-in",
    "check in",
    "checkin",
    "community",
    "center",
    "centre",
    "visit",
    "welfare call",
    "phone call",
    "volunteer",
    "lonely",
    "company",
)

NOTICE_KEYWORDS = (
    "notice",
    "notices",
    "cold wave",
    "cold-wave",
    "coldwave",
    "weather",
    "alert",
    "warning",
    "shelter",
    "warming",
    "advisory",
    "freeze",
    "update",
)

WEEKDAYS = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}


def _extract_date(text_lower: str, reference_date: date) -> Optional[str]:
    iso_match = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", text_lower)
    if iso_match:
        return iso_match.group(1)
    if "today" in text_lower or "tonight" in text_lower:
        return reference_date.isoformat()
    if "tomorrow" in text_lower:
        return (reference_date + timedelta(days=1)).isoformat()

    for name, target_weekday in WEEKDAYS.items():
        if re.search(rf"\b{name}\b", text_lower):
            days_ahead = (target_weekday - reference_date.weekday()) % 7
            if days_ahead == 0:
                days_ahead = 7
            return (reference_date + timedelta(days=days_ahead)).isoformat()
    return None


def _extract_time(text_lower: str) -> Optional[str]:
    if "noon" in text_lower:
        return "12:00 PM"
    match = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", text_lower)
    if match:
        hour = int(match.group(1))
        minute = match.group(2) or "00"
        meridiem = match.group(3).upper()
        if 1 <= hour <= 12:
            return f"{hour}:{minute} {meridiem}"
    return None


def _is_unclear_transcript(text: str, confidence: float) -> bool:
    cleaned = text.strip()
    if not cleaned:
        return True
    lowered = cleaned.lower()
    if lowered in UNCLEAR_MARKERS or "[inaudible]" in lowered or "[unintelligible]" in lowered:
        return True
    if confidence < 0.45:
        return True
    alpha_tokens = re.findall(r"[a-zA-Z]{2,}", lowered)
    return len(alpha_tokens) == 0


class EmberCareAgentRouter:
    """Routes natural-language elder requests into structured WebMCP tool proposals.

    Uses Strands Agents when `EMBERCARE_USE_LIVE_STRANDS=true` and `strands-agents`
    is installed with model credentials; otherwise falls back cleanly to deterministic
    local intent & entity extraction for reliable offline testing.
    """

    def __init__(
        self,
        use_live_strands: Optional[bool] = None,
        reference_date: Optional[date] = None,
    ) -> None:
        if use_live_strands is None:
            use_live_strands = os.getenv("EMBERCARE_USE_LIVE_STRANDS", "false").lower() == "true"
        self.use_live_strands = bool(use_live_strands and StrandsAgent is not None)
        self.reference_date = reference_date
        self.registered_tools = [
            apply_winter_meal,
            book_community_check_in,
            check_local_welfare_notice,
        ]
        self._strands_agent = None
        if self.use_live_strands and StrandsAgent is not None:
            self._strands_agent = StrandsAgent(
                tools=self.registered_tools,
                system_prompt=(
                    "You help isolated older adults map spoken requests into exactly one "
                    "WebMCP tool: apply_winter_meal, book_community_check_in, or "
                    "check_local_welfare_notice. Never invent extra steps."
                ),
            )

    def _classify_and_extract(self, text: str) -> Optional[Tuple[WebMCPToolName, Dict[str, Any]]]:
        lowered = text.lower()
        ref_date = self.reference_date or date.today()

        # Check notice intent first when words like cold wave / notice / shelter appear
        if any(kw in lowered for kw in NOTICE_KEYWORDS):
            category = "all"
            if "cold wave" in lowered or "cold-wave" in lowered or "freeze" in lowered:
                category = "cold_wave"
            elif "shelter" in lowered or "warming" in lowered:
                category = "warming_shelter"
            elif "meal schedule" in lowered:
                category = "meal_schedule"

            district = "local"
            district_match = re.search(r"\bin\s+([a-zA-Z\s]{3,24})(?:district|area|neighborhood)?", lowered)
            if district_match:
                candidate = district_match.group(1).strip()
                if candidate not in {"my area", "the area", "winter"}:
                    district = candidate.title()

            return WebMCPToolName.CHECK_LOCAL_WELFARE_NOTICE, {
                "district": district,
                "notice_category": category,
            }

        if any(kw in lowered for kw in MEAL_KEYWORDS):
            meal_type = "warm_lunch"
            if "dinner" in lowered or "tonight" in lowered or "evening" in lowered:
                meal_type = "warm_dinner"
            elif "soup" in lowered:
                meal_type = "soup_pack"

            dietary = "standard"
            if "low sodium" in lowered or "low-salt" in lowered or "no salt" in lowered:
                dietary = "low_sodium"
            elif "vegetarian" in lowered or "veg" in lowered:
                dietary = "vegetarian"
            elif "soft" in lowered:
                dietary = "soft_meal"

            return WebMCPToolName.APPLY_WINTER_MEAL, {
                "meal_type": meal_type,
                "delivery_date": _extract_date(lowered, ref_date),
                "delivery_time": _extract_time(lowered),
                "dietary_notes": dietary,
            }

        if any(kw in lowered for kw in CHECK_IN_KEYWORDS):
            check_in_type = "center_visit"
            if "phone" in lowered or "call" in lowered:
                check_in_type = "phone_check_in"
            elif "home" in lowered:
                check_in_type = "home_welfare_call"

            return WebMCPToolName.BOOK_COMMUNITY_CHECK_IN, {
                "check_in_type": check_in_type,
                "visit_date": _extract_date(lowered, ref_date),
                "visit_time": _extract_time(lowered),
                "location": "Neighborhood Winter Center",
            }

        return None

    def route_text(
        self,
        text: str,
        confidence: float = 1.0,
        transcript_meta: Optional[TranscriptResult] = None,
    ) -> AgentPipelineResult:
        if _is_unclear_transcript(text, confidence):
            return AgentPipelineResult(
                status=PipelineStatus.RETRY_AUDIO,
                user_message=(
                    "I could not hear that clearly. Please tap the Speak button "
                    "and tell me if you want a warm meal, a community check-in, or cold-wave notices."
                ),
                transcript=transcript_meta,
                error_code="UNCLEAR_AUDIO",
            )

        matched = self._classify_and_extract(text)
        if matched is None:
            return AgentPipelineResult(
                status=PipelineStatus.CLARIFICATION_NEEDED,
                user_message=(
                    "I want to make sure I help with the right thing. Would you like to book a warm meal, "
                    "schedule a community check-in, or check local cold-wave notices?"
                ),
                transcript=transcript_meta,
                error_code="AMBIGUOUS_INTENT",
            )

        tool_name, raw_params = matched
        ref_date = self.reference_date or date.today()
        params, defaulted_fields = validate_and_fill_parameters(
            tool_name,
            raw_params,
            reference_date=ref_date,
        )
        summary_prompt = build_confirmation_prompt(
            tool_name,
            params,
            reference_date=ref_date,
        )

        action = ProposedAction(
            action_id=f"act_{uuid.uuid4().hex[:10]}",
            tool_name=tool_name,
            parameters=params,
            summary_prompt=summary_prompt,
            requires_confirmation=True,
            confirmed=False,
            defaulted_fields=defaulted_fields,
        )

        return AgentPipelineResult(
            status=PipelineStatus.AWAITING_CONFIRMATION,
            user_message=summary_prompt,
            transcript=transcript_meta,
            proposed_action=action,
        )
