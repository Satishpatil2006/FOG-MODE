import json

import pytest

from engine.alternative_engine import (
    load_alternative_trains,
    recommend_alternative_trains,
    find_alternative_trains
)


# =====================================================
# DATASET TESTS
# =====================================================

def test_dataset_contains_20_trains():

    trains = load_alternative_trains()

    assert len(trains) == 20


def test_train_numbers_are_unique():

    trains = load_alternative_trains()

    numbers = [
        train["train_number"]
        for train in trains
    ]

    assert len(numbers) == len(set(numbers))


# =====================================================
# RECOMMENDATION TESTS
# =====================================================

def test_alternatives_are_ranked_by_departure():

    result = recommend_alternative_trains(
        estimated_arrival=50,
        transfer_time=8,
        original_departure=60,
        current_time=40,
        original_train_number="12001"
    )

    departures = [
        train["departure_minutes"]
        for train in result["recommendations"]
    ]

    assert departures == sorted(departures)


def test_original_train_is_excluded():

    result = recommend_alternative_trains(
        estimated_arrival=50,
        transfer_time=8,
        original_departure=60,
        current_time=40,
        original_train_number="12001"
    )

    numbers = [
        train["train_number"]
        for train in result["recommendations"]
    ]

    assert "12001" not in numbers


def test_feasible_train_has_positive_or_zero_slack():

    result = recommend_alternative_trains(
        estimated_arrival=50,
        transfer_time=8,
        original_departure=60,
        current_time=40,
        original_train_number="12001"
    )

    for train in result["recommendations"]:

        assert train["remaining_slack_minutes"] >= 0

        assert train["is_feasible"] is True


def test_recommendation_limit_is_respected():

    result = recommend_alternative_trains(
        estimated_arrival=50,
        transfer_time=8,
        original_departure=60,
        current_time=40,
        original_train_number="12001",
        max_results=3
    )

    assert len(result["recommendations"]) == 3


# =====================================================
# REJECTION TESTS
# =====================================================

def test_departed_and_infeasible_trains_are_rejected(
    tmp_path,
    monkeypatch
):

    from engine import alternative_engine

    dataset = {
        "trains": [
            {
                "train_number": "10001",
                "train_name": "Departed Train",
                "departure_minutes": 40,
                "arrival_minutes": 100
            },
            {
                "train_number": "10002",
                "train_name": "Infeasible Train",
                "departure_minutes": 65,
                "arrival_minutes": 125
            },
            {
                "train_number": "10003",
                "train_name": "Feasible Train",
                "departure_minutes": 80,
                "arrival_minutes": 140
            }
        ]
    }

    file_path = tmp_path / "trains.json"

    file_path.write_text(
        json.dumps(dataset),
        encoding="utf-8"
    )

    monkeypatch.setattr(
        alternative_engine,
        "DATA_FILE",
        file_path
    )

    result = recommend_alternative_trains(
        estimated_arrival=60,
        transfer_time=10,
        original_departure=50,
        current_time=50,
        original_train_number="ORIGINAL"
    )

    assert result["total_feasible_alternatives"] == 1

    assert result["total_rejected_alternatives"] == 2

    rejected_reasons = {
        train["train_number"]: train["reason"]
        for train in result["rejected_trains"]
    }

    assert "already passed" in rejected_reasons["10001"]

    assert "Insufficient time" in rejected_reasons["10002"]


def test_no_alternatives_available(
    tmp_path,
    monkeypatch
):

    from engine import alternative_engine

    dataset = {
        "trains": [
            {
                "train_number": "10001",
                "train_name": "Old Train",
                "departure_minutes": 30,
                "arrival_minutes": 90
            }
        ]
    }

    file_path = tmp_path / "trains.json"

    file_path.write_text(
        json.dumps(dataset),
        encoding="utf-8"
    )

    monkeypatch.setattr(
        alternative_engine,
        "DATA_FILE",
        file_path
    )

    result = recommend_alternative_trains(
        estimated_arrival=50,
        transfer_time=10,
        original_departure=30,
        current_time=40,
        original_train_number="ORIGINAL"
    )

    assert result["status"] == "NO_ALTERNATIVES"

    assert result["total_feasible_alternatives"] == 0

    assert len(result["recommendations"]) == 0


# =====================================================
# INPUT VALIDATION TESTS
# =====================================================

@pytest.mark.parametrize(
    "value",
    [-1, float("inf"), float("nan")]
)
def test_invalid_estimated_arrival_is_rejected(value):

    with pytest.raises(ValueError):

        recommend_alternative_trains(
            estimated_arrival=value,
            transfer_time=8,
            original_departure=60
        )


def test_negative_transfer_time_is_rejected():

    with pytest.raises(ValueError):

        recommend_alternative_trains(
            estimated_arrival=50,
            transfer_time=-5,
            original_departure=60
        )


def test_invalid_max_results_is_rejected():

    with pytest.raises(ValueError):

        recommend_alternative_trains(
            estimated_arrival=50,
            transfer_time=8,
            original_departure=60,
            max_results=0
        )


# =====================================================
# BACKWARD COMPATIBILITY TEST
# =====================================================

def test_old_function_still_works():

    result = find_alternative_trains(
        estimated_arrival=50,
        transfer_time=8,
        original_departure=60
    )

    assert isinstance(result, list)

    assert len(result) > 0