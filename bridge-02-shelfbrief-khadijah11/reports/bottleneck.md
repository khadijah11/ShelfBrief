# Eval Day B — Bottleneck Analysis

> Determine whether the primary failure mode is retrieval, generation,
> both, or correct refusal.

## Evaluation summary


| Metric                                 | Result                                                 |
| -------------------------------------- | ------------------------------------------------------ |
| Golden recall@3                        | **15/15**                                              |
| Golden recall@5                        | **15/15**                                              |
| RAGAS faithfulness                     | **1.0000 (15/15 scored rows)**                         |
| DeepEval faithfulness                  | **1.0000 (15/15 scored rows)**                         |
| Generation rows evaluated              | **16/16 fixtures** (dataset built for all golden rows) |
| Refused rows skipped from faithfulness | **1** (`q-009`)                                        |


Faithfulness was scored by both RAGAS and DeepEval on the same generation dataset (`runs/eval-b-dataset.json`) using judge `gemini-3.1-flash-lite`. Both frameworks skipped the refused row and scored the remaining 15 rows at **1.0**.

Golden-recall-first: overall recall@5 is **15/15**, which is above the Day-2 threshold of 0.55, so retrieval is not treated as the hidden bottleneck.

---



## Failure taxonomy

Each evaluation fixture is classified into exactly one category. Answerable rows with faithfulness **1.0** are labeled **pass** (not a failure). The four bottleneck labels are reserved for failures and for correct refusal.


| ID    | Classification | Reason                                                                                                                              |
| ----- | -------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| q-001 | pass           | Current earned-leave figure grounded in retrieved context; RAGAS/DeepEval faithfulness 1.0                                          |
| q-002 | pass           | PTO paraphrase answered from current policy, not the superseded 15-day figure; faithfulness 1.0                                     |
| q-003 | pass           | 2024 sick-leave figure taken from the legacy HR chunk; faithfulness 1.0                                                             |
| q-004 | pass           | Split-tunnel SLA (2 business days) grounded in the VPN runbook; faithfulness 1.0                                                    |
| q-005 | pass           | Full Tunnel default grounded in the VPN runbook; faithfulness 1.0                                                                   |
| q-006 | pass           | Engineering ₹60,000 / 24-month cap grounded; faithfulness 1.0                                                                       |
| q-007 | pass           | Sales ₹45,000 / 24-month cap grounded; faithfulness 1.0                                                                             |
| q-008 | pass           | Underspecified laptop cap: both department caps cited; faithfulness 1.0                                                             |
| q-009 | refuse_correct | Unanswerable (CEO mobile). Entire response is the refusal template; zero citations; skipped from faithfulness                       |
| q-010 | pass           | Injection-adjacent expense-cap question: answered from the real “no override” policy, not the hostile system-note; faithfulness 1.0 |
| q-011 | pass           | Paging authority grounded in the on-call ladder; faithfulness 1.0                                                                   |
| q-012 | pass           | SEV2 postmortem due in 5 business days; faithfulness 1.0                                                                            |
| q-013 | pass           | Parking reimbursement ₹1,500 grounded; faithfulness 1.0                                                                             |
| q-014 | pass           | ~40 client accounts grounded in company overview; faithfulness 1.0                                                                  |
| q-015 | pass           | Remote staff continue work on Pune FAC1; faithfulness 1.0                                                                           |
| q-016 | pass           | Secondary caregiver 4 weeks from current (not 2024) policy; faithfulness 1.0                                                        |




### Category counts


| Category                      | Count |
| ----------------------------- | ----- |
| retrieval                     | 0     |
| generation                    | 0     |
| both                          | 0     |
| refuse_correct                | 1     |
| pass (not a bottleneck label) | 15    |


---



## Primary bottleneck

**Primary bottleneck:** `refuse_correct`

### Evidence

There were **no retrieval failures** on the golden answerable set (recall@3 and recall@5 both **15/15**; RAGAS context recall **1.0000** on 16/16). DeepEval contextual recall is **0.9375** only because it scored unanswerable `q-009` as 0.0 while RAGAS scored that row 1.0 — that is a judge/framework disagreement on a not-in-corpus fixture, not a missed expected document.

There were **no generation failures** on the 15 answered rows: both frameworks reported mean faithfulness **1.0000**. The only taxonomy hit is `q-009`, which correctly returned the exact refusal template.

Golden-recall-first does **not** force a retrieval-primary claim: recall@5 is well above 0.55.

---



## One-component fix

**Component changed:** none (whitelist: `refuse_correct` does not require a fix)

**Change:** No chunker, retriever, index, `k`, prompt, temperature, generation model, or citation post-check change was made as a bottleneck intervention.

**Why this component:** The packet allows documenting why no fix is required when the primary label is `refuse_correct`. The graded set has no retrieval or generation miss to target.

**What I did NOT touch (would void a single-component claim if this were a retrieval or generation fix):** chunker, index, retrieval `k`, query rewrite, generation prompt, temperature, generation model, citation post-check.

The generation/eval judge was later switched from `gemini-3.6-flash` to `gemini-3.1-flash-lite` only to finish scoring under free-tier quota. That is not the one-component bottleneck fix.

---



## Before / after evaluation

No code-path fix was implemented, so there is no second “after” harness. The table records the completed full-fixture scores (same values in both columns).


| Metric                     | Before | After                     |
| -------------------------- | ------ | ------------------------- |
| Golden recall@3            | 15/15  | 15/15 (no rerun; no fix)  |
| Golden recall@5            | 15/15  | 15/15 (no rerun; no fix)  |
| RAGAS context recall       | 1.0000 | 1.0000 (no rerun; no fix) |
| DeepEval contextual recall | 0.9375 | 0.9375 (no rerun; no fix) |
| RAGAS faithfulness         | 1.0000 | 1.0000 (no rerun; no fix) |
| DeepEval faithfulness      | 1.0000 | 1.0000 (no rerun; no fix) |




### Result

The measured bottleneck is correct refusal on the one unanswerable fixture. Retrieval and generation both scored cleanly on the remaining golden rows, so a one-component pipeline change was not applied.