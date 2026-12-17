from data.train_simulator import generate_train_status

from engine.arrival_estimator import estimate_arrival
from engine.risk_engine import (
    calculate_connection_slack,
    assess_connection_risk
)


def monitor_connection(scenario):

    # Journey information
    scheduled_arrival = 30
    connecting_train_departure = 45
    transfer_time = 8

    # Get simulated train status
    train_status = generate_train_status(scenario)

    # Estimate arrival using delay and data freshness
    arrival = estimate_arrival(
        scheduled_arrival,
        train_status["delay_minutes"],
        train_status["data_age_seconds"]
    )

    # Calculate conservative connection slack
    slack = calculate_connection_slack(
        connecting_train_departure,
        arrival["conservative_arrival"],
        transfer_time
    )

    risk = assess_connection_risk(slack)

    print("\n================================")
    print("          FOG MODE")
    print("================================")

    print("Scenario:", scenario)
    print("Train:", train_status["train"])

    print("Reported Delay:",
          train_status["delay_minutes"], "minutes")

    print("Data Age:",
          train_status["data_age_seconds"], "seconds")

    print("Estimated Arrival:",
          arrival["estimated_arrival"], "minutes")

    print("Uncertainty Buffer:",
          arrival["uncertainty_buffer"], "minutes")

    print("Data Confidence:",
          arrival["confidence"])

    print("Stale Update:",
          arrival["is_stale"])

    print("Connection Slack:", slack, "minutes")

    print("Connection Risk:", risk)

    print("================================")


if __name__ == "__main__":

    scenarios = [
        "normal",
        "moderate_delay",
        "heavy_delay",
        "unstable_feed"
    ]

    for scenario in scenarios:
        monitor_connection(scenario)