from contextlib import asynccontextmanager
from datetime import datetime
import os
import sqlite3
from typing import Literal

from fastapi import (
    FastAPI,
    HTTPException,
    Query,
    status
)

from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field


# =====================================================
# DATABASE IMPORTS
# =====================================================

from backend.database import (
    init_db,
    get_connection,
    create_journey,
    get_journey,
    get_all_journeys,
    update_journey,
    delete_journey,
    get_alert_state,
    get_journey_alerts
)


# =====================================================
# PYDANTIC SCHEMAS
# =====================================================

from backend.schemas import (
    JourneyCreate,
    JourneyUpdate
)


# =====================================================
# EXISTING RISK ENGINE
# =====================================================

from engine.arrival_estimator import estimate_arrival

from engine.risk_engine import (
    calculate_connection_slack,
    assess_connection_risk
)


# =====================================================
# JOURNEY INTELLIGENCE ENGINE
# =====================================================

from engine.journey_intelligence import (
    analyze_saved_journey as run_journey_intelligence
)


# =====================================================
# ALTERNATIVE TRAIN INTELLIGENCE
# =====================================================

from engine.alternative_engine import (
    recommend_alternative_trains
)


# =====================================================
# PERSISTENT ALERT SERVICE
# =====================================================

from backend.alert_service import (
    evaluate_persistent_alert
)


# =====================================================
# AUTOMATIC JOURNEY MONITORING
# =====================================================

from backend.monitoring_service import run_monitoring_cycle
from backend.local_notification_service import LocalNotificationService


# =====================================================
# APPLICATION LIFECYCLE
# =====================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Initialize the database when FastAPI starts.
    """

    init_db()

    yield


# =====================================================
# FASTAPI APPLICATION
# =====================================================

app = FastAPI(
    title="FOG MODE API",
    description=(
        "Smart Train Connection Monitoring "
        "and Passenger Alert System"
    ),
    version="1.2.0",
    lifespan=lifespan
)


# =====================================================
# CORS CONFIGURATION
# =====================================================

_configured_origins = os.getenv("FRONTEND_ORIGIN", "")
_allowed_origins = [
    origin.strip().rstrip("/")
    for origin in _configured_origins.split(",")
    if origin.strip()
]
_allowed_origins.extend([
    "http://localhost:3000",
    "http://127.0.0.1:3000",
])

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(dict.fromkeys(_allowed_origins)),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =====================================================
# DATABASE HELPER
# =====================================================

def prepare_database_data(data: dict) -> dict:
    """
    Convert Python datetime objects into ISO 8601 strings.
    """

    prepared_data = dict(data)

    date_fields = [
        "scheduled_arrival_at",
        "connecting_departure_at"
    ]

    for field in date_fields:
        value = prepared_data.get(field)

        if isinstance(value, datetime):
            prepared_data[field] = value.isoformat()

    return prepared_data


def datetime_to_simulated_minutes(
    value: str | datetime,
    reference_date: datetime
) -> float:
    """Convert a timezone-aware datetime to minutes since scheduled arrival."""
    parsed = value if isinstance(value, datetime) else datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("Alternative analysis requires timezone-aware datetimes")
    parsed = parsed.astimezone(reference_date.tzinfo)
    return (parsed - reference_date).total_seconds() / 60


def build_alternative_analysis(journey: dict, analysis: dict) -> dict:
    """Create recommendations on a simulated timeline anchored at scheduled arrival."""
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
            "notice": "Alternative timetable entries are simulated, not live or route-specific services."
        }

    scheduled_arrival = datetime.fromisoformat(journey["scheduled_arrival_at"])
    estimated_arrival_minutes = datetime_to_simulated_minutes(
        analysis["arrival_analysis"]["conservative_arrival_at"], scheduled_arrival
    )
    original_departure_minutes = datetime_to_simulated_minutes(
        connection["connecting_departure_at"], scheduled_arrival
    )
    current_time_minutes = datetime_to_simulated_minutes(
        analysis["analysis_generated_at"], scheduled_arrival
    )
    current_time_minutes = max(0.0, current_time_minutes)

    alternatives = recommend_alternative_trains(
        estimated_arrival=estimated_arrival_minutes,
        transfer_time=connection["transfer_time_minutes"],
        original_departure=original_departure_minutes,
        current_time=current_time_minutes,
        original_train_number=connection["connecting_train_number"],
        max_results=5
    )
    alternatives["notice"] = (
        "These are fictional simulated timetable entries on a timeline measured from "
        "the first train's scheduled arrival. They are not verified services, are not "
        "matched to the passenger's route, and are not official railway information."
    )
    return alternatives


# =====================================================
# ROOT ENDPOINT
# GET /
# =====================================================

@app.get("/")
def home():

    return {
        "application": "FOG MODE",
        "version": "1.2.0",
        "status": "running",
        "message": (
            "Smart Train Connection Monitoring "
            "and Passenger Alert System is active"
        )
    }


# =====================================================
# HEALTH CHECK
# GET /health
# =====================================================

@app.get("/health")
def health_check():
    """
    Verify SQLite database connectivity.
    """

    connection = None

    try:
        connection = get_connection()
        connection.execute("SELECT 1")

        return {
            "status": "healthy",
            "database": "connected"
        }

    except sqlite3.Error:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        )

    finally:
        if connection is not None:
            connection.close()


# =====================================================
# JOURNEY MANAGEMENT
# =====================================================

# -----------------------------------------------------
# 1. CREATE JOURNEY
# POST /journeys
# -----------------------------------------------------

@app.post(
    "/journeys",
    status_code=status.HTTP_201_CREATED
)
def add_journey(journey: JourneyCreate):
    """
    Create and permanently save a passenger journey.
    """

    journey_data = prepare_database_data(
        journey.model_dump()
    )

    try:
        saved_journey = create_journey(journey_data)
        return saved_journey

    except sqlite3.Error:
        raise HTTPException(
            status_code=500,
            detail="Unable to save journey"
        )


# -----------------------------------------------------
# 2. GET ALL JOURNEYS
# GET /journeys
# -----------------------------------------------------

@app.get("/journeys")
def list_journeys(
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0)
):
    """
    Retrieve all saved journeys with pagination.
    """

    try:
        journeys = get_all_journeys(
            limit=limit,
            offset=offset
        )

        return {
            "total_returned": len(journeys),
            "limit": limit,
            "offset": offset,
            "journeys": journeys
        }

    except sqlite3.Error:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve journeys"
        )


# -----------------------------------------------------
# 3. GET INDIVIDUAL JOURNEY
# GET /journeys/{journey_id}
# -----------------------------------------------------

@app.get("/journeys/{journey_id}")
def retrieve_journey(journey_id: str):
    """
    Retrieve a particular journey using its ID.
    """

    try:
        journey = get_journey(journey_id)

        if journey is None:
            raise HTTPException(
                status_code=404,
                detail="Journey not found"
            )

        return journey

    except sqlite3.Error:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve journey"
        )


# -----------------------------------------------------
# 4. UPDATE JOURNEY
# PATCH /journeys/{journey_id}
# -----------------------------------------------------

@app.patch("/journeys/{journey_id}")
def modify_journey(
    journey_id: str,
    journey: JourneyUpdate
):
    """
    Update only the fields supplied by the passenger.
    """

    updates = journey.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="Provide at least one field to update"
        )

    updates = prepare_database_data(updates)

    try:
        updated_journey = update_journey(
            journey_id,
            updates
        )

        if updated_journey is None:
            raise HTTPException(
                status_code=404,
                detail="Journey not found"
            )

        return updated_journey

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except sqlite3.Error:
        raise HTTPException(
            status_code=500,
            detail="Unable to update journey"
        )


# -----------------------------------------------------
# 5. DELETE JOURNEY
# DELETE /journeys/{journey_id}
# -----------------------------------------------------

@app.delete("/journeys/{journey_id}")
def remove_journey(journey_id: str):
    """
    Delete a saved passenger journey.
    Associated alert records are removed through
    SQLite foreign-key cascading.
    """

    try:
        deleted = delete_journey(journey_id)

        if not deleted:
            raise HTTPException(
                status_code=404,
                detail="Journey not found"
            )

        return {
            "message": "Journey deleted successfully",
            "journey_id": journey_id
        }

    except sqlite3.Error:
        raise HTTPException(
            status_code=500,
            detail="Unable to delete journey"
        )


# =====================================================
# JOURNEY INTELLIGENCE + ALERT INTEGRATION
# POST /journeys/{journey_id}/analyze
# =====================================================

@app.post("/journeys/{journey_id}/analyze")
def analyze_passenger_journey(
    journey_id: str,
    scenario: Literal["normal", "moderate_delay", "heavy_delay", "unstable_feed"] = Query(default="normal")
):
    """Analyze a saved journey, update alerts, and attach simulated alternatives."""
    try:
        journey = get_journey(journey_id)
    except sqlite3.Error:
        raise HTTPException(status_code=500, detail="Unable to retrieve journey")

    if journey is None:
        raise HTTPException(status_code=404, detail="Journey not found")

    try:
        result = run_journey_intelligence(journey=journey, scenario=scenario)
        risk = result["connection_analysis"]["risk"]
        alert_result = evaluate_persistent_alert(journey_id=journey_id, risk=risk)
        result["alert_management"] = alert_result

        try:
            result["alternative_analysis"] = build_alternative_analysis(
                journey=journey, analysis=result
            )
        except (ValueError, FileNotFoundError, KeyError, TypeError) as error:
            result["alternative_analysis"] = {
                "status": "UNAVAILABLE",
                "message": "Alternative train analysis is temporarily unavailable.",
                "simulation_mode": True,
                "recommendations": [],
                "rejected_trains": [],
                "error": str(error),
                "notice": "Alternative timetable data is simulated, not live or route-specific."
            }
        return result

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    except sqlite3.Error:
        raise HTTPException(status_code=500, detail="Unable to update alert information")


# =====================================================
# AUTOMATIC JOURNEY MONITORING
# POST /monitor/run
# =====================================================

@app.post("/monitor/run")
def run_monitor(
    scenario: Literal[
        "normal",
        "moderate_delay",
        "heavy_delay",
        "unstable_feed"
    ] = Query(default="unstable_feed"),
    max_journeys: int = Query(default=500, ge=1, le=1000),
):
    """Run one monitoring cycle for saved journeys using local SQLite.

    This endpoint does not start a background schedule. Use
    ``python -m backend.monitor_worker`` for periodic local execution.
    """
    try:
        notifications = LocalNotificationService()
        return run_monitoring_cycle(
            scenario=scenario,
            max_journeys=max_journeys,
            notification_publisher=notifications.publish_alert,
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except sqlite3.Error as error:
        raise HTTPException(
            status_code=500,
            detail="Automatic journey monitoring failed",
        ) from error


@app.get("/monitor/notifications")
def list_local_monitor_notifications(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    """List locally simulated notification records; no email is sent."""
    try:
        notifications = LocalNotificationService().list_notifications(
            limit=limit, offset=offset
        )
        return {
            "channel": "LOCAL_OUTBOX",
            "delivery_mode": "SIMULATED",
            "count": len(notifications),
            "notifications": notifications,
            "notice": "These records are local demonstrations, not delivered email or SMS.",
        }
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except OSError as error:
        raise HTTPException(status_code=500, detail="Unable to read local notification outbox") from error



# =====================================================
# ALERT MANAGEMENT APIs
# =====================================================

# -----------------------------------------------------
# 1. GET CURRENT ALERT STATE
# GET /journeys/{journey_id}/alert-state
# -----------------------------------------------------

@app.get("/journeys/{journey_id}/alert-state")
def retrieve_alert_state(journey_id: str):
    """
    Retrieve the latest persistent alert state.
    """

    try:
        journey = get_journey(journey_id)

        if journey is None:
            raise HTTPException(
                status_code=404,
                detail="Journey not found"
            )

        alert_state = get_alert_state(journey_id)

        if alert_state is None:
            raise HTTPException(
                status_code=404,
                detail="Alert state not found"
            )

        return alert_state

    except sqlite3.Error:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve alert state"
        )


# -----------------------------------------------------
# 2. GET JOURNEY ALERT HISTORY
# GET /journeys/{journey_id}/alerts
# -----------------------------------------------------

@app.get("/journeys/{journey_id}/alerts")
def retrieve_journey_alert_history(
    journey_id: str,
    limit: int = Query(default=100, ge=1, le=100),
    offset: int = Query(default=0, ge=0)
):
    """
    Retrieve previous notifications for a journey.
    """

    try:
        journey = get_journey(journey_id)

        if journey is None:
            raise HTTPException(
                status_code=404,
                detail="Journey not found"
            )

        alerts = get_journey_alerts(
            journey_id=journey_id,
            limit=limit,
            offset=offset
        )

        return {
            "journey_id": journey_id,
            "total_alerts": len(alerts),
            "alerts": alerts
        }

    except sqlite3.Error:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve alert history"
        )


# =====================================================
# MANUAL CONNECTION RISK REQUEST MODEL
# =====================================================

class JourneyRequest(BaseModel):

    scheduled_arrival_minutes: float = Field(ge=0)

    connecting_train_departure_minutes: float = Field(ge=0)

    transfer_time_minutes: float = Field(ge=0)

    reported_delay_minutes: float = Field(ge=0)

    data_age_seconds: float = Field(ge=0)


# =====================================================
# MANUAL CONNECTION RISK ANALYSIS
# POST /analyze-journey
# =====================================================

@app.post("/analyze-journey")
def analyze_journey(journey: JourneyRequest):
    """
    Manually analyze connection risk using supplied inputs.
    Original FOG MODE analysis endpoint is preserved.
    """

    # STEP 1: ESTIMATE ARRIVAL

    arrival = estimate_arrival(
        journey.scheduled_arrival_minutes,
        journey.reported_delay_minutes,
        journey.data_age_seconds
    )

    # STEP 2: CALCULATE CONNECTION SLACK

    slack = calculate_connection_slack(
        journey.connecting_train_departure_minutes,
        arrival["conservative_arrival"],
        journey.transfer_time_minutes
    )

    # STEP 3: ASSESS RISK

    risk = assess_connection_risk(slack)

    # STEP 4: GENERATE RECOMMENDATION

    recommendations = {
        "SAFE": (
            "Your connecting train appears safe. "
            "Continue monitoring your journey."
        ),

        "AT_RISK": (
            "Your connection is at risk. "
            "Check alternative connecting trains."
        ),

        "CRITICAL": (
            "Your connection may be missed. "
            "Check alternative train services."
        )
    }

    return {
        "application": "FOG MODE",
        "arrival_analysis": arrival,
        "connection_analysis": {
            "connection_slack_minutes": slack,
            "risk": risk
        },
        "recommendation": recommendations[risk]
    }