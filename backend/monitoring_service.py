"""Automatic journey monitoring shared by the local worker and AWS Lambda.

The service is dependency-injected so the same monitoring logic can use the
existing SQLite backend locally or a DynamoDB repository in AWS.
"""

from __future__ import annotations

from datetime import datetime
import logging
from typing import Any, Callable
import uuid

logger = logging.getLogger(__name__)

SUPPORTED_SCENARIOS = {
    "normal",
    "moderate_delay",
    "heavy_delay",
    "unstable_feed",
}


def _default_journey_loader(limit: int, offset: int) -> list[dict[str, Any]]:
    from backend.database import get_all_journeys

    return get_all_journeys(limit=limit, offset=offset)


def _default_alert_evaluator(journey_id: str, risk: str) -> dict[str, Any]:
    from backend.alert_service import evaluate_persistent_alert

    return evaluate_persistent_alert(journey_id=journey_id, risk=risk)


def _default_analyzer(
    journey: dict[str, Any], scenario: str, current_time: datetime
) -> dict[str, Any]:
    from engine.journey_intelligence import analyze_saved_journey

    return analyze_saved_journey(
        journey=journey,
        scenario=scenario,
        current_time=current_time,
    )


def _build_alternatives(journey: dict[str, Any], analysis: dict[str, Any]) -> dict[str, Any]:
    """Build alternatives using the project's simulated timetable dataset."""
    from datetime import datetime
    from engine.alternative_engine import recommend_alternative_trains

    connection = analysis["connection_analysis"]
    if connection["connection_status"] == "SAFE" and connection["risk"] == "SAFE":
        return {
            "status": "NOT_REQUIRED",
            "message": "The current connection appears safe; alternatives were not generated.",
            "simulation_mode": True,
            "recommendations": [],
            "rejected_trains": [],
            "total_feasible_alternatives": 0,
            "total_rejected_alternatives": 0,
        }

    scheduled_arrival = datetime.fromisoformat(journey["scheduled_arrival_at"])
    if scheduled_arrival.tzinfo is None or scheduled_arrival.utcoffset() is None:
        raise ValueError("scheduled_arrival_at must include a timezone")

    def to_minutes(value: str) -> float:
        value_dt = datetime.fromisoformat(value)
        if value_dt.tzinfo is None or value_dt.utcoffset() is None:
            raise ValueError("Alternative analysis requires timezone-aware datetimes")
        value_dt = value_dt.astimezone(scheduled_arrival.tzinfo)
        return (value_dt - scheduled_arrival).total_seconds() / 60

    estimated_arrival = to_minutes(
        analysis["arrival_analysis"]["conservative_arrival_at"]
    )
    original_departure = to_minutes(connection["connecting_departure_at"])
    current_time = max(0.0, to_minutes(analysis["analysis_generated_at"]))

    result = recommend_alternative_trains(
        estimated_arrival=estimated_arrival,
        transfer_time=connection["transfer_time_minutes"],
        original_departure=original_departure,
        current_time=current_time,
        original_train_number=connection["connecting_train_number"],
        max_results=5,
    )
    result["notice"] = (
        "These are fictional simulated timetable entries. They are not live, "
        "verified, route-matched, or official railway services."
    )
    return result


def run_monitoring_cycle(
    *,
    scenario: str = "unstable_feed",
    current_time: datetime | None = None,
    max_journeys: int = 500,
    page_size: int = 100,
    journey_loader: Callable[..., list[dict[str, Any]]] | None = None,
    alert_evaluator: Callable[..., dict[str, Any]] | None = None,
    analyzer: Callable[..., dict[str, Any]] | None = None,
    notification_publisher: Callable[..., dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Analyse saved journeys and persist alert state for one monitoring run.

    ``journey_loader``, ``alert_evaluator`` and ``analyzer`` can be supplied by
    AWS handlers. When omitted, the existing SQLite and alert-service
    functions are used. Errors are isolated per journey so one bad record does
    not prevent the rest of the batch from being processed.
    """
    if scenario not in SUPPORTED_SCENARIOS:
        raise ValueError(f"Unsupported scenario: {scenario}")
    if isinstance(max_journeys, bool) or max_journeys < 1:
        raise ValueError("max_journeys must be a positive integer")
    if isinstance(page_size, bool) or page_size < 1:
        raise ValueError("page_size must be a positive integer")

    run_started = datetime.now().astimezone()
    analysis_time = current_time or run_started
    if analysis_time.tzinfo is None or analysis_time.utcoffset() is None:
        raise ValueError("current_time must be timezone-aware")

    loader = journey_loader or _default_journey_loader
    evaluate_alert = alert_evaluator or _default_alert_evaluator
    analyze = analyzer or _default_analyzer

    run_id = str(uuid.uuid4())
    results: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    risk_counts = {"SAFE": 0, "AT_RISK": 0, "CRITICAL": 0}
    alert_notifications = {"WARNING": 0, "CRITICAL ALERT": 0, "RECOVERY": 0}
    fetched = 0
    offset = 0

    while fetched < max_journeys:
        requested = min(page_size, max_journeys - fetched)
        page = loader(limit=requested, offset=offset)
        if not isinstance(page, list):
            raise TypeError("Journey loader must return a list")
        if not page:
            break

        fetched += len(page)
        offset += len(page)

        for journey in page:
            journey_id = str(journey.get("id", "")).strip() if isinstance(journey, dict) else ""
            if not journey_id:
                errors.append({"journey_id": "unknown", "error": "Journey has no id"})
                continue

            try:
                analysis = analyze(
                    journey=journey,
                    scenario=scenario,
                    current_time=analysis_time,
                )
                connection = analysis["connection_analysis"]
                risk = connection["risk"]
                if risk not in risk_counts:
                    raise ValueError(f"Analyzer returned unsupported risk: {risk}")

                alert_result = evaluate_alert(journey_id=journey_id, risk=risk)
                notification_delivery = None
                if notification_publisher is not None:
                    try:
                        notification_delivery = notification_publisher(
                            journey=journey, alert_result=alert_result
                        )
                    except Exception as delivery_error:
                        logger.exception("Local notification outbox failed for journey %s", journey_id)
                        notification_delivery = {
                            "status": "FAILED",
                            "channel": "LOCAL_OUTBOX",
                            "error": str(delivery_error),
                        }
                try:
                    alternative_result = _build_alternatives(journey, analysis)
                except (ValueError, KeyError, TypeError, FileNotFoundError) as alt_error:
                    alternative_result = {
                        "status": "UNAVAILABLE",
                        "message": "Alternative analysis could not be completed.",
                        "simulation_mode": True,
                        "recommendations": [],
                        "rejected_trains": [],
                        "error": str(alt_error),
                    }

                risk_counts[risk] += 1
                notification = alert_result.get("notification") if isinstance(alert_result, dict) else None
                if notification in alert_notifications:
                    alert_notifications[notification] += 1

                results.append({
                    "journey_id": journey_id,
                    "risk": risk,
                    "connection_status": connection.get("connection_status"),
                    "alert_management": alert_result,
                    "notification_delivery": notification_delivery,
                    "alternative_analysis": alternative_result,
                    "analysis": analysis,
                })
            except Exception as error:  # isolate a malformed or failed journey
                logger.exception("Monitoring failed for journey %s", journey_id)
                errors.append({"journey_id": journey_id, "error": str(error)})

        if len(page) < requested:
            break

    completed_at = datetime.now().astimezone()
    processed = len(results)
    if not fetched:
        status = "NO_JOURNEYS"
    elif errors:
        status = "PARTIAL_SUCCESS" if processed else "FAILED"
    else:
        status = "SUCCESS"

    return {
        "run_id": run_id,
        "status": status,
        "scenario": scenario,
        "started_at": run_started.isoformat(),
        "completed_at": completed_at.isoformat(),
        "analysis_time": analysis_time.isoformat(),
        "total_journeys_fetched": fetched,
        "journeys_analyzed": processed,
        "journeys_failed": len(errors),
        "risk_counts": risk_counts,
        "alert_notifications": alert_notifications,
        "results": results,
        "errors": errors,
        "simulation_notice": (
            "Train delay data is simulated. This monitoring run is not connected "
            "to live Indian Railways feeds."
        ),
    }
