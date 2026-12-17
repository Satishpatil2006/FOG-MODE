from data.train_simulator import generate_train_status

from engine.arrival_estimator import estimate_arrival

from engine.risk_engine import (
    calculate_connection_slack,
    assess_connection_risk
)

from engine.alert_engine import AlertManager

from engine.alternative_engine import find_alternative_trains


# ==========================================
# JOURNEY CONFIGURATION
# ==========================================

SCHEDULED_ARRIVAL = 30
CONNECTING_TRAIN_DEPARTURE = 45
TRANSFER_TIME = 8


# ==========================================
# FOG MODE MONITORING ENGINE
# ==========================================

def run_fog_mode():

    print("\n" + "=" * 50)
    print("             FOG MODE")
    print("       SMART TRAIN CONNECTION SYSTEM")
    print("=" * 50)

    # One alert manager for the complete journey
    alert_manager = AlertManager()

    # Simulated incoming train updates
    scenarios = [
        "normal",
        "moderate_delay",
        "moderate_delay",
        "moderate_delay",
        "heavy_delay",
        "heavy_delay",
        "normal"
    ]

    # Process each update for the same journey
    for update_number, scenario in enumerate(scenarios, start=1):

        print("\n" + "-" * 50)
        print(f" JOURNEY UPDATE {update_number}")
        print("-" * 50)

        # 1. Retrieve train status
        train_status = generate_train_status(scenario)

        # 2. Estimate arrival
        arrival = estimate_arrival(
            SCHEDULED_ARRIVAL,
            train_status["delay_minutes"],
            train_status["data_age_seconds"]
        )

        # 3. Calculate connection slack
        slack = calculate_connection_slack(
            CONNECTING_TRAIN_DEPARTURE,
            arrival["conservative_arrival"],
            TRANSFER_TIME
        )

        # 4. Assess connection risk
        risk = assess_connection_risk(slack)

        # 5. Evaluate alert state
        alert = alert_manager.evaluate(risk)

        # 6. Display train information
        print("\nTRAIN INFORMATION")

        print("Train:", train_status["train"])
        print("Reported Delay:", train_status["delay_minutes"], "minutes")
        print("Data Age:", train_status["data_age_seconds"], "seconds")

        # 7. Display arrival estimation
        print("\nARRIVAL ESTIMATION")

        print("Estimated Arrival:", arrival["estimated_arrival"])
        print("Uncertainty Buffer:", arrival["uncertainty_buffer"])
        print("Confidence:", arrival["confidence"])
        print("Stale Update:", arrival["is_stale"])

        # 8. Display connection analysis
        print("\nCONNECTION ANALYSIS")

        print("Connection Slack:", slack, "minutes")
        print("Risk:", risk)

        # 9. Display alert information
        print("\nALERT MANAGEMENT")

        print("Current State:", alert["state"])
        print("Warning Count:", alert["warning_count"])
        print("Notification:", alert["notification"])

        # 10. Recommend alternative trains
        if risk in ["AT_RISK", "CRITICAL"]:

            alternatives = find_alternative_trains(
                estimated_arrival=arrival["conservative_arrival"],
                transfer_time=TRANSFER_TIME,
                original_departure=CONNECTING_TRAIN_DEPARTURE
            )

            print("\nALTERNATIVE TRAINS")

            if alternatives:

                for train in alternatives:

                    print(
                        f'{train["train_name"]} '
                        f'({train["train_number"]}) - '
                        f'Departure: {train["departure_minutes"]} minutes'
                    )

            else:
                print("No suitable alternative trains found.")

        print("\n" + "=" * 50)

    print("\nFOG MODE JOURNEY MONITORING COMPLETED")
    print("=" * 50)


# ==========================================
# APPLICATION ENTRY POINT
# ==========================================

if __name__ == "__main__":
    run_fog_mode()
