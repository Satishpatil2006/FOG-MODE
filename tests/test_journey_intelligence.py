
from datetime import datetime, timedelta, timezone

import pytest

from engine.journey_intelligence import (
    analyze_saved_journey,
    assess_connection_status
)


# =====================================================
# TEST DATA
# =====================================================

def create_journey():
    """
    Create a sample journey for testing.
    """

    now = datetime.now(timezone.utc)

    return {
        "id": "TEST-001",

        "scheduled_arrival_at": now.isoformat(),

        "connecting_departure_at": (
            now + timedelta(minutes=22)
        ).isoformat(),

        "transfer_time_minutes": 15,

        "first_train_number": "12001",

        "first_train_name": "Train A",

        "connecting_train_number": "12002",

        "connecting_train_name": "Train B"
    }


# =====================================================
# ORIGINAL JOURNEY INTELLIGENCE TESTS
# =====================================================

def test_normal_journey_is_safe():
    """
    Normal scenario should produce SAFE risk.
    """

    result = analyze_saved_journey(
        create_journey(),
        "normal"
    )

    connection = result["connection_analysis"]

    assert connection["risk"] == "SAFE"

    assert connection["connection_slack_minutes"] == 7


def test_moderate_delay_is_at_risk():
    """
    Moderate delay should produce AT_RISK.
    """

    result = analyze_saved_journey(
        create_journey(),
        "moderate_delay"
    )

    connection = result["connection_analysis"]

    assert connection["risk"] == "AT_RISK"

    assert connection["connection_slack_minutes"] == 2


def test_heavy_delay_is_critical():
    """
    Heavy delay should produce CRITICAL.
    """

    result = analyze_saved_journey(
        create_journey(),
        "heavy_delay"
    )

    connection = result["connection_analysis"]

    assert connection["risk"] == "CRITICAL"

    assert connection["connection_slack_minutes"] == -13


def test_invalid_scenario_is_rejected():
    """
    Unsupported scenarios should raise ValueError.
    """

    with pytest.raises(ValueError):

        analyze_saved_journey(
            create_journey(),
            "invalid_scenario"
        )


def test_missing_journey_field_is_rejected():
    """
    Missing required journey fields should be rejected.
    """

    journey = create_journey()

    del journey["transfer_time_minutes"]

    with pytest.raises(ValueError):

        analyze_saved_journey(journey)


def test_negative_transfer_time_is_rejected():
    """
    Negative transfer time should be rejected.
    """

    journey = create_journey()

    journey["transfer_time_minutes"] = -5

    with pytest.raises(ValueError):

        analyze_saved_journey(journey)


def test_timezone_is_required():
    """
    Datetimes must contain timezone information.
    """

    journey = create_journey()

    journey["scheduled_arrival_at"] = (
        "2026-12-17T18:00:00"
    )

    with pytest.raises(ValueError):

        analyze_saved_journey(journey)


# =====================================================
# JOURNEY INTELLIGENCE v3.1 TESTS
# =====================================================

def test_time_aware_safe_connection():
    """
    A connection with sufficient remaining time
    should be SAFE.
    """

    now = datetime(
        2026, 12, 17, 10, 0,
        tzinfo=timezone.utc
    )

    result = assess_connection_status(

        connecting_departure=(
            now + timedelta(minutes=60)
        ),

        estimated_arrival=(
            now + timedelta(minutes=30)
        ),

        conservative_arrival=(
            now + timedelta(minutes=30)
        ),

        transfer_time=15,

        current_time=now
    )

    assert result["status"] == "SAFE"

    assert result["is_departed"] is False

    assert result["is_achievable"] is True

    assert result["remaining_slack_minutes"] == 15


def test_time_aware_at_risk_connection():
    """
    An unachievable connection should be AT_RISK.
    """

    now = datetime(
        2026, 12, 17, 10, 0,
        tzinfo=timezone.utc
    )

    result = assess_connection_status(

        connecting_departure=(
            now + timedelta(minutes=60)
        ),

        estimated_arrival=(
            now + timedelta(minutes=50)
        ),

        conservative_arrival=(
            now + timedelta(minutes=50)
        ),

        transfer_time=15,

        current_time=now
    )

    assert result["status"] == "AT_RISK"

    assert result["is_departed"] is False

    assert result["is_achievable"] is False

    assert result["remaining_slack_minutes"] == -5


def test_missed_connection():
    """
    A connecting train whose scheduled departure
    time has passed should be MISSED.
    """

    now = datetime(
        2026, 12, 17, 10, 0,
        tzinfo=timezone.utc
    )

    result = assess_connection_status(

        connecting_departure=(
            now - timedelta(minutes=5)
        ),

        estimated_arrival=(
            now - timedelta(minutes=10)
        ),

        conservative_arrival=(
            now - timedelta(minutes=10)
        ),

        transfer_time=15,

        current_time=now
    )

    assert result["status"] == "MISSED"

    assert result["is_departed"] is True

    assert result["is_achievable"] is False

    assert result["remaining_slack_minutes"] is None


def test_past_arrival_uses_current_time():
    """
    If estimated arrival is in the past,
    remaining slack must use current time.
    """

    now = datetime(
        2026, 12, 17, 10, 0,
        tzinfo=timezone.utc
    )

    result = assess_connection_status(

        connecting_departure=(
            now + timedelta(minutes=40)
        ),

        estimated_arrival=(
            now - timedelta(minutes=20)
        ),

        conservative_arrival=(
            now - timedelta(minutes=10)
        ),

        transfer_time=15,

        current_time=now
    )

    assert result["remaining_slack_minutes"] == 25

    assert result["status"] == "SAFE"

    assert result["is_achievable"] is True


# =====================================================
# TIME-AWARE RESPONSE INTEGRATION TESTS
# =====================================================

def test_analysis_returns_time_aware_fields():
    """
    Full journey analysis should include v3.1 fields.
    """

    now = datetime.now(timezone.utc)

    journey = create_journey()

    result = analyze_saved_journey(
        journey,
        scenario="normal",
        current_time=now
    )

    connection = result["connection_analysis"]

    assert "connection_status" in connection

    assert "is_departed" in connection

    assert "is_achievable" in connection

    assert "minutes_until_departure" in connection

    assert "remaining_slack_minutes" in connection


def test_analysis_detects_missed_connection():
    """
    Full journey analysis should detect a connection
    whose scheduled departure time has passed.
    """

    now = datetime(
        2026, 12, 17, 10, 0,
        tzinfo=timezone.utc
    )

    journey = create_journey()

    journey["scheduled_arrival_at"] = (
        now - timedelta(minutes=60)
    ).isoformat()

    journey["connecting_departure_at"] = (
        now - timedelta(minutes=5)
    ).isoformat()

    result = analyze_saved_journey(
        journey,
        scenario="normal",
        current_time=now
    )

    connection = result["connection_analysis"]

    assert connection["connection_status"] == "MISSED"

    assert connection["is_departed"] is True

    assert connection["is_achievable"] is False

    assert connection["risk"] == "CRITICAL"
