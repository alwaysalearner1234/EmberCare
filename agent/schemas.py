from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class WebMCPToolName(str, Enum):
    APPLY_WINTER_MEAL = "apply_winter_meal"
    BOOK_COMMUNITY_CHECK_IN = "book_community_check_in"
    CHECK_LOCAL_WELFARE_NOTICE = "check_local_welfare_notice"


class PipelineStatus(str, Enum):
    AWAITING_CONFIRMATION = "awaiting_confirmation"
    CLARIFICATION_NEEDED = "clarification_needed"
    RETRY_AUDIO = "retry_audio"
    EXECUTED = "executed"
    CANCELLED = "cancelled"


@dataclass
class TranscriptResult:
    text: str
    confidence: float
    s3_uri: str
    source: str = "mock_transcribe"


@dataclass
class ProposedAction:
    action_id: str
    tool_name: WebMCPToolName
    parameters: Dict[str, Any]
    summary_prompt: str
    requires_confirmation: bool = True
    confirmed: bool = False
    defaulted_fields: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["tool_name"] = self.tool_name.value
        return data


@dataclass
class AgentPipelineResult:
    status: PipelineStatus
    user_message: str
    transcript: Optional[TranscriptResult] = None
    proposed_action: Optional[ProposedAction] = None
    error_code: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status.value,
            "user_message": self.user_message,
            "transcript": asdict(self.transcript) if self.transcript else None,
            "proposed_action": self.proposed_action.to_dict() if self.proposed_action else None,
            "error_code": self.error_code,
        }


@dataclass
class ConfirmationOutcome:
    status: PipelineStatus
    action_id: str
    tool_name: WebMCPToolName
    confirmed: bool
    user_message: str
    record: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status.value,
            "action_id": self.action_id,
            "tool_name": self.tool_name.value,
            "confirmed": self.confirmed,
            "user_message": self.user_message,
            "record": self.record,
        }
