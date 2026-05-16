# Eval Baseline Report (Prompt 39)

**Date:** 2026-05-16  
**Mode:** mock LLM (`DeterministicMockLLM`)  
**Dataset:** `eval-data/golden/` (122 examples)

## Committed baseline

**Path:** `eval-data/baselines/baseline-golden-dev.json`

| Metric | Value |
|--------|-------|
| routing_accuracy | 0.607 |
| pass_rate | 0.557 |
| ece | 0.143 |
| mean_latency_ms | ~4.0 |

Label: **development baseline** — not production quality claims.

## Regression gate

```bash
python -m strata.eval gate \
  --dataset eval-data/golden/ \
  --baseline eval-data/baselines/baseline-golden-dev.json
```

Thresholds (defaults):

- routing_accuracy: −2 pp from baseline
- pass_rate: −2 pp from baseline
- ECE: +0.03 from baseline
- latency ratio: +30% (when baseline includes ratios)

## Updating a baseline

1. Run `python -m strata.eval run --dataset eval-data/golden/ --output /tmp/report.json`
2. Review metrics and intentional quality changes
3. `python -m strata.eval baseline set /tmp/report.json`
4. Commit the updated JSON with a note in CHANGELOG

Do **not** update the baseline to hide regressions.
