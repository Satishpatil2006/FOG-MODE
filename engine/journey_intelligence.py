
from datetime import datetime, timedelta
from math import isfinite

from data.train_simulator import generate_train_status

from engine.arrival_estimator import estimate_arrival

from engine.risk_engine import (
    calculate_connection_slack,
    assess_connection_risk
)


# =====================================================
# CONFIGURATION
# =====================================================

SUPPORTED_SCENARIOS = {
    "normal",
    "moderate_delay",
    "heavy_delay",
    "unstable_feed"
}

REQUIRED_FIELDS = [
    "id",
    "scheduled_arrival_at",
    "connecting_departure_at",
    "transfer_time_minutes",
    "first_train_number",
    "first_train_name",
    "connecting_train_number",
    "connecting_train_name"
]


# =====================================================
# INPUT VALIDATION
# =====================================================

def validate_journey(journey):
    """
    Validate required journey information.
    """

    if not isinstance(journey, dict):
        raise ValueError("Journey must be a dictionary")

    missing_fields = [
        field
        for field in REQUIRED_FIELDS
        if field not in journey or journey[field] is None
    ]

    if missing_fields:
        raise ValueError(
            f"Missing journey fields: {', '.join(missing_fields)}"
        )


def parse_journey_datetime(value, field_name):
    """
    Parse a timezone-aware ISO datetime.
    """

    try:
        if isinstance(value, datetime):
            result = value
        else:
            result = datetime.fromisoformat(value)

    except (TypeError, ValueError):
        raise ValueError(
            f"Invalid datetime value for {field_name}"
        )

    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError(
            f"{field_name} must include a timezone"
        )

    return result


def validate_number(value, field_name):
    """
    Convert a value into a finite float.
    """

    try:
        number = float(value)

    except (TypeError, ValueError):
        raise ValueError(
            f"{field_name} must be a valid number"
        )

    if not isfinite(number):
        raise ValueError(
            f"{field_name} must be a finite number"
        )

    return number


# =====================================================
# TIME-AWARE CONNECTION STATUS
# =====================================================

def assess_connection_status(
    connecting_departure,
    estimated_arrival,
    conservative_arrival,
    transfer_time,
    current_time
):
    """
    Determine whether a connecting train is achievable.

    Status:
    - UPCOMING
    - AT_RISK
    - MISSED
    - SAFE

    Remaining slack is calculated using the later of:
    current time and conservative estimated arrival.
    """

    # -------------------------------------------------
    # CHECK WHETHER CONNECTING TRAIN HAS DEPARTED
    # -------------------------------------------------

    if current_time >= connecting_departure:

        return {
            "status": "MISSED",
            "is_departed": True,
            "is_achievable": False,

            "minutes_until_departure": round(
                (
                    connecting_departure - current_time
                ).total_seconds() / 60,
                2
            ),

            "remaining_slack_minutes": None
        }

    # -------------------------------------------------
    # CALCULATE AVAILABLE TIME
    # -------------------------------------------------

    available_minutes = (
        connecting_departure - current_time
    ).total_seconds() / 60

    # -------------------------------------------------
    # CALCULATE EFFECTIVE ARRIVAL
    # -------------------------------------------------

    effective_arrival = max(
        current_time,
        conservative_arrival
    )

    # -------------------------------------------------
    # CALCULATE REALISTIC REMAINING SLACK
    # -------------------------------------------------

    remaining_slack = (
        connecting_departure - effective_arrival
    ).total_seconds() / 60 - transfer_time

    # -------------------------------------------------
    # DETERMINE CONNECTION STATUS
    # -------------------------------------------------

    if remaining_slack <= 0:

        status = "AT_RISK"
        achievable = False

    elif remaining_slack <= 5:

        status = "AT_RISK"
        achievable = True

    else:

        status = "SAFE"
        achievable = True

    return {
        "status": status,
        "is_departed": False,
        "is_achievable": achievable,

        "minutes_until_departure": round(
            available_minutes, 2
        ),

        "remaining_slack_minutes": round(
            remaining_slack, 2
        )
    }


# =====================================================
# RECOMMENDATION ENGINE
# =====================================================

def generate_recommendation(
    risk,
    slack,
    confidence,
    is_stale,
    connection_status
):
    """
    Generate time-aware passenger recommendations.
    """

    # -------------------------------------------------
    # MISSED CONNECTION
    # -------------------------------------------------

    if connection_status == "MISSED":

        message = (
            "Your connecting train has already passed "
            "its scheduled departure time. Check the "
            "next available connecting service and "
            "contact railway staff if required."
        )

        urgency = "HIGH"

    # -------------------------------------------------
    # AT-RISK CONNECTION
    # -------------------------------------------------

    elif connection_status == "AT_RISK":

        message = (
            "Your connection is at risk. "
            "Check alternative trains and verify "
            "the latest train status."
        )

        urgency = "HIGH"

    # -------------------------------------------------
    # CRITICAL CONNECTION
    # -------------------------------------------------

    elif risk == "CRITICAL":

        message = (
            "Your connection may not be achievable. "
            "Check alternative connecting trains."
        )

        urgency = "HIGH"

    # -------------------------------------------------
    # MODERATE RISK
    # -------------------------------------------------

    elif risk == "AT_RISK":

        message = (
            "Your connection has limited time remaining. "
            "Monitor the first train and check alternatives."
        )

        urgency = "MEDIUM"

    # -------------------------------------------------
    # SAFE CONNECTION
    # -------------------------------------------------

    else:

        message = (
            "Your connection currently appears safe. "
            "Continue monitoring your journey."
        )

        urgency = "LOW"

    # -------------------------------------------------
    # DATA QUALITY WARNINGS
    # -------------------------------------------------

    if is_stale:

        message += (
            " Train information is outdated. "
            "Verify the latest status."
        )

    elif confidence in {"LOW", "VERY LOW"}:

        message += (
            " Prediction confidence is low. "
            "Verify the latest status."
        )

    return {
        "message": message,
        "urgency": urgency,
        "risk": risk,
        "connection_status": connection_status,

        "connection_slack_minutes": round(
            slack, 2
        ),

        "confidence": confidence,

        "requires_attention": (
            risk != "SAFE"
            or connection_status != "SAFE"
            or is_stale
        )
    }


# =====================================================
# JOURNEY INTELLIGENCE ENGINE
# =====================================================

def analyze_saved_journey(
    journey,
    scenario="normal",
    current_time=None
):
    """
    Analyze a passenger's saved train journey.

    Processing pipeline:

    1. Validate journey.
    2. Parse scheduled timestamps.
    3. Generate train status.
    4. Estimate arrival.
    5. Calculate conservative arrival.
    6. Calculate scheduled connection slack.
    7. Assess connection risk.
    8. Perform time-aware connection analysis.
    9. Detect missed connections.
    10. Generate passenger recommendations.

    current_time:
        Optional timezone-aware datetime.
        Useful for deterministic testing.

    IMPORTANT:
        Train status is simulated, not live railway data.
    """

    # -------------------------------------------------
    # STEP 1: VALIDATE INPUT
    # -------------------------------------------------

    validate_journey(journey)

    if scenario not in SUPPORTED_SCENARIOS:

        raise ValueError(
            f"Unsupported scenario: {scenario}"
        )

    # -------------------------------------------------
    # STEP 2: PARSE JOURNEY INFORMATION
    # -------------------------------------------------

    scheduled_arrival = parse_journey_datetime(
        journey["scheduled_arrival_at"],
        "scheduled_arrival_at"
    )

    connecting_departure = parse_journey_datetime(
        journey["connecting_departure_at"],
        "connecting_departure_at"
    )

    transfer_time = validate_number(
        journey["transfer_time_minutes"],
        "transfer_time_minutes"
    )

    if transfer_time < 0:

        raise ValueError(
            "Transfer time cannot be negative"
        )

    if not journey["id"]:

        raise ValueError(
            "Journey ID cannot be empty"
        )

    # -------------------------------------------------
    # STEP 3: CALCULATE CONNECTION WINDOW
    # -------------------------------------------------

    connection_window = (
        connecting_departure - scheduled_arrival
    ).total_seconds() / 60

    if connection_window < 0:

        raise ValueError(
            "Connecting departure cannot be before "
            "scheduled first-train arrival"
        )

    # -------------------------------------------------
    # STEP 4: GENERATE TRAIN STATUS
    # -------------------------------------------------

    simulated_status = generate_train_status(
        scenario
    )

    delay_minutes = validate_number(
        simulated_status["delay_minutes"],
        "delay_minutes"
    )

    data_age_seconds = validate_number(
        simulated_status["data_age_seconds"],
        "data_age_seconds"
    )

    if delay_minutes < 0 or data_age_seconds < 0:

        raise ValueError(
            "Delay and data age cannot be negative"
        )

    # -------------------------------------------------
    # STEP 5: ESTIMATE ARRIVAL
    # -------------------------------------------------

    arrival = estimate_arrival(
        scheduled_arrival=0,
        delay_minutes=delay_minutes,
        data_age_seconds=data_age_seconds
    )

    estimated_delay = validate_number(
        arrival["estimated_arrival"],
        "estimated_arrival"
    )

    conservative_delay = validate_number(
        arrival["conservative_arrival"],
        "conservative_arrival"
    )

    uncertainty_buffer = validate_number(
        arrival["uncertainty_buffer"],
        "uncertainty_buffer"
    )

    # -------------------------------------------------
    # STEP 6: CALCULATE ARRIVAL TIMESTAMPS
    # -------------------------------------------------

    estimated_arrival_at = (
        scheduled_arrival
        + timedelta(minutes=estimated_delay)
    )

    conservative_arrival_at = (
        scheduled_arrival
        + timedelta(minutes=conservative_delay)
    )

    # -------------------------------------------------
    # STEP 7: CALCULATE SCHEDULED CONNECTION SLACK
    # -------------------------------------------------

    slack = calculate_connection_slack(
        connection_window,
        conservative_delay,
        transfer_time
    )

    # -------------------------------------------------
    # STEP 8: ASSESS SCHEDULED CONNECTION RISK
    # -------------------------------------------------

    risk = assess_connection_risk(slack)

    # -------------------------------------------------
    # STEP 9: DETERMINE CURRENT ANALYSIS TIME
    # -------------------------------------------------

    if current_time is None:

        analysis_generated_at = datetime.now(
            tz=scheduled_arrival.tzinfo
        )

    else:

        analysis_generated_at = parse_journey_datetime(
            current_time,
            "current_time"
        )

        # Compare instants safely, including DST offsets.
        analysis_generated_at = analysis_generated_at.astimezone(
            scheduled_arrival.tzinfo
        )

    # -------------------------------------------------
    # STEP 10: TIME-AWARE CONNECTION ANALYSIS
    # -------------------------------------------------

    connection_status = assess_connection_status(
        connecting_departure=connecting_departure,
        estimated_arrival=estimated_arrival_at,
        conservative_arrival=conservative_arrival_at,
        transfer_time=transfer_time,
        current_time=analysis_generated_at
    )

    if connection_status["status"] == "MISSED":

        risk = "CRITICAL"

    elif (
        connection_status["status"] == "AT_RISK"
        and connection_status["is_achievable"] is False
    ):

        risk = "CRITICAL"

    elif connection_status["status"] == "AT_RISK":

        risk = "AT_RISK"

    # -------------------------------------------------
    # STEP 11: GENERATE RECOMMENDATION
    # -------------------------------------------------

    recommendation = generate_recommendation(
        risk=risk,
        slack=slack,
        confidence=arrival["confidence"],
        is_stale=arrival["is_stale"],
        connection_status=connection_status["status"]
    )

    # -------------------------------------------------
    # STEP 12: GENERATE ANALYSIS RESPONSE
    # -------------------------------------------------

    return {

        "journey_id": journey["id"],

        "analysis_generated_at": (
            analysis_generated_at.isoformat()
        ),

        "scenario": scenario,

        "data_source": "SIMULATED",

        "simulation_notice": (
            "Train information is simulated. "
            "This is not live railway information "
            "and must not be treated as an official "
            "railway prediction."
        ),

        # ---------------------------------------------
        # TRAIN STATUS
        # ---------------------------------------------

        "train_status": {

            "train_number": journey["first_train_number"],

            "train_name": journey["first_train_name"],

            "delay_minutes": delay_minutes,

            "data_age_seconds": data_age_seconds,

            "confidence": arrival["confidence"],

            "is_stale": arrival["is_stale"]

        },

        # ---------------------------------------------
        # ARRIVAL ANALYSIS
        # ---------------------------------------------

        "arrival_analysis": {

            "scheduled_arrival_at": (
                scheduled_arrival.isoformat()
            ),

            "estimated_arrival_at": (
                estimated_arrival_at.isoformat()
            ),

            "conservative_arrival_at": (
                conservative_arrival_at.isoformat()
            ),

            "delay_minutes": delay_minutes,

            "uncertainty_buffer_minutes": (
                uncertainty_buffer
            ),

            "confidence": arrival["confidence"],

            "is_stale": arrival["is_stale"]

        },

        # ---------------------------------------------
        # CONNECTION ANALYSIS
        # ---------------------------------------------

        "connection_analysis": {

            "connecting_train_number": (
                journey["connecting_train_number"]
            ),

            "connecting_train_name": (
                journey["connecting_train_name"]
            ),

            "connecting_departure_at": (
                connecting_departure.isoformat()
            ),

            "transfer_time_minutes": transfer_time,

            "connection_window_minutes": round(
                connection_window, 2
            ),

            "connection_slack_minutes": round(
                slack, 2
            ),

            "risk": risk,

            "connection_status": (
                connection_status["status"]
            ),

            "is_departed": (
                connection_status["is_departed"]
            ),

            "is_achievable": (
                connection_status["is_achievable"]
            ),

            "minutes_until_departure": (
                connection_status["minutes_until_departure"]
            ),

            "remaining_slack_minutes": (
                connection_status["remaining_slack_minutes"]
            )

        },

        # ---------------------------------------------
        # RECOMMENDATIONS
        # ---------------------------------------------

        "recommendation": recommendation["message"],

        "recommendation_details": recommendation

    }

