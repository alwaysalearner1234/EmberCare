from __future__ import annotations

import unittest
from datetime import date

from agent.schemas import PipelineStatus, WebMCPToolName
from agent.strands_router import EmberCareAgentRouter
from agent.tools import WEBMCP_TOOL_REGISTRY, load_webmcp_contracts
from agent.voice_pipeline import EmberCareVoicePipeline, InMemoryMockStore


class TestEmberCareAgentAndVoice(unittest.TestCase):
    def setUp(self) -> None:
        self.ref_date = date(2026, 12, 17)
        self.store = InMemoryMockStore()
        self.router = EmberCareAgentRouter(use_live_strands=False, reference_date=self.ref_date)
        self.pipeline = EmberCareVoicePipeline(
            router=self.router,
            mock_store=self.store,
            use_live_aws=False,
        )

    # ------------------------------------------------------------------
    # Issue #4: Strands Agents setup & Text-to-WebMCP Tool Routing
    # ------------------------------------------------------------------
    def test_issue4_all_three_webmcp_tools_registered_with_contracts(self) -> None:
        contracts = load_webmcp_contracts()
        expected = {
            WebMCPToolName.APPLY_WINTER_MEAL.value,
            WebMCPToolName.BOOK_COMMUNITY_CHECK_IN.value,
            WebMCPToolName.CHECK_LOCAL_WELFARE_NOTICE.value,
        }
        self.assertEqual(set(WEBMCP_TOOL_REGISTRY.keys()), expected)
        self.assertEqual(set(contracts["tools"].keys()), expected)
        self.assertEqual(len(self.router.registered_tools), 3)

    def test_issue4_text_routing_meal_booking(self) -> None:
        res = self.pipeline.process_text_request("Book me a warm lunch for tomorrow at 12:00 PM")
        self.assertEqual(res.status, PipelineStatus.AWAITING_CONFIRMATION)
        self.assertIsNotNone(res.proposed_action)
        assert res.proposed_action is not None
        self.assertEqual(res.proposed_action.tool_name, WebMCPToolName.APPLY_WINTER_MEAL)
        self.assertEqual(res.proposed_action.parameters["meal_type"], "warm_lunch")
        self.assertEqual(res.proposed_action.parameters["delivery_date"], "2026-12-18")
        self.assertEqual(res.proposed_action.parameters["delivery_time"], "12:00 PM")
        self.assertIn("Confirm booking warm lunch for tomorrow at 12:00 PM?", res.user_message)

    def test_issue4_text_routing_community_checkin(self) -> None:
        res = self.pipeline.process_text_request("Schedule a community center visit on Friday at 10:30 AM")
        self.assertEqual(res.status, PipelineStatus.AWAITING_CONFIRMATION)
        assert res.proposed_action is not None
        self.assertEqual(res.proposed_action.tool_name, WebMCPToolName.BOOK_COMMUNITY_CHECK_IN)
        self.assertEqual(res.proposed_action.parameters["check_in_type"], "center_visit")
        self.assertEqual(res.proposed_action.parameters["visit_date"], "2026-12-18")
        self.assertEqual(res.proposed_action.parameters["visit_time"], "10:30 AM")

    def test_issue4_text_routing_welfare_notice(self) -> None:
        res = self.pipeline.process_text_request("Check local cold-wave notices")
        self.assertEqual(res.status, PipelineStatus.AWAITING_CONFIRMATION)
        assert res.proposed_action is not None
        self.assertEqual(res.proposed_action.tool_name, WebMCPToolName.CHECK_LOCAL_WELFARE_NOTICE)
        self.assertEqual(res.proposed_action.parameters["notice_category"], "cold_wave")

    # ------------------------------------------------------------------
    # Issue #7: Amazon S3 Audio Upload + Amazon Transcribe -> Confirmation
    # ------------------------------------------------------------------
    def test_issue7_voice_s3_transcribe_to_confirmation_and_yes_execution(self) -> None:
        audio_payload = b"FAKE_WEBM_AUDIO_BYTES_WARM_DINNER"
        res = self.pipeline.process_voice_bytes(
            audio_bytes=audio_payload,
            filename="elder-meal.webm",
            mock_transcript_hint="Please send me a warm dinner today at 6 pm",
        )
        self.assertEqual(res.status, PipelineStatus.AWAITING_CONFIRMATION)
        self.assertIsNotNone(res.transcript)
        assert res.transcript is not None
        self.assertTrue(res.transcript.s3_uri.startswith("s3://embercare-audio-mock/voice-requests/"))
        self.assertEqual(len(self.store.s3_objects), 1)
        self.assertEqual(len(self.store.transcribe_jobs), 1)

        # Before Yes confirmation, DynamoDB meals table must still be empty
        self.assertEqual(len(self.store.dynamodb_tables["winter_meals"]), 0)

        assert res.proposed_action is not None
        outcome = self.pipeline.confirm_action(res.proposed_action.action_id, confirmed=True)
        self.assertEqual(outcome.status, PipelineStatus.EXECUTED)
        self.assertTrue(outcome.confirmed)
        self.assertEqual(len(self.store.dynamodb_tables["winter_meals"]), 1)
        saved = self.store.dynamodb_tables["winter_meals"][0]
        self.assertEqual(saved["meal_type"], "warm_dinner")
        self.assertEqual(saved["delivery_date"], "2026-12-17")
        self.assertEqual(saved["delivery_time"], "6:00 PM")

    # ------------------------------------------------------------------
    # Issue #11: Unclear Audio, Missing Params, Ambiguity & Cancellations
    # ------------------------------------------------------------------
    def test_issue11_empty_audio_triggers_gentle_retry(self) -> None:
        res = self.pipeline.process_voice_bytes(audio_bytes=b"")
        self.assertEqual(res.status, PipelineStatus.RETRY_AUDIO)
        self.assertEqual(res.error_code, "EMPTY_AUDIO")
        self.assertIsNone(res.proposed_action)
        self.assertIn("Speak button", res.user_message)

    def test_issue11_unintelligible_or_low_confidence_transcript_retries(self) -> None:
        res = self.pipeline.process_voice_bytes(
            audio_bytes=b"noisy-bytes",
            mock_transcript_hint="[inaudible]",
            mock_confidence=0.25,
        )
        self.assertEqual(res.status, PipelineStatus.RETRY_AUDIO)
        self.assertEqual(res.error_code, "UNCLEAR_AUDIO")
        self.assertIsNone(res.proposed_action)

    def test_issue11_missing_date_and_time_apply_sensible_defaults(self) -> None:
        res = self.pipeline.process_text_request("I need a warm meal")
        self.assertEqual(res.status, PipelineStatus.AWAITING_CONFIRMATION)
        assert res.proposed_action is not None
        self.assertEqual(res.proposed_action.tool_name, WebMCPToolName.APPLY_WINTER_MEAL)
        self.assertEqual(res.proposed_action.parameters["delivery_date"], "2026-12-18")
        self.assertEqual(res.proposed_action.parameters["delivery_time"], "12:00 PM")
        self.assertIn("delivery_date", res.proposed_action.defaulted_fields)
        self.assertIn("delivery_time", res.proposed_action.defaulted_fields)

    def test_issue11_ambiguous_request_asks_simple_clarification(self) -> None:
        res = self.pipeline.process_text_request("Hello, can you help me?")
        self.assertEqual(res.status, PipelineStatus.CLARIFICATION_NEEDED)
        self.assertEqual(res.error_code, "AMBIGUOUS_INTENT")
        self.assertIsNone(res.proposed_action)

    def test_issue11_cancelled_confirmation_leaves_zero_dynamodb_state(self) -> None:
        res = self.pipeline.process_text_request("Book a phone check-in for tomorrow")
        self.assertEqual(res.status, PipelineStatus.AWAITING_CONFIRMATION)
        assert res.proposed_action is not None

        outcome = self.pipeline.confirm_action(res.proposed_action.action_id, confirmed=False)
        self.assertEqual(outcome.status, PipelineStatus.CANCELLED)
        self.assertFalse(outcome.confirmed)
        self.assertIsNone(outcome.record)
        self.assertEqual(len(self.store.dynamodb_tables["community_check_ins"]), 0)
        self.assertEqual(len(self.store.dynamodb_tables["winter_meals"]), 0)

        # Re-confirming an already cancelled action should raise KeyError cleanly
        with self.assertRaises(KeyError):
            self.pipeline.confirm_action(res.proposed_action.action_id, confirmed=True)

    def test_issue7_welfare_notice_confirmation_returns_seeded_notices(self) -> None:
        res = self.pipeline.process_text_request("Read active cold-wave notices")
        self.assertEqual(res.status, PipelineStatus.AWAITING_CONFIRMATION)
        assert res.proposed_action is not None

        outcome = self.pipeline.confirm_action(res.proposed_action.action_id, confirmed=True)
        self.assertEqual(outcome.status, PipelineStatus.EXECUTED)
        self.assertIsNotNone(outcome.record)
        assert outcome.record is not None
        self.assertEqual(outcome.record["count"], 1)
        self.assertIn("Cold-Wave Advisory", outcome.user_message)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
