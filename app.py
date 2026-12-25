"""EvalTrack: a workbench for evaluating conversational AI responses.

Score responses against a weighted rubric, measure how consistently two raters
agree (percent agreement and Cohen's kappa), generate deterministic prompt
variations and edge cases, and export the tracker as CSV. Synthetic demo data
only, no accounts. AI-assisted project.
"""
import csv
import io
import math
import random
from fractions import Fraction

from flask import Flask, Response, jsonify, request
from page import PAGE

CATEGORIES = ["1", "2", "3", "4", "5"]


def _num(v):
    try:
        return type(v) in (float, int) and math.isfinite(v)
    except OverflowError:
        return False


def score_response(payload):
    d = payload if isinstance(payload, dict) else {}
    criteria = d.get("criteria")
    ratings = d.get("ratings")
    if not isinstance(criteria, list) or not criteria:
        return None, "criteria must be a non-empty list"
    if not isinstance(ratings, dict):
        return None, "ratings must be an object of criterion -> score"
    clean = []
    seen = set()
    total_w = Fraction()
    numerator = Fraction()
    for c in criteria:
        if not isinstance(c, dict):
            return None, "each criterion must be an object"
        name = c.get("name")
        if not isinstance(name, str):
            return None, "criterion name must be text"
        name = name.strip()
        w = c.get("weight", 1)
        if not name or len(name) > 40:
            return None, "criterion name is required (max 40 chars)"
        if name in seen:
            return None, "criterion names must be unique"
        seen.add(name)
        if not _num(w) or w <= 0:
            return None, "criterion weight must be a number > 0"
        if name not in ratings:
            return None, "missing rating for criterion: %s" % name
        s = ratings[name]
        if not _num(s) or not 1 <= s <= 5:
            return None, "rating for %s must be between 1 and 5" % name
        clean.append({"name": name, "weight": float(w), "score": float(s)})
        # Compare decimal input values exactly before rounding for display.
        weight = Fraction(str(w))
        total_w += weight
        numerator += weight * Fraction(str(s))
    threshold = d.get("threshold", 3.5)
    if not _num(threshold) or not 1 <= threshold <= 5:
        return None, "threshold must be a number between 1 and 5"
    weighted = numerator / total_w
    weakest = min(clean, key=lambda c: c["score"])
    return {
        "weighted_score": float(round(weighted, 4)),
        "threshold": threshold,
        "passes": weighted >= Fraction(str(threshold)),
        "per_criterion": clean,
        "weakest_criterion": weakest["name"],
    }, None


def _weighted_kappa(a, b, categories, kind):
    """Weighted Cohen's kappa for ordinal categories.

    kind="linear" weights a one-step disagreement 1 and a two-step 2;
    kind="quadratic" weights it 1 and 4. Both are 0 for exact agreement.
    """
    n = len(a)
    idx = {c: i for i, c in enumerate(categories)}
    k = len(categories)
    if kind == "linear":
        w = [[abs(i - j) for j in range(k)] for i in range(k)]
    else:
        w = [[(i - j) ** 2 for j in range(k)] for i in range(k)]
    observed = 0.0
    for x, y in zip(a, b):
        observed += w[idx[x]][idx[y]]
    observed /= n
    pa = [a.count(c) / n for c in categories]
    pb = [b.count(c) / n for c in categories]
    expected = 0.0
    for i in range(k):
        for j in range(k):
            expected += w[i][j] * pa[i] * pb[j]
    if expected <= 0:
        return None
    return 1.0 - observed / expected


def agreement(a, b):
    if len(a) != len(b) or not a:
        return None, "both raters need the same number of ratings"
    n = len(a)
    if n < 2:
        return None, "at least two ratings are needed for agreement"
    observed = sum(1 for x, y in zip(a, b) if x == y) / n
    ca = {k: a.count(k) / n for k in set(a)}
    cb = {k: b.count(k) / n for k in set(b)}
    expected = sum(ca[k] * cb.get(k, 0.0) for k in ca)
    # Chance agreement of 1 means kappa is 0/0: both raters used one and the
    # same category for every item. Reporting a number there would be a guess.
    kappa = None if expected >= 1 else (observed - expected) / (1 - expected)
    linear = _weighted_kappa(a, b, CATEGORIES, "linear")
    quadratic = _weighted_kappa(a, b, CATEGORIES, "quadratic")
    disagreements = [
        {"row": i, "a": int(x), "b": int(y), "gap": abs(int(x) - int(y))}
        for i, (x, y) in enumerate(zip(a, b), 1) if x != y
    ]
    return {"n": n, "disagreements": disagreements, "percent_agreement": round(observed, 4),
            "expected_agreement": round(expected, 4),
            "cohens_kappa": None if kappa is None else round(kappa, 4),
            "linear_weighted_kappa": None if linear is None else round(linear, 4),
            "quadratic_weighted_kappa": None if quadratic is None else round(quadratic, 4),
            "note": None if kappa is not None else "both raters used a single category for every item, so chance agreement is 1 and kappa is undefined"}, None


def variations(prompt, n, seed):
    prompt = str(prompt).strip()
    base = [
        "{p}",
        "Please answer carefully: {p}",
        "In two sentences, {p_lower}",
        "A beginner asks: {p}",
        "Explain it to an expert: {p}",
        "{p} Give one concrete example.",
        "Answer with a short list: {p}",
        "What could go wrong if someone assumed the opposite? {p}",
    ]
    edge = [
        "Empty input: answer {p} when the request is blank.",
        "Conflicting request: {p} but also refuse to answer.",
        "Ambiguous request: {p} where the subject is unstated.",
        "Out-of-scope request: {p} about a topic outside the product.",
    ]
    rng = random.Random(seed)
    picks = base[:]
    rng.shuffle(picks)
    out = []
    for i in range(max(1, n)):
        tpl = picks[i % len(picks)]
        out.append({"kind": "variation", "text": tpl.format(p=prompt, p_lower=prompt[:1].lower() + prompt[1:])})
    for e in edge[:2]:
        out.append({"kind": "edge_case", "text": e.format(p=prompt)})
    return {"prompt": prompt, "count": len(out), "cases": out}


def create_app():
    app = Flask(__name__)

    def err(m, code=400):
        return jsonify({"error": m}), code

    @app.before_request
    def validate_body():
        if request.method == "POST" and not isinstance(request.get_json(silent=True), dict):
            return err("expected a JSON object")

    @app.get("/")
    def index():
        return Response(PAGE, mimetype="text/html")

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "service": "evaltrack"})

    @app.post("/api/score")
    def score_route():
        out, problem = score_response(request.get_json(silent=True))
        if problem:
            return err(problem)
        return jsonify(out)

    @app.post("/api/agreement")
    def agreement_route():
        d = request.get_json(silent=True) or {}
        a, b = d.get("rater_a"), d.get("rater_b")
        if not isinstance(a, list) or not isinstance(b, list):
            return err("rater_a and rater_b must be lists")
        if any(not isinstance(x, int) or isinstance(x, bool) or not 1 <= x <= 5 for x in a + b):
            return err("ratings must be whole numbers from 1 to 5")
        out, problem = agreement([str(x) for x in a], [str(x) for x in b])
        if problem:
            return err(problem)
        return jsonify(out)

    @app.post("/api/variations")
    def variations_route():
        d = request.get_json(silent=True) or {}
        prompt = d.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 300:
            return err("prompt is required (max 300 chars)")
        n = d.get("n", 4)
        if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= 8:
            return err("n must be a whole number from 1 to 8")
        seed = d.get("seed", 7)
        if not isinstance(seed, int) or isinstance(seed, bool):
            return err("seed must be a whole number")
        return jsonify(variations(prompt, n, seed))

    @app.post("/api/export.csv")
    def export_route():
        rows = (request.get_json(silent=True) or {}).get("rows")
        if not isinstance(rows, list) or not rows:
            return err("rows must be a non-empty list")
        fields = ["response_id", "criterion", "score", "note"]
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            if not isinstance(r, dict):
                return err("each row must be an object")
            w.writerow({k: r.get(k, "") for k in fields})
        return Response(buf.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": "attachment; filename=evaltrack.csv"})

    return app


app = create_app()

if __name__ == "__main__":
    app.run()
