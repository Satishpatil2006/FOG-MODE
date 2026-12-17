from fastapi import FastAPI
from pydantic import BaseModel, Field

from engine.arrival_estimator import estimate_arrival

from engine.risk_engine import (
    calculate_connection_slack,
    assess_connection_risk
)


# ==========================================
# FOG MODE APPLICATION
# ==========================================

app = FastAPI(
    title="FOG MODE API",
    description="Smart Train Connection Monitoring and Alert System",
    version="1.0.0"
)


# ==========================================
# JOURNEY REQUEST MODEL
# ==========================================

class JourneyRequest(BaseModel):

    scheduled_arrival_minutes: float = Field(ge=0)
    connecting_train_departure_minutes: float = Field(ge=0)
    transfer_time_minutes: float = Field(ge=0)

    reported_delay_minutes: float = Field(ge=0)
    data_age_seconds: float = Field(ge=0)


# ==========================================
# HEALTH CHECK
# ==========================================

@app.get("/")
def home():

    return {
        "application": "FOG MODE",
        "status": "running",
        "message": "Smart Train Connection Monitoring API is active"
    }


# ==========================================
# JOURNEY ANALYSIS API
# ==========================================

@app.post("/analyze-journey")
def analyze_journey(journey: JourneyRequest):

    # 1. Estimate train arrival

    arrival = estimate_arrival(
        journey.scheduled_arrival_minutes,
        journey.reported_delay_minutes,
        journey.data_age_seconds
    )

    # 2. Calculate connection slack

    slack = calculate_connection_slack(
        journey.connecting_train_departure_minutes,
        arrival["conservative_arrival"],
        journey.transfer_time_minutes
    )

    # 3. Assess connection risk

    risk = assess_connection_risk(slack)

    # 4. Return complete analysis

    return {

        "application": "FOG MODE",

        "arrival_analysis": arrival,

        "connection_analysis": {
            "connection_slack_minutes": slack,
            "risk": risk
        },

        "recommendation": (
            "Connection is safe."
            if risk == "SAFE"
            else
            "Connection is at risk. Monitor closely."
            if risk == "AT_RISK"
            else
            "Connection may be missed. Check alternatives."
        )

    }