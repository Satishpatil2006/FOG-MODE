import json
from pathlib import Path


def find_alternative_trains(
    estimated_arrival,
    transfer_time,
    original_departure
):

    file_path = (
        Path(__file__).resolve().parent.parent
        / "data"
        / "alternative_trains.json"
    )

    with open(file_path, "r") as file:
        data = json.load(file)

    earliest_departure = (
        estimated_arrival + transfer_time
    )

    alternatives = []

    for train in data["trains"]:

        departure = train["departure_minutes"]

        # Exclude the original connecting train
        if departure == original_departure:
            continue

        # Find trains that can be reached in time
        if departure >= earliest_departure:

            alternatives.append(train)

    alternatives.sort(
        key=lambda train: train["departure_minutes"]
    )

    return alternatives


if __name__ == "__main__":

    alternatives = find_alternative_trains(
        estimated_arrival=50,
        transfer_time=8,
        original_departure=45
    )

    print("\n===== ALTERNATIVE TRAINS =====")

    if alternatives:

        for train in alternatives:

            print("\nTrain:", train["train_name"])
            print("Train Number:", train["train_number"])
            print(
                "Departure:",
                train["departure_minutes"],
                "minutes"
            )

    else:

        print("No suitable alternative trains found.")