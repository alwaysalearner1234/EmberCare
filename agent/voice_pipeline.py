from __future__ import annotations

import json
import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .schemas import (
    AgentPipelineResult,
    ConfirmationOutcome,
    PipelineStatus,
    ProposedAction,
    TranscriptResult,
    WebMCPToolName,
)
from .strands_router import EmberCareAgentRouter

try:
    import boto3  # type: ignore
except ImportError:  # pragma: no cover - optional when running offline mock tests
    boto3 = None


class InMemoryMockStore:
    """Mock backing store mirroring S3, Amazon Transcribe, and DynamoDB tables."""

    def __init__(self) -> None:
        self.s3_objects: Dict[str, bytes] = {}
        self.transcribe_jobs: Dict[str, Dict[str, Any]] = {}
        self.dynamodb_tables: Dict[str, List[Dict[str, Any]]] = {
            "winter_meals": [],
            "community_check_ins": [],
            "welfare_notices": [
                {
                    "notice_id": "notice-2026-12-cw1",
                    "district": "local",
                    "notice_category": "cold_wave",
                    "title": "Cold-Wave Advisory: Overnight Drop Below 2°C",
                    "message": "Warming centers open 8:00 AM–8:00 PM; warm lunch deliveries run daily.",
                },
                {
                    "notice_id": "notice-2026-12-ws1",
                    "district": "local",
                    "notice_category": "warming_shelter",
                    "title": "Neighborhood Winter Center Heated Lounge Open",
                    "message": "Hot tea and blankets available at Main Street Community Hall.",
                },
            ],
        }


class EmberCareVoicePipeline:
    """End-to-end voice capture -> S3 -> Amazon Transcribe -> Strands Agents -> Confirmation Card."""

    def __init__(
        self,
        router: Optional[EmberCareAgentRouter] = None,
        mock_store: Optional[InMemoryMockStore] = None,
        s3_bucket: Optional[str] = None,
        use_live_aws: Optional[bool] = None,
    ) -> None:
        self.router = router or EmberCareAgentRouter()
        self.mock_store = mock_store or InMemoryMockStore()
        self.s3_bucket = s3_bucket or os.getenv("EMBERCARE_AUDIO_BUCKET", "embercare-audio-mock")
        if use_live_aws is None:
            use_live_aws = os.getenv("EMBERCARE_USE_LIVE_AWS", "false").lower() == "true"
        self.use_live_aws = bool(use_live_aws and boto3 is not None)
        self.pending_actions: Dict[str, ProposedAction] = {}

    def upload_audio_to_s3(
        self,
        audio_bytes: bytes,
        filename: str = "request.webm",
        content_type: str = "audio/webm",
    ) -> str:
        object_key = f"voice-requests/{uuid.uuid4().hex[:12]}-{filename}"
        if self.use_live_aws and boto3 is not None:
            s3 = boto3.client("s3")
            s3.put_object(
                Bucket=self.s3_bucket,
                Key=object_key,
                Body=audio_bytes,
                ContentType=content_type,
            )
            return f"s3://{self.s3_bucket}/{object_key}"

        self.mock_store.s3_objects[object_key] = audio_bytes
        return f"s3://{self.s3_bucket}/{object_key}"

    def transcribe_audio(
        self,
        s3_uri: str,
        mock_transcript_hint: Optional[str] = None,
        mock_confidence: float = 0.96,
    ) -> TranscriptResult:
        if self.use_live_aws and boto3 is not None:
            transcribe = boto3.client("transcribe")
            job_name = f"embercare-{uuid.uuid4().hex[:12]}"
            transcribe.start_transcription_job(
                TranscriptionJobName=job_name,
                Media={"MediaFileUri": s3_uri},
                MediaFormat=s3_uri.rsplit(".", 1)[-1],
                LanguageCode="en-US",
            )
            # In live deployments, poll or wait for completion event
            for _ in range(30):
                status_resp = transcribe.get_transcription_job(TranscriptionJobName=job_name)
                job = status_resp["TranscriptionJob"]
                if job["TranscriptionJobStatus"] == "COMPLETED":
                    transcript_uri = job["Transcript"]["TranscriptFileUri"]
                    return TranscriptResult(
                        text=transcript_uri,
                        confidence=0.95,
                        s3_uri=s3_uri,
                        source="amazon_transcribe",
                    )
                if job["TranscriptionJobStatus"] == "FAILED":
                    return TranscriptResult(
                        text="",
                        confidence=0.0,
                        s3_uri=s3_uri,
                        source="amazon_transcribe",
                    )
                time.sleep(1)

        # Mock Transcribe fallback when live AWS isn't configured
        object_key = s3_uri.replace(f"s3://{self.s3_bucket}/", "")
        raw_bytes = self.mock_store.s3_objects.get(object_key, b"")
        if len(raw_bytes) == 0 and mock_transcript_hint is None:
            return TranscriptResult(
                text="",
                confidence=0.0,
                s3_uri=s3_uri,
                source="mock_transcribe",
            )

        transcript_text = (
            mock_transcript_hint
            if mock_transcript_hint is not None
            else raw_bytes.decode("utf-8", errors="ignore").strip()
        )
        self.mock_store.transcribe_jobs[object_key] = {
            "s3_uri": s3_uri,
            "transcript": transcript_text,
            "confidence": mock_confidence,
        }
        return TranscriptResult(
            text=transcript_text,
            confidence=mock_confidence,
            s3_uri=s3_uri,
            source="mock_transcribe",
        )

    def process_voice_bytes(
        self,
        audio_bytes: bytes,
        filename: str = "request.webm",
        mock_transcript_hint: Optional[str] = None,
        mock_confidence: float = 0.96,
    ) -> AgentPipelineResult:
        if len(audio_bytes) == 0 and not mock_transcript_hint:
            return AgentPipelineResult(
                status=PipelineStatus.RETRY_AUDIO,
                user_message="No sound was captured. Please tap the Speak button and try again.",
                error_code="EMPTY_AUDIO",
            )

        s3_uri = self.upload_audio_to_s3(audio_bytes=audio_bytes, filename=filename)
        transcript = self.transcribe_audio(
            s3_uri=s3_uri,
            mock_transcript_hint=mock_transcript_hint,
            mock_confidence=mock_confidence,
        )
        result = self.router.route_text(
            text=transcript.text,
            confidence=transcript.confidence,
            transcript_meta=transcript,
        )
        if result.proposed_action is not None:
            self.pending_actions[result.proposed_action.action_id] = result.proposed_action
        return result

    def process_text_request(self, text: str) -> AgentPipelineResult:
        result = self.router.route_text(text=text, confidence=1.0)
        if result.proposed_action is not None:
            self.pending_actions[result.proposed_action.action_id] = result.proposed_action
        return result

    def confirm_action(self, action_id: str, confirmed: bool) -> ConfirmationOutcome:
        action = self.pending_actions.pop(action_id, None)
        if action is None:
            raise KeyError(f"Pending action '{action_id}' was not found or already resolved.")

        if not confirmed:
            # Cancellation leaves zero partial state in DynamoDB
            return ConfirmationOutcome(
                status=PipelineStatus.CANCELLED,
                action_id=action.action_id,
                tool_name=action.tool_name,
                confirmed=False,
                user_message="Okay, cancelled. Nothing was booked or changed.",
                record=None,
            )

        action.confirmed = True
        now_iso = datetime.now(timezone.utc).isoformat()

        if action.tool_name == WebMCPToolName.APPLY_WINTER_MEAL:
            record = {
                "record_id": f"meal-{uuid.uuid4().hex[:8]}",
                "created_at": now_iso,
                **action.parameters,
            }
            self.mock_store.dynamodb_tables["winter_meals"].append(record)
            msg = (
                f"Confirmed! Your {action.parameters['meal_type'].replace('_', ' ')} "
                f"is booked for {action.parameters['delivery_date']} at {action.parameters['delivery_time']}."
            )
            return ConfirmationOutcome(
                status=PipelineStatus.EXECUTED,
                action_id=action.action_id,
                tool_name=action.tool_name,
                confirmed=True,
                user_message=msg,
                record=record,
            )

        if action.tool_name == WebMCPToolName.BOOK_COMMUNITY_CHECK_IN:
            record = {
                "record_id": f"checkin-{uuid.uuid4().hex[:8]}",
                "created_at": now_iso,
                **action.parameters,
            }
            self.mock_store.dynamodb_tables["community_check_ins"].append(record)
            msg = (
                f"Confirmed! Your community check-in is scheduled for "
                f"{action.parameters['visit_date']} at {action.parameters['visit_time']}."
            )
            return ConfirmationOutcome(
                status=PipelineStatus.EXECUTED,
                action_id=action.action_id,
                tool_name=action.tool_name,
                confirmed=True,
                user_message=msg,
                record=record,
            )

        category = action.parameters.get("notice_category", "all")
        notices = [
            n
            for n in self.mock_store.dynamodb_tables["welfare_notices"]
            if category == "all" or n["notice_category"] == category
        ]
        summary_lines = "; ".join(f"{n['title']}: {n['message']}" for n in notices) or (
            "No active cold-wave alerts in your area right now."
        )
        return ConfirmationOutcome(
            status=PipelineStatus.EXECUTED,
            action_id=action.action_id,
            tool_name=action.tool_name,
            confirmed=True,
            user_message=summary_lines,
            record={"notices": notices, "count": len(notices)},
        )


if __name__ == "__main__":  # pragma: no cover
    pipeline = EmberCareVoicePipeline()
    sample = pipeline.process_text_request("Book me a warm lunch for tomorrow")
    print(json.dumps(sample.to_dict(), indent=2))
