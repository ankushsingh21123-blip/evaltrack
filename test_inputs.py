import pytest
from app import app


@pytest.mark.parametrize("route", ["agreement", "score", "variations", "export.csv"])
def test_array_payload_returns_client_error(route):
    response = app.test_client().post("/api/" + route, json=[1])
    assert response.status_code == 400
    assert response.is_json


def test_duplicate_weights_cannot_double_count_a_rating():
    criterion = {"name": "accuracy", "weight": 1}
    response = app.test_client().post("/api/score", json={
        "criteria": [criterion, criterion], "ratings": {"accuracy": 4}
    })
    assert response.status_code == 400


@pytest.mark.parametrize("first,second", [(0.1, 0.2), (5e307, 1e308)])
def test_equal_threshold_passes_even_with_decimal_or_large_weights(first, second):
    response = app.test_client().post("/api/score", json={
        "criteria": [{"name": "x", "weight": first}, {"name": "y", "weight": second}],
        "ratings": {"x": 5, "y": 2}, "threshold": 3
    })
    assert response.status_code == 200
    assert response.json["weighted_score"] == 3
    assert response.json["passes"] is True


@pytest.mark.parametrize("weight", [float("nan"), float("inf"), 10**400])
def test_unrepresentable_weights_are_rejected(weight):
    response = app.test_client().post("/api/score", json={
        "criteria": [{"name": "x", "weight": weight}], "ratings": {"x": 5}
    })
    assert response.status_code == 400


def test_comparison_locates_disagreements_in_original_order():
    response = app.test_client().post("/api/agreement", json={
        "rater_a": [1, 4, 3, 5], "rater_b": [1, 1, 3, 4]
    })
    assert response.json["disagreements"] == [
        {"row": 2, "a": 4, "b": 1, "gap": 3},
        {"row": 4, "a": 5, "b": 4, "gap": 1},
    ]
    assert response.json["percent_agreement"] == 0.5
