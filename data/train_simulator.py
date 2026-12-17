import random


def generate_train_status(scenario="normal"):

    if scenario == "normal":
        return {
            "train": "Train A",
            "delay_minutes": 0,
            "data_age_seconds": 20
        }

    elif scenario == "moderate_delay":
        return {
            "train": "Train A",
            "delay_minutes": 5,
            "data_age_seconds": 30
        }

    elif scenario == "heavy_delay":
        return {
            "train": "Train A",
            "delay_minutes": 20,
            "data_age_seconds": 25
        }

    elif scenario == "unstable_feed":
        return {
            "train": "Train A",
            "delay_minutes": random.choice([0, 2, 15, 1, 18]),
            "data_age_seconds": random.choice([20, 40, 180, 300])
        }

    else:
        raise ValueError("Unknown train scenario")


if __name__ == "__main__":

    scenarios = [
        "normal",
        "moderate_delay",
        "heavy_delay",
        "unstable_feed"
    ]

    for scenario in scenarios:

        status = generate_train_status(scenario)

        print(f"\nScenario: {scenario}")
        print(status)