from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

try:
    import boto3  # type: ignore
except ImportError:  # pragma: no cover
    boto3 = None


class WinterReminderService:
    """P1-Stretch: EventBridge-triggered winter check-in reminders sent via Amazon SNS."""

    def __init__(
        self,
        topic_arn: Optional[str] = None,
        use_live_aws: Optional[bool] = None,
    ) -> None:
        self.topic_arn = topic_arn or os.getenv("REMINDER_TOPIC_ARN", "arn:aws:sns:us-east-1:000000000000:embercare-winter-checkins")
        if use_live_aws is None:
            use_live_aws = os.getenv("EMBERCARE_USE_LIVE_AWS", "false").lower() == "true"
        self.use_live_aws = bool(use_live_aws and boto3 is not None)
        self.sent_notifications: List[Dict[str, str]] = []

    def send_reminder(self, recipient_label: str, temperature_c: float) -> Dict[str, Any]:
        advisory = (
            f"EmberCare Winter Check-In ({recipient_label}): Forecast {temperature_c:.1f}°C. "
            "Tap Speak Request in EmberCare if you would like a warm meal or community visit today."
        )
        if self.use_live_aws and boto3 is not None:
            sns = boto3.client("sns")
            resp = sns.publish(
                TopicArn=self.topic_arn,
                Subject="EmberCare Daily Winter Check-In",
                Message=advisory,
            )
            return {"status": "sent_sns", "message_id": resp.get("MessageId"), "message": advisory}

        entry = {
            "topic_arn": self.topic_arn,
            "recipient": recipient_label,
            "message": advisory,
            "sent_at": datetime.now(timezone.utc).isoformat(),
        }
        self.sent_notifications.append(entry)
        return {"status": "sent_mock_sns", "message": advisory, "entry": entry}


def scheduled_reminder_handler(
    event: Dict[str, Any],
    context: Any = None,
    service: Optional[WinterReminderService] = None,
) -> Dict[str, Any]:
    svc = service or WinterReminderService()
    recipient = str(event.get("recipient_label") or "Caregiver & Elder Contact")
    temp_c = float(event.get("temperature_c", 1.5))
    result = svc.send_reminder(recipient_label=recipient, temperature_c=temp_c)
    return {"statusCode": 200, "result": result}
