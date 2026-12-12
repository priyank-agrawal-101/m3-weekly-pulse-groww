# Private evaluation workflow

The CLI is the evaluation runner:

```
groww-pulse eval-candidates EXECUTION_ID --themes data/analyzed/themes.json \
  data/analyzed/evaluation-candidates.json --size 40
groww-pulse evaluate data/analyzed/evaluation-candidates.json \
  --themes data/analyzed/themes.json \
  --assignments data/analyzed/ANALYSIS_ID/assignments.jsonl \
  --output data/analyzed/evaluation-result.json
```

Candidates are real sanitized source reviews, with null labels until human review.
Keep datasets/predictions/results under ignored `data/analyzed`, not in this source
directory. See `docs/evaluation.md` for labels, split separation, scoring rubrics,
thresholds, baseline comparison and known limitations. Deterministic tests live in
`tests/test_analysis.py`; their synthetic model responses are not evaluation data.
