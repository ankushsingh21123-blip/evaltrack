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
