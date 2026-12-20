import json

from backend.local_notification_service import LocalNotificationService


def test_local_notification_is_written_to_outbox(tmp_path):
    service = LocalNotificationService(tmp_path / "outbox.jsonl")
    journey = {
        "id": "J-100",
        "first_train_name": "Express A",
        "connecting_train_name": "Express B",
    }
    result = service.publish_alert(
        journey,
        {"notification": "CRITICAL ALERT", "current_state": "CRITICAL"},
    )

    assert result["status"] == "SIMULATED"
    assert result["channel"] == "LOCAL_OUTBOX"
    stored = service.list_notifications()
    assert len(stored) == 1
    assert stored[0]["journey_id"] == "J-100"
    assert stored[0]["delivery_status"] == "SIMULATED"


def test_no_notification_does_not_write_record(tmp_path):
    service = LocalNotificationService(tmp_path / "outbox.jsonl")
    result = service.publish_alert({"id": "J-101"}, {"notification": None})
    assert result["status"] == "NOT_REQUIRED"
    assert service.list_notifications() == []


def test_outbox_pagination_returns_newest_first(tmp_path):
    service = LocalNotificationService(tmp_path / "outbox.jsonl")
    for index in range(3):
        service.publish_alert(
            {"id": f"J-{index}"},
            {"notification": "WARNING", "current_state": "AT_RISK"},
        )
    assert len(service.list_notifications(limit=1, offset=0)) == 1
    assert service.list_notifications(limit=1, offset=0)[0]["journey_id"] == "J-2"
