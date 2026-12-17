from __future__ import annotations

import base64
import json
import unittest

from backend.src.db import EmberCareDynamoRepository
from backend.src.handlers import voice_propose_handler, webmcp_execute_handler


class TestEndToEndVerticalSlice(unittest.TestCase):
    """Issue #9: Verifies Spoken Request -> S3/Transcribe -> Strands -> Confirmation Card -> Yes/Cancel -> DynamoDB."""

    def test_e2e_voice_to_yes_persists_record(self) -> None:
        db = EmberCareDynamoRepository(use_live_aws=False)
        audio_b64 = base64.b64encode(b"mock-webm-audio").decode("ascii")

        propose_resp = voice_propose_handler({
            "body": json.dumps({
                "audio_base64": audio_b64,
                "filename": "e2e-meal.webm",
                "mock_transcript_hint": "Book me a warm lunch for tomorrow at 12:00 PM",
            })
        })
        self.assertEqual(propose_resp["statusCode"], 200)
        proposed = json.loads(propose_resp["body"])
        self.assertEqual(proposed["status"], "awaiting_confirmation")
        action = proposed["proposed_action"]
        self.assertFalse(action["confirmed"])
        self.assertEqual(len(db.memory_tables["meals"]), 0)

        execute_resp = webmcp_execute_handler(
            {
                "body": json.dumps({
                    "tool_name": action["tool_name"],
                    "parameters": action["parameters"],
                    "confirmed": True,
                })
            },
            repo=db,
        )
        self.assertEqual(execute_resp["statusCode"], 200)
        exec_body = json.loads(execute_resp["body"])
        self.assertTrue(exec_body["executed"])
        self.assertEqual(len(db.memory_tables["meals"]), 1)

    def test_e2e_cancel_leaves_zero_records(self) -> None:
        db = EmberCareDynamoRepository(use_live_aws=False)
        unconfirmed_resp = webmcp_execute_handler(
            {
                "body": json.dumps({
                    "tool_name": "book_community_check_in",
                    "parameters": {
                        "check_in_type": "center_visit",
                        "visit_date": "2026-12-18",
                        "visit_time": "10:00 AM",
                    },
                    "confirmed": False,
                })
            },
            repo=db,
        )
        self.assertEqual(unconfirmed_resp["statusCode"], 400)
        self.assertEqual(len(db.memory_tables["check_ins"]), 0)


if __name__ == "__main__":
    unittest.main()
