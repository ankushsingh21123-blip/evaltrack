# EvalTrack

A small workbench for evaluating conversational AI responses, built for a conversational AI evaluator role.

Three things a response evaluator does all day, in one place:

1. **Rubric scoring.** Give a set of criteria with weights and a score from 1 to 5 for each. EvalTrack returns the weighted score, whether it clears the pass threshold, and which criterion dragged it down.
2. **Rater agreement.** Paste two raters' score series and get percent agreement plus Cohen's kappa, so you can see whether two people are applying the same rubric or drifting apart. Scores are on an ordered 1-to-5 scale, so the unweighted kappa is reported beside linear and quadratic weighted kappa: the weighted forms give partial credit for a one-point gap instead of scoring it as no agreement at all.
3. **Prompt variations.** Generate rephrased versions of a prompt plus edge cases (blank input, conflicting instruction, ambiguity, out-of-scope) to test whether a response holds up beyond the happy path.

CSV export turns a batch of scored rows into a tracker file.

## API

- `GET /api/health`
- `POST /api/score` - `{"criteria":[{"name","weight"}], "ratings":{"name":1-5}, "threshold":3.5}`
- `POST /api/agreement` - `{"rater_a":[1-5...], "rater_b":[1-5...]}` returns `percent_agreement`, `expected_agreement`, `cohens_kappa`, `linear_weighted_kappa`, `quadratic_weighted_kappa`. At least two ratings are required, and kappa is `null` with a note when both raters used a single category throughout.
- `POST /api/variations` - `{"prompt","n":1-8,"seed"}` returns deterministic variations plus two edge cases
- `POST /api/export.csv` - `{"rows":[{response_id,criterion,score,note}]}` returns a CSV download

## Run locally

```
pip install flask pytest
python -m pytest -q      # 24 tests
python app.py
```

## Notes

Standard library only for the maths (`csv`, `random`, `io`). Flask API with a single-page frontend at `/`. Synthetic demo data, no accounts, no tracking. AI-assisted project.

The verdict compares the weighted result with the threshold before rounding the displayed score. The agreement report identifies each mismatched row and its rating gap. Score a response to download the criterion scores as CSV. Use synthetic inputs in the public demo.
