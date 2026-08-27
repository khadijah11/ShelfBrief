# Final Evaluation Report

## Configuration snapshot

| Setting | Value |
| --- | --- |
| Embedding model | TBD |
| Generation model | TBD |
| RAGAS judge model | `gemini-3.6-flash` |
| DeepEval judge model | `gemini-3.6-flash` |
| Retrieval k | TBD |
| Chunker | TBD |
| Similarity / refusal threshold | TBD |
| Golden fixture count | 16 |

---

# Retrieval evaluation

## Golden recall@k

| Metric | Overall | Long-document subset |
| --- | --- | --- |
| Recall@3 | **15/15** | TBD |
| Recall@5 | **15/15** | TBD |

---

## Framework scoring

| Framework | Metric | Rows | Mean |
| --- | --- | --- | --- |
| RAGAS | Context Recall | **16/16** | **1.0000** |
| DeepEval | Contextual Recall | **16/16** | **0.9375** |

### Framework comparison

Both frameworks completed evaluation on 100% of the same 16 golden
fixtures.

- RAGAS and DeepEval agreed on **15/16 rows**.
- The frameworks disagreed on **q-009**:
  - RAGAS: **1.0**
  - DeepEval: **0.0**

This disagreement reflects a difference in framework/judge interpretation
of the fixture rather than an incomplete evaluation run.

---

# Generation evaluation

## Faithfulness

| Framework | Metric | Rows scored | Refused rows skipped | Mean |
| --- | --- | --- | --- | --- |
| RAGAS | Faithfulness | TBD | TBD | TBD |
| DeepEval | Faithfulness | TBD | TBD | TBD |

---

# Failure taxonomy

| Category | Count | Description |
| --- | --- | --- |
| retrieval | TBD | Retrieval failed to provide sufficient supporting context. |
| generation | TBD | Supporting context was available, but the generated answer was unsupported or incorrect. |
| both | TBD | Retrieval and generation both contributed to the failure. |
| refuse_correct | TBD | The system correctly refused because the answer was not supported by the corpus. |

**Primary bottleneck:** TBD

**One-component fix:** TBD

See `reports/bottleneck.md` for the full analysis and before/after results.

---

# What a green demo would have hidden

A successful demo can hide evaluation differences that only appear when
every golden fixture is scored systematically.

In this evaluation:

- RAGAS and DeepEval produced different results for `q-009` despite both
  completing the same 16-fixture evaluation.
- TBD: add faithfulness/failure-taxonomy finding.
- TBD: add the primary bottleneck finding.

The final evaluation therefore reports both retrieval coverage and
generation faithfulness rather than relying on a small number of manually
successful examples.

---

# Cost evaluation

## Preflight estimate

| Item | Estimated cost |
| --- | --- |
| Evaluation run | TBD |
| Cost cap | TBD |

## Actual cost

| Item | Actual cost |
| --- | --- |
| Retrieval evaluation | TBD |
| Generation evaluation | TBD |
| Total | TBD |

---

# Harness outputs and integrity

The following output files were produced by the evaluation harness.

| File | Purpose | SHA256 |
| --- | --- | --- |
| `runs/eval-a-dataset.json` | Retrieval evaluation dataset | TBD |
| `runs/eval-a-ragas.json` | RAGAS Context Recall results | TBD |
| `runs/eval-a-deepeval.json` | DeepEval Contextual Recall results | TBD |
| `runs/eval-b-dataset.json` | Generation evaluation dataset | TBD |
| `runs/eval-b-ragas.json` | RAGAS Faithfulness results | TBD |
| `runs/eval-b-deepeval.json` | DeepEval Faithfulness results | TBD |

Hashes were generated from the final committed `runs/` files.

---

# Final result

TBD after:

1. Faithfulness evaluation completes.
2. Every failure is classified.
3. One primary bottleneck is selected.
4. One-component fix is implemented.
5. The full final evaluation is rerun.
6. Final output hashes and cost values are recorded.