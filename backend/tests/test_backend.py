from __future__ import annotations

import base64
import json
import unittest

from backend.src.db import EmberCareDynamoRepository
from backend.src.handlers import (
    health_handler,
    mock_propose_handler,
    voice_propose_handler,
    webmcp_execute_handler,
)
from backend.src.logger import log_event
from backend.src.reminder_handler import WinterReminderService, scheduled_reminder_handler


class TestEmberCareBackend(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = EmberCareDynamoRepository(use_live_aws=False)

    def test_issue2_mock_propose_returns_contract_json(self) -> None:
        resp = mock_propose_handler({"body": json.dumps({"text": "Book me a warm lunch for tomorrow"})})
        self.assertEqual(resp["statusCode"], 200)
        data = json.loads(resp["body"])
        self.assertTrue(data["mock"])
        self.assertEqual(data["status"], "awaiting_confirmation")
        self.assertEqual(data["proposed_action"]["tool_name"], "apply_winter_meal")

    def test_issue6_confirmation_required_blocks_unconfirmed_writes(self) -> None:
        resp = webmcp_execute_handler(
            {
                "body": json.dumps({
                    "tool_name": "apply_winter_meal",
                    "confirmed": False,
                    "parameters": {
                        "meal_type": "warm_lunch",
                        "delivery_date": "2026-12-18",
                        "delivery_time": "12:00 PM",
                    },
                })
            },
            repo=self.repo,
        )
        self.assertEqual(resp["statusCode"], 400)
        self.assertEqual(len(self.repo.memory_tables["meals"]), 0)

    def test_issue6_confirmed_meal_and_checkin_write_to_dynamodb(self) -> None:
        meal_resp = webmcp_execute_handler(
            {
                "body": json.dumps({
                    "tool_name": "apply_winter_meal",
                    "confirmed": True,
                    "parameters": {
                        "meal_type": "warm_lunch",
                        "delivery_date": "2026-12-18",
                        "delivery_time": "12:00 PM",
                    },
                })
            },
            repo=self.repo,
        )
        self.assertEqual(meal_resp["statusCode"], 200)
        self.assertEqual(len(self.repo.memory_tables["meals"]), 1)

        checkin_resp = webmcp_execute_handler(
            {
                "body": json.dumps({
                    "tool_name": "book_community_check_in",
                    "confirmed": True,
                    "parameters": {
                        "check_in_type": "center_visit",
                        "visit_date": "2026-12-19",
                        "visit_time": "10:00 AM",
                    },
                })
            },
            repo=self.repo,
        )
        self.assertEqual(checkin_resp["statusCode"], 200)
        self.assertEqual(len(self.repo.memory_tables["check_ins"]), 1)

    def test_issue6_welfare_notice_reads_seeded_notices(self) -> None:
        resp = webmcp_execute_handler(
            {
                "body": json.dumps({
                    "tool_name": "check_local_welfare_notice",
                    "confirmed": True,
                    "parameters": {"district": "local", "notice_category": "cold_wave"},
                })
            },
            repo=self.repo,
        )
        self.assertEqual(resp["statusCode"], 200)
        data = json.loads(resp["body"])
        self.assertEqual(len(data["notices"]), 1)
        self.assertIn("Cold-Wave", data["notices"][0]["title"])

    def test_issue12_malformed_inputs_never_return_5xx_and_log_structured(self) -> None:
        self.assertEqual(health_handler({})["statusCode"], 200)
        bad_json = webmcp_execute_handler({"body": "{not-valid-json"}, repo=self.repo)
        self.assertEqual(bad_json["statusCode"], 400)

        bad_b64 = voice_propose_handler({"body": json.dumps({"audio_base64": "!!!"})})
        self.assertEqual(bad_b64["statusCode"], 400)

        unknown_tool = webmcp_execute_handler(
            {"body": json.dumps({"tool_name": "invalid_tool", "confirmed": True, "parameters": {}})},
            repo=self.repo,
        )
        self.assertEqual(unknown_tool["statusCode"], 400)

        valid_b64 = base64.b64encode(b"audio-bytes").decode("ascii")
        voice_resp = voice_propose_handler(
            {"body": json.dumps({"audio_base64": valid_b64, "mock_transcript_hint": "Check cold-wave notices"})}
        )
        self.assertEqual(voice_resp["statusCode"], 200)

        trace = log_event("test_event", "req-123", 200, 4.5, {"ok": True})
        self.assertEqual(trace["service"], "embercare-api")
        self.assertEqual(trace["request_id"], "req-123")

    def test_issue13_p1_eventbridge_sns_winter_reminder(self) -> None:
        svc = WinterReminderService(use_live_aws=False)
        res = scheduled_reminder_handler(
            {"recipient_label": "Elder & Caregiver", "temperature_c": 1.0},
            service=svc,
        )
        self.assertEqual(res["statusCode"], 200)
        self.assertEqual(res["result"]["status"], "sent_mock_sns")
        self.assertEqual(len(svc.sent_notifications), 1)
        self.assertIn("1.0°C", svc.sent_notifications[0]["message"])


if __name__ == "__main__":
    unittest.main()
