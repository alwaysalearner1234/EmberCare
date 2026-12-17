from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

try:
    import boto3  # type: ignore
except ImportError:  # pragma: no cover
    boto3 = None


SEEDED_NOTICES: List[Dict[str, Any]] = [
    {
        "notice_id": "notice-cold-wave-01",
        "district": "local",
        "notice_category": "cold_wave",
        "title": "Cold-Wave Advisory: Overnight Drop Below 2°C",
        "message": "Stay indoors overnight. Hot meal deliveries run daily at 12:00 PM and 6:00 PM.",
    },
    {
        "notice_id": "notice-warming-02",
        "district": "local",
        "notice_category": "warming_shelter",
        "title": "Neighborhood Winter Center Open 8:00 AM–8:00 PM",
        "message": "Heated lounge, warm tea, and community volunteer check-ins at Main Hall.",
    },
    {
        "notice_id": "notice-meal-03",
        "district": "local",
        "notice_category": "meal_schedule",
        "title": "Winter Warm Lunch & Soup Pack Schedule",
        "message": "Confirm lunch orders before 10:30 AM for same-day or next-day noon delivery.",
    },
]


class EmberCareDynamoRepository:
    """DynamoDB repository supporting live AWS / LocalStack or deterministic in-memory fallback."""

    def __init__(
        self,
        use_live_aws: Optional[bool] = None,
        endpoint_url: Optional[str] = None,
    ) -> None:
        if use_live_aws is None:
            use_live_aws = os.getenv("EMBERCARE_USE_LIVE_AWS", "false").lower() == "true"
        self.endpoint_url = endpoint_url or os.getenv("LOCALSTACK_ENDPOINT")
        self.use_live_aws = bool((use_live_aws or self.endpoint_url) and boto3 is not None)
        self.meals_table_name = os.getenv("MEALS_TABLE", "EmberCareMeals")
        self.checkins_table_name = os.getenv("CHECKINS_TABLE", "EmberCareCheckIns")
        self.notices_table_name = os.getenv("NOTICES_TABLE", "EmberCareNotices")

        self.memory_tables: Dict[str, List[Dict[str, Any]]] = {
            "meals": [],
            "check_ins": [],
            "notices": [dict(n) for n in SEEDED_NOTICES],
        }

        self._dynamodb = None
        if self.use_live_aws and boto3 is not None:
            kwargs: Dict[str, Any] = {}
            if self.endpoint_url:
                kwargs["endpoint_url"] = self.endpoint_url
            self._dynamodb = boto3.resource("dynamodb", **kwargs)

    def put_meal_booking(self, params: Dict[str, Any]) -> Dict[str, Any]:
        record = {
            "record_id": f"meal-{uuid.uuid4().hex[:10]}",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "meal_type": params["meal_type"],
            "delivery_date": params["delivery_date"],
            "delivery_time": params["delivery_time"],
            "dietary_notes": params.get("dietary_notes", "standard"),
            "status": "CONFIRMED",
        }
        if self._dynamodb is not None:
            self._dynamodb.Table(self.meals_table_name).put_item(Item=record)
        else:
            self.memory_tables["meals"].append(record)
        return record

    def put_community_check_in(self, params: Dict[str, Any]) -> Dict[str, Any]:
        record = {
            "record_id": f"checkin-{uuid.uuid4().hex[:10]}",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "check_in_type": params["check_in_type"],
            "visit_date": params["visit_date"],
            "visit_time": params["visit_time"],
            "location": params.get("location", "Neighborhood Winter Center"),
            "status": "CONFIRMED",
        }
        if self._dynamodb is not None:
            self._dynamodb.Table(self.checkins_table_name).put_item(Item=record)
        else:
            self.memory_tables["check_ins"].append(record)
        return record

    def query_welfare_notices(
        self,
        district: str = "local",
        notice_category: str = "all",
    ) -> List[Dict[str, Any]]:
        if self._dynamodb is not None:
            items = self._dynamodb.Table(self.notices_table_name).scan().get("Items", [])
        else:
            items = list(self.memory_tables["notices"])

        filtered = []
        for item in items:
            cat_ok = notice_category == "all" or item.get("notice_category") == notice_category
            dist_ok = district.lower() == "local" or item.get("district", "local").lower() in {"local", district.lower()}
            if cat_ok and dist_ok:
                filtered.append(item)
        return filtered

    def seed_notices(self) -> int:
        if self._dynamodb is not None:
            table = self._dynamodb.Table(self.notices_table_name)
            for item in SEEDED_NOTICES:
                table.put_item(Item=item)
            return len(SEEDED_NOTICES)
        self.memory_tables["notices"] = [dict(n) for n in SEEDED_NOTICES]
        return len(self.memory_tables["notices"])
