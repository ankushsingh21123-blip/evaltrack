import pytest
from app import create_app

CRITERIA = [{"name": "relevance", "weight": 2}, {"name": "clarity", "weight": 1},
            {"name": "accuracy", "weight": 1}]


@pytest.fixture
def c():
    return create_app().test_client()


def test_health_and_page(c):
    assert c.get("/api/health").json["service"] == "evaltrack"
    assert b"EvalTrack" in c.get("/").data


def test_weighted_score_math(c):
    d = c.post("/api/score", json={"criteria": CRITERIA,
                                   "ratings": {"relevance": 5, "clarity": 3, "accuracy": 1}}).json
    assert d["weighted_score"] == pytest.approx((2 * 5 + 1 * 3 + 1 * 1) / 4, abs=1e-6)
    assert d["passes"] is True
    assert d["weakest_criterion"] == "accuracy"


def test_threshold_fail(c):
    d = c.post("/api/score", json={"criteria": CRITERIA, "threshold": 4.9,
                                   "ratings": {"relevance": 4, "clarity": 4, "accuracy": 3}}).json
    assert d["passes"] is False


def test_score_validation(c):
    assert c.post("/api/score", json={}).status_code == 400
    assert c.post("/api/score", json={"criteria": CRITERIA, "ratings": {"relevance": 5}}).status_code == 400
    assert c.post("/api/score", json={"criteria": CRITERIA,
                                      "ratings": {"relevance": 9, "clarity": 3, "accuracy": 3}}).status_code == 400


def test_perfect_agreement_gives_kappa_one(c):
    d = c.post("/api/agreement", json={"rater_a": [1, 2, 3, 4, 5], "rater_b": [1, 2, 3, 4, 5]}).json
    assert d["percent_agreement"] == 1.0
    assert d["cohens_kappa"] == 1.0


def test_kappa_known_example(c):
    a = [1, 1, 2, 2, 3, 3, 4, 4]
    b = [1, 1, 2, 2, 3, 4, 4, 3]
    d = c.post("/api/agreement", json={"rater_a": a, "rater_b": b}).json
    assert d["percent_agreement"] == pytest.approx(0.75, abs=1e-6)
    assert d["cohens_kappa"] == pytest.approx(0.6667, abs=1e-3)


def test_agreement_validation(c):
    assert c.post("/api/agreement", json={"rater_a": [1, 2], "rater_b": [1]}).status_code == 400
    assert c.post("/api/agreement", json={"rater_a": [1, 7], "rater_b": [1, 2]}).status_code == 400


def test_variations_are_deterministic_and_include_edge_cases(c):
    p = {"prompt": "Summarise the refund policy", "n": 4, "seed": 3}
    a = c.post("/api/variations", json=p).json
    b = c.post("/api/variations", json=p).json
    assert a == b
    assert a["count"] == 6
    assert sum(1 for x in a["cases"] if x["kind"] == "edge_case") == 2
    assert c.post("/api/variations", json={"prompt": "", "n": 4}).status_code == 400


def test_csv_export(c):
    r = c.post("/api/export.csv", json={"rows": [
        {"response_id": "r1", "criterion": "clarity", "score": 4, "note": "clear"},
        {"response_id": "r2", "criterion": "accuracy", "score": 2, "note": "wrong price"}]})
    assert r.status_code == 200
    body = r.data.decode()
    assert body.splitlines()[0] == "response_id,criterion,score,note"
    assert "wrong price" in body
    assert c.post("/api/export.csv", json={"rows": []}).status_code == 400


def test_adjacent_disagreement_is_not_zero_agreement(c):
    a = [1, 2, 3, 4, 5] * 10
    b = [2, 3, 4, 5, 5] * 10
    d = c.post("/api/agreement", json={"rater_a": a, "rater_b": b}).json
    assert d["cohens_kappa"] == pytest.approx(0.0, abs=1e-6)
    assert d["linear_weighted_kappa"] == pytest.approx(0.5, abs=1e-6)
    assert d["quadratic_weighted_kappa"] == pytest.approx(0.8, abs=1e-6)


def test_single_rating_is_rejected(c):
    assert c.post("/api/agreement", json={"rater_a": [3], "rater_b": [3]}).status_code == 400


def test_constant_raters_give_undefined_kappa(c):
    d = c.post("/api/agreement", json={"rater_a": [3, 3, 3], "rater_b": [3, 3, 3]}).json
    assert d["percent_agreement"] == 1.0
    assert d["cohens_kappa"] is None
    assert "undefined" in d["note"]


def test_string_ratings_are_rejected(c):
    assert c.post("/api/agreement", json={"rater_a": ["1", "2"], "rater_b": ["1", "2"]}).status_code == 400
