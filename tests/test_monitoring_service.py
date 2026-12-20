from datetime import datetime, timezone

from backend.monitoring_service import run_monitoring_cycle


def _journey(journey_id):
    return {
        "id": journey_id,
        "scheduled_arrival_at": "2026-12-19T09:00:00+05:30",
        "connecting_departure_at": "2026-12-19T09:25:00+05:30",
        "transfer_time_minutes": 8,
        "first_train_number": "11001",
        "first_train_name": "Express A",
        "connecting_train_number": "12001",
        "connecting_train_name": "Express B",
    }


def test_monitoring_cycle_analyzes_journeys_and_updates_alerts(monkeypatch):
    from engine import alternative_engine
    monkeypatch.setattr(
        alternative_engine,
        "recommend_alternative_trains",
        lambda **kwargs: {
            "status": "ALTERNATIVES_FOUND",
            "simulation_mode": True,
            "recommendations": [],
            "rejected_trains": [],
        },
    )
    loaded = []
    alerts = []

    def loader(limit, offset):
        loaded.append((limit, offset))
        return [_journey("J1"), _journey("J2")] if offset == 0 else []

    def analyzer(journey, scenario, current_time):
        return {
            "journey_id": journey["id"],
            "analysis_generated_at": current_time.isoformat(),
            "arrival_analysis": {
                "conservative_arrival_at": "2026-12-19T09:10:00+05:30"
            },
            "connection_analysis": {
                "connecting_train_number": "12001",
                "connecting_departure_at": "2026-12-19T09:25:00+05:30",
                "transfer_time_minutes": 8,
                "connection_status": "AT_RISK",
                "risk": "AT_RISK",
            },
        }

    def alert_evaluator(journey_id, risk):
        alerts.append((journey_id, risk))
        return {"current_state": "AT_RISK", "notification": "WARNING"}

    report = run_monitoring_cycle(
        scenario="heavy_delay",
        current_time=datetime(2026, 12, 19, 8, 30, tzinfo=timezone.utc),
        journey_loader=loader,
        analyzer=analyzer,
        alert_evaluator=alert_evaluator,
        page_size=2,
        max_journeys=20,
    )

    assert report["status"] == "SUCCESS"
    assert report["journeys_analyzed"] == 2
    assert report["risk_counts"]["AT_RISK"] == 2
    assert report["alert_notifications"]["WARNING"] == 2
    assert alerts == [("J1", "AT_RISK"), ("J2", "AT_RISK")]
    assert loaded == [(2, 0), (2, 2)]
    assert all(item["alternative_analysis"]["simulation_mode"] for item in report["results"])


def test_monitoring_cycle_isolates_bad_journey():
    items = [_journey("GOOD"), {"id": "BAD"}]

    def loader(limit, offset):
        return items[offset:offset + limit]

    def analyzer(journey, scenario, current_time):
        if journey["id"] == "BAD":
            raise ValueError("bad journey")
        return {
            "analysis_generated_at": current_time.isoformat(),
            "arrival_analysis": {"conservative_arrival_at": "2026-12-19T09:10:00+05:30"},
            "connection_analysis": {
                "connecting_train_number": "12001",
                "connecting_departure_at": "2026-12-19T09:25:00+05:30",
                "transfer_time_minutes": 8,
                "connection_status": "SAFE",
                "risk": "SAFE",
            },
        }

    report = run_monitoring_cycle(
        journey_loader=loader,
        analyzer=analyzer,
        alert_evaluator=lambda journey_id, risk: {"notification": None},
        max_journeys=10,
        page_size=10,
    )

    assert report["status"] == "PARTIAL_SUCCESS"
    assert report["journeys_analyzed"] == 1
    assert report["journeys_failed"] == 1
    assert report["errors"][0]["journey_id"] == "BAD"


def test_monitoring_cycle_returns_no_journeys():
    report = run_monitoring_cycle(
        journey_loader=lambda limit, offset: [],
        alert_evaluator=lambda journey_id, risk: {},
        analyzer=lambda journey, scenario, current_time: {},
    )
    assert report["status"] == "NO_JOURNEYS"
    assert report["journeys_analyzed"] == 0
