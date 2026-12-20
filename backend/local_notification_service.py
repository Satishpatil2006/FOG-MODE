"""Local notification outbox used when AWS SNS is unavailable.

Notifications are persisted as JSON Lines under:
data/local_notifications.jsonl

This is a local simulation. It does not send actual email,
SMS, or push notifications.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import threading
import uuid
from typing import Any


class LocalNotificationService:
    """Manage locally stored passenger notification records."""

    def __init__(
        self,
        outbox_path: str | Path | None = None,
    ) -> None:
        project_root = Path(__file__).resolve().parent.parent

        self.outbox_path = (
            Path(outbox_path)
            if outbox_path
            else project_root
            / "data"
            / "local_notifications.jsonl"
        )

        self.outbox_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self._lock = threading.Lock()

    def publish_alert(
        self,
        journey: dict[str, Any],
        alert_result: dict[str, Any],
    ) -> dict[str, Any]:
        """Persist an alert notification in the local outbox."""

        notification = alert_result.get("notification")

        if not notification:
            return {
                "status": "NOT_REQUIRED",
                "channel": "LOCAL_OUTBOX",
                "message_id": None,
            }

        journey_id = str(
            journey.get("id")
            or journey.get("journey_id")
            or "unknown"
        )

        # alert_service.py returns alert_state, not current_state.
        current_state = (
            alert_result.get("alert_state")
            or alert_result.get("current_state")
            or alert_result.get("risk")
            or "UNKNOWN"
        )

        message_id = f"local-{uuid.uuid4().hex}"

        first_train_name = journey.get(
            "first_train_name",
            "First train",
        )

        connecting_train_name = journey.get(
            "connecting_train_name",
            "Connecting train",
        )

        message = (
            f"FOG MODE {notification}: "
            f"journey {journey_id}; "
            f"risk state {current_state}. "
            "Train information is simulated; "
            "verify with official railway sources."
        )

        record = {
            "message_id": message_id,
            "created_at": datetime.now(
                timezone.utc
            ).isoformat(),

            "channel": "LOCAL_OUTBOX",
            "delivery_status": "SIMULATED",

            "notification": str(notification),
            "journey_id": journey_id,

            "first_train_name": first_train_name,
            "connecting_train_name": connecting_train_name,

            "current_state": current_state,

            "message": message,
        }

        # Thread-safe append operation.
        with self._lock:
            with self.outbox_path.open(
                "a",
                encoding="utf-8",
            ) as handle:

                handle.write(
                    json.dumps(
                        record,
                        ensure_ascii=False,
                    )
                    + "\n"
                )

        return {
            "status": "SIMULATED",
            "channel": "LOCAL_OUTBOX",
            "message_id": message_id,
            "notice": (
                "Notification saved locally for demonstration. "
                "No actual email or SMS was sent."
            ),
        }

    def list_notifications(
        self,
        limit: int = 100,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Return notification history, newest first."""

        if limit < 1:
            raise ValueError(
                "limit must be positive"
            )

        if offset < 0:
            raise ValueError(
                "offset cannot be negative"
            )

        if not self.outbox_path.exists():
            return []

        records: list[dict[str, Any]] = []

        with self._lock:
            with self.outbox_path.open(
                "r",
                encoding="utf-8",
            ) as handle:

                for line_number, line in enumerate(
                    handle,
                    start=1,
                ):

                    if not line.strip():
                        continue

                    try:
                        record = json.loads(line)

                    except json.JSONDecodeError as error:
                        raise ValueError(
                            "Invalid notification outbox "
                            f"record on line {line_number}"
                        ) from error

                    if not isinstance(record, dict):
                        raise ValueError(
                            "Invalid notification record "
                            f"on line {line_number}: "
                            "expected a JSON object"
                        )

                    records.append(record)

        # Newest notifications first.
        records.reverse()

        return records[
            offset: offset + limit
        ]

    def clear_notifications(self) -> None:
        """Clear local notification history."""

        with self._lock:
            self.outbox_path.write_text(
                "",
                encoding="utf-8",
            )