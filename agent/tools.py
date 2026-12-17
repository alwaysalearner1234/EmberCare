from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from .schemas import WebMCPToolName

try:
    from strands import tool as strands_tool  # type: ignore
except ImportError:  # pragma: no cover - optional in offline/mock environments
    def strands_tool(fn: Callable[..., Any]) -> Callable[..., Any]:
        return fn


CONTRACTS_PATH = Path(__file__).resolve().parent.parent / "contracts" / "webmcp_schemas.json"


def load_webmcp_contracts() -> Dict[str, Any]:
    if CONTRACTS_PATH.exists():
        with CONTRACTS_PATH.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    return {
        "version": "1.0.0",
        "tools": {
            WebMCPToolName.APPLY_WINTER_MEAL.value: {
                "required": ["meal_type", "delivery_date", "delivery_time"]
            },
            WebMCPToolName.BOOK_COMMUNITY_CHECK_IN.value: {
                "required": ["check_in_type", "visit_date", "visit_time"]
            },
            WebMCPToolName.CHECK_LOCAL_WELFARE_NOTICE.value: {
                "required": ["district", "notice_category"]
            },
        },
    }


def default_tomorrow_iso(today: Optional[date] = None) -> str:
    ref = today or date.today()
    return (ref + timedelta(days=1)).isoformat()


@strands_tool
def apply_winter_meal(
    meal_type: str = "warm_lunch",
    delivery_date: Optional[str] = None,
    delivery_time: str = "12:00 PM",
    dietary_notes: str = "standard",
) -> Dict[str, Any]:
    """Propose or execute a warm meal delivery request for an isolated older adult."""
    resolved_date = delivery_date or default_tomorrow_iso()
    return {
        "tool": WebMCPToolName.APPLY_WINTER_MEAL.value,
        "meal_type": meal_type,
        "delivery_date": resolved_date,
        "delivery_time": delivery_time,
        "dietary_notes": dietary_notes,
    }


@strands_tool
def book_community_check_in(
    check_in_type: str = "center_visit",
    visit_date: Optional[str] = None,
    visit_time: str = "10:00 AM",
    location: str = "Neighborhood Winter Center",
) -> Dict[str, Any]:
    """Propose or execute a neighborhood community center visit or welfare check-in."""
    resolved_date = visit_date or default_tomorrow_iso()
    return {
        "tool": WebMCPToolName.BOOK_COMMUNITY_CHECK_IN.value,
        "check_in_type": check_in_type,
        "visit_date": resolved_date,
        "visit_time": visit_time,
        "location": location,
    }


@strands_tool
def check_local_welfare_notice(
    district: str = "local",
    notice_category: str = "all",
) -> Dict[str, Any]:
    """Retrieve active local winter welfare and cold-wave advisories."""
    return {
        "tool": WebMCPToolName.CHECK_LOCAL_WELFARE_NOTICE.value,
        "district": district,
        "notice_category": notice_category,
    }


WEBMCP_TOOL_REGISTRY: Dict[str, Dict[str, Any]] = {
    WebMCPToolName.APPLY_WINTER_MEAL.value: {
        "handler": apply_winter_meal,
        "required_fields": ["meal_type", "delivery_date", "delivery_time"],
        "defaults": {
            "meal_type": "warm_lunch",
            "delivery_time": "12:00 PM",
            "dietary_notes": "standard",
        },
    },
    WebMCPToolName.BOOK_COMMUNITY_CHECK_IN.value: {
        "handler": book_community_check_in,
        "required_fields": ["check_in_type", "visit_date", "visit_time"],
        "defaults": {
            "check_in_type": "center_visit",
            "visit_time": "10:00 AM",
            "location": "Neighborhood Winter Center",
        },
    },
    WebMCPToolName.CHECK_LOCAL_WELFARE_NOTICE.value: {
        "handler": check_local_welfare_notice,
        "required_fields": ["district", "notice_category"],
        "defaults": {
            "district": "local",
            "notice_category": "all",
        },
    },
}


def validate_and_fill_parameters(
    tool_name: WebMCPToolName,
    raw_params: Dict[str, Any],
    reference_date: Optional[date] = None,
) -> Tuple[Dict[str, Any], List[str]]:
    """Validate tool parameters and apply elder-friendly defaults for missing fields."""
    defaulted: List[str] = []
    tomorrow = default_tomorrow_iso(reference_date)

    if tool_name == WebMCPToolName.APPLY_WINTER_MEAL:
        meal_type = raw_params.get("meal_type")
        if not meal_type:
            meal_type = "warm_lunch"
            defaulted.append("meal_type")

        delivery_date = raw_params.get("delivery_date")
        if not delivery_date:
            delivery_date = tomorrow
            defaulted.append("delivery_date")

        delivery_time = raw_params.get("delivery_time")
        if not delivery_time:
            delivery_time = "6:00 PM" if meal_type == "warm_dinner" else "12:00 PM"
            defaulted.append("delivery_time")

        dietary_notes = raw_params.get("dietary_notes") or "standard"
        return {
            "meal_type": meal_type,
            "delivery_date": delivery_date,
            "delivery_time": delivery_time,
            "dietary_notes": dietary_notes,
        }, defaulted

    if tool_name == WebMCPToolName.BOOK_COMMUNITY_CHECK_IN:
        check_in_type = raw_params.get("check_in_type")
        if not check_in_type:
            check_in_type = "center_visit"
            defaulted.append("check_in_type")

        visit_date = raw_params.get("visit_date")
        if not visit_date:
            visit_date = tomorrow
            defaulted.append("visit_date")

        visit_time = raw_params.get("visit_time")
        if not visit_time:
            visit_time = "10:00 AM"
            defaulted.append("visit_time")

        location = raw_params.get("location") or "Neighborhood Winter Center"
        return {
            "check_in_type": check_in_type,
            "visit_date": visit_date,
            "visit_time": visit_time,
            "location": location,
        }, defaulted

    district = raw_params.get("district")
    if not district:
        district = "local"
        defaulted.append("district")

    notice_category = raw_params.get("notice_category")
    if not notice_category:
        notice_category = "all"
        defaulted.append("notice_category")

    return {
        "district": district,
        "notice_category": notice_category,
    }, defaulted


def build_confirmation_prompt(
    tool_name: WebMCPToolName,
    params: Dict[str, Any],
    reference_date: Optional[date] = None,
) -> str:
    """Create a large-font, plain-language Yes/Cancel confirmation prompt."""
    today = reference_date or date.today()
    tomorrow = (today + timedelta(days=1)).isoformat()
    today_iso = today.isoformat()

    def friendly_day(iso_day: str) -> str:
        if iso_day == today_iso:
            return "today"
        if iso_day == tomorrow:
            return "tomorrow"
        return f"on {iso_day}"

    if tool_name == WebMCPToolName.APPLY_WINTER_MEAL:
        meal_label = {
            "warm_lunch": "warm lunch",
            "warm_dinner": "warm dinner",
            "soup_pack": "warm soup pack",
        }.get(params.get("meal_type", "warm_lunch"), "warm meal")
        day_phrase = friendly_day(params["delivery_date"])
        return f"Confirm booking {meal_label} for {day_phrase} at {params['delivery_time']}?"

    if tool_name == WebMCPToolName.BOOK_COMMUNITY_CHECK_IN:
        kind_label = {
            "center_visit": "a neighborhood center visit",
            "home_welfare_call": "a home welfare check-in",
            "phone_check_in": "a friendly phone check-in",
        }.get(params.get("check_in_type", "center_visit"), "a community check-in")
        day_phrase = friendly_day(params["visit_date"])
        return f"Confirm scheduling {kind_label} {day_phrase} at {params['visit_time']}?"

    category_label = {
        "all": "winter welfare and cold-wave notices",
        "cold_wave": "cold-wave alerts",
        "warming_shelter": "warming shelter updates",
        "meal_schedule": "winter meal schedule updates",
    }.get(params.get("notice_category", "all"), "winter welfare notices")
    return f"Confirm checking {category_label} for your {params.get('district', 'local')} area?"
