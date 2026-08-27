# Eval Day B — Bottleneck Analysis

> Determine whether the primary failure mode is retrieval, generation,
> both, or correct refusal.

## Evaluation summary

| Metric | Result |
| --- | --- |
| Golden recall@3 | **15/15** |
| Golden recall@5 | **15/15** |
| RAGAS faithfulness | **TBD — evaluation pending** |
| DeepEval faithfulness | **TBD — evaluation pending** |
| Generation rows evaluated | **TBD** |
| Refused rows skipped from faithfulness | **TBD** |

Faithfulness evaluation code has been implemented for both RAGAS and
DeepEval. Execution is currently pending because the available free-tier
LLM quotas were exhausted.

---

## Failure taxonomy

Each evaluation fixture is classified into exactly one category:

| ID | Classification | Reason |
| --- | --- | --- |
| q-001 | TBD | TBD |
| q-002 | TBD | TBD |
| q-003 | TBD | TBD |
| q-004 | TBD | TBD |
| q-005 | TBD | TBD |
| q-006 | TBD | TBD |
| q-007 | TBD | TBD |
| q-008 | TBD | TBD |
| q-009 | TBD | TBD |
| q-010 | TBD | TBD |
| q-011 | TBD | TBD |
| q-012 | TBD | TBD |
| q-013 | TBD | TBD |
| q-014 | TBD | TBD |
| q-015 | TBD | TBD |
| q-016 | TBD | TBD |

### Category counts

| Category | Count |
| --- | --- |
| retrieval | TBD |
| generation | TBD |
| both | TBD |
| refuse_correct | TBD |

---

## Primary bottleneck

**Primary bottleneck: TBD**

### Evidence

TBD after faithfulness evaluation and per-row failure classification.

Golden retrieval performance is **15/15** at both recall@3 and recall@5.
Therefore, subject to the final taxonomy, retrieval is not expected to be
the primary bottleneck under the golden-recall-first rule.

---

## One-component fix

**Component changed:** TBD

**Change:** TBD

**Why this component:** TBD

No other pipeline components were changed as part of this intervention.

---

## Before / after evaluation

| Metric | Before | After |
| --- | --- | --- |
| Golden recall@3 | TBD | TBD |
| Golden recall@5 | TBD | TBD |
| RAGAS context recall | 1.0000 | TBD |
| DeepEval contextual recall | 0.9375 | TBD |
| RAGAS faithfulness | TBD | TBD |
| DeepEval faithfulness | TBD | TBD |

### Result

TBD after implementing the one-component fix and rerunning the full final
evaluation.