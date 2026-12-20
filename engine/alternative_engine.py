import json
from pathlib import Path
from math import isfinite


# =====================================================
# CONFIGURATION
# =====================================================

DATA_FILE = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "alternative_trains.json"
)

DEFAULT_MAX_RESULTS = 5


# =====================================================
# DATA LOADER
# =====================================================

def load_alternative_trains():
    """
    Load and validate alternative train dataset.
    """

    if not DATA_FILE.exists():
        raise FileNotFoundError(
            f"Alternative train dataset not found: {DATA_FILE}"
        )

    with open(DATA_FILE, "r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, dict):
        raise ValueError("Invalid train dataset format.")

    trains = data.get("trains")

    if not isinstance(trains, list):
        raise ValueError("'trains' must be a list.")

    validated_trains = []
    train_numbers = set()

    required_fields = [
        "train_number",
        "train_name",
        "departure_minutes",
        "arrival_minutes"
    ]

    for train in trains:

        if not isinstance(train, dict):
            raise ValueError("Invalid train record.")

        for field in required_fields:
            if field not in train:
                raise ValueError(
                    f"Missing train field: {field}"
                )

        number = str(train["train_number"]).strip()
        name = str(train["train_name"]).strip()

        if not number or not name:
            raise ValueError("Train number and name cannot be empty.")

        if number in train_numbers:
            raise ValueError(
                f"Duplicate train number: {number}"
            )

        departure = validate_minutes(
            train["departure_minutes"],
            "departure_minutes"
        )

        arrival = validate_minutes(
            train["arrival_minutes"],
            "arrival_minutes"
        )

        if arrival < departure:
            raise ValueError(
                f"Arrival cannot precede departure for train {number}."
            )

        validated_trains.append({
            "train_number": number,
            "train_name": name,
            "departure_minutes": departure,
            "arrival_minutes": arrival
        })

        train_numbers.add(number)

    return validated_trains


# =====================================================
# INPUT VALIDATION
# =====================================================

def validate_minutes(value, field_name):
    """
    Validate numeric minute values.
    """

    if isinstance(value, bool):
        raise ValueError(
            f"{field_name} must be numeric."
        )

    try:
        value = float(value)

    except (TypeError, ValueError):
        raise ValueError(
            f"{field_name} must be numeric."
        )

    if not isfinite(value) or value < 0:
        raise ValueError(
            f"{field_name} must be a finite non-negative number."
        )

    return value


# =====================================================
# ALTERNATIVE TRAIN INTELLIGENCE V2.0
# =====================================================

def recommend_alternative_trains(
    estimated_arrival,
    transfer_time,
    original_departure,
    current_time=0,
    original_train_number=None,
    max_results=DEFAULT_MAX_RESULTS
):
    """
    Find, evaluate and rank alternative connecting trains.

    All time values must use the same simulated minute reference.

    Parameters:
        estimated_arrival:
            Estimated arrival of the first train.

        transfer_time:
            Required passenger transfer time.

        original_departure:
            Original connecting train departure.

        current_time:
            Current simulated time.

        original_train_number:
            Original connecting train number.

        max_results:
            Maximum number of recommended alternatives.

    Returns:
        Dictionary containing recommendations,
        rejected trains and analysis summary.
    """

    estimated_arrival = validate_minutes(
        estimated_arrival,
        "estimated_arrival"
    )

    transfer_time = validate_minutes(
        transfer_time,
        "transfer_time"
    )

    original_departure = validate_minutes(
        original_departure,
        "original_departure"
    )

    current_time = validate_minutes(
        current_time,
        "current_time"
    )

    if isinstance(max_results, bool) or not isinstance(
        max_results, int
    ):
        raise ValueError(
            "max_results must be a positive integer."
        )

    if max_results <= 0:
        raise ValueError(
            "max_results must be greater than zero."
        )

    # -------------------------------------------------
    # LOAD DATA
    # -------------------------------------------------

    trains = load_alternative_trains()

    # -------------------------------------------------
    # CALCULATE EARLIEST FEASIBLE DEPARTURE
    # -------------------------------------------------

    effective_arrival = max(
        estimated_arrival,
        current_time
    )

    earliest_feasible_departure = (
        effective_arrival + transfer_time
    )

    recommendations = []
    rejected_trains = []

    original_train_number = (
        str(original_train_number).strip()
        if original_train_number is not None
        else None
    )

    # -------------------------------------------------
    # ANALYZE EACH TRAIN
    # -------------------------------------------------

    for train in trains:

        departure = train["departure_minutes"]

        # Exclude original connecting train.
        if original_train_number is not None:

            if train["train_number"] == original_train_number:
                continue

        else:

            # Backward compatibility with the old function.
            if departure == original_departure:
                continue

        available_transfer_time = (
            departure - effective_arrival
        )

        remaining_slack = (
            departure - earliest_feasible_departure
        )

        candidate = {
            **train,

            "available_transfer_minutes": round(
                available_transfer_time, 2
            ),

            "required_transfer_minutes": transfer_time,

            "remaining_slack_minutes": round(
                remaining_slack, 2
            ),

            "is_feasible": remaining_slack >= 0
        }

        # -------------------------------------------------
        # FEASIBLE TRAIN
        # -------------------------------------------------

        if departure > current_time and remaining_slack >= 0:

            candidate["recommendation_status"] = "RECOMMENDED"

            candidate["reason"] = (
                "Passenger has sufficient time to reach this train."
            )

            recommendations.append(candidate)

        # -------------------------------------------------
        # REJECTED TRAIN
        # -------------------------------------------------

        else:

            candidate["recommendation_status"] = "REJECTED"

            if departure <= current_time:

                candidate["reason"] = (
                    "Scheduled departure time has already passed."
                )

            else:

                candidate["reason"] = (
                    "Insufficient time for the required transfer."
                )

            rejected_trains.append(candidate)

    # -------------------------------------------------
    # RANK RECOMMENDATIONS
    # -------------------------------------------------

    recommendations.sort(
        key=lambda train: (
            train["departure_minutes"],
            -train["remaining_slack_minutes"]
        )
    )

    # Preserve complete recommendation count.
    total_feasible = len(recommendations)

    selected_recommendations = recommendations[:max_results]

    # -------------------------------------------------
    # GENERATE SUMMARY
    # -------------------------------------------------

    if selected_recommendations:

        status = "ALTERNATIVES_FOUND"

        message = (
            f"Found {total_feasible} feasible alternative train(s)."
        )

    else:

        status = "NO_ALTERNATIVES"

        message = (
            "No feasible alternative trains are currently available."
        )

    return {
        "status": status,

        "message": message,

        "simulation_mode": True,

        "time_reference": (
            "All times are relative to a common simulated minute reference."
        ),

        "estimated_arrival_minutes": estimated_arrival,

        "current_time_minutes": current_time,

        "transfer_time_minutes": transfer_time,

        "earliest_feasible_departure_minutes": (
            earliest_feasible_departure
        ),

        "original_train_number": original_train_number,

        "total_trains_evaluated": (
            len(trains) - (
                1 if original_train_number and any(
                    train["train_number"] == original_train_number
                    for train in trains
                ) else 0
            )
        ),

        "total_feasible_alternatives": total_feasible,

        "total_rejected_alternatives": len(rejected_trains),

        "recommendations": selected_recommendations,

        "rejected_trains": rejected_trains
    }


# =====================================================
# BACKWARD-COMPATIBLE FUNCTION
# =====================================================

def find_alternative_trains(
    estimated_arrival,
    transfer_time,
    original_departure
):
    """
    Backward-compatible interface.

    Returns only feasible alternative train records.
    """

    result = recommend_alternative_trains(
        estimated_arrival=estimated_arrival,
        transfer_time=transfer_time,
        original_departure=original_departure
    )

    return result["recommendations"]


# =====================================================
# LOCAL EXECUTION
# =====================================================

if __name__ == "__main__":

    result = recommend_alternative_trains(

        estimated_arrival=50,

        transfer_time=8,

        original_departure=45,

        current_time=40,

        original_train_number="12001",

        max_results=5
    )

    print("\n======================================")
    print("FOG MODE - ALTERNATIVE TRAIN INTELLIGENCE")
    print("======================================")

    print("\nStatus:", result["status"])

    print("Message:", result["message"])

    print(
        "Total trains evaluated:",
        result["total_trains_evaluated"]
    )

    print(
        "Feasible alternatives:",
        result["total_feasible_alternatives"]
    )

    print(
        "Rejected alternatives:",
        result["total_rejected_alternatives"]
    )

    print("\n========== RECOMMENDED TRAINS ==========")

    for index, train in enumerate(
        result["recommendations"], start=1
    ):

        print(f"\nRecommendation #{index}")

        print("Train:", train["train_name"])

        print("Train Number:", train["train_number"])

        print(
            "Departure:",
            train["departure_minutes"],
            "minutes"
        )

        print(
            "Remaining Slack:",
            train["remaining_slack_minutes"],
            "minutes"
        )

        print("Reason:", train["reason"])

    print("\n========== REJECTED TRAINS ==========")

    for train in result["rejected_trains"]:

        print(
            train["train_number"],
            "-",
            train["train_name"],
            "|",
            train["reason"]
        )

    print("\n======================================")