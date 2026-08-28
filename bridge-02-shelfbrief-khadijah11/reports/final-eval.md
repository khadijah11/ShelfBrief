# Final Evaluation Report

## Configuration snapshot

| Setting | Value |
| --- | --- |
| Embedding model | `BAAI/bge-small-en-v1.5` (384-dim) |
| Generation model | `gemini-3.1-flash-lite` |
| RAGAS judge model | Eval A context recall: `gemini-3.6-flash`; Eval B faithfulness: `gemini-3.1-flash-lite` |
| DeepEval judge model | Eval A contextual recall: `gemini-3.6-flash`; Eval B faithfulness: `gemini-3.1-flash-lite` |
| Retrieval k | Eval A / golden recall harness: **5**; generation (`answer()`): **3** |
| Chunker | LlamaIndex `SentenceSplitter` (`chunk_size=500`, `chunk_overlap=50`); index source `runs/llamaindex-chunks.json` |
| Similarity / refusal threshold | **0.25** (`REFUSAL_SCORE_THRESHOLD`) |
| Golden fixture count | **16** |
| Vector store | Chroma (`runs/chroma`, collection `shelfbrief`) |

---

# Retrieval evaluation

## Golden recall@k

| Metric | Overall | Long-document subset (>=800 words) |
| --- | --- | --- |
| Recall@3 | **15/15** | **5/5** |
| Recall@5 | **15/15** | **5/5** |

Short-document stratum (Day 2): recall@3 **10/10**, recall@5 **10/10**. Unanswerable `q-009` is excluded from golden recall@k.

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
of the unanswerable fixture rather than an incomplete evaluation run.

---

# Generation evaluation

## Faithfulness

| Framework | Metric | Rows scored | Refused rows skipped | Mean |
| --- | --- | --- | --- | --- |
| RAGAS | Faithfulness | **15/15** | **1** (`q-009`) | **1.0000** |
| DeepEval | Faithfulness | **15/15** | **1** (`q-009`) | **1.0000** |

Source files: `runs/eval-b-ragas.json`, `runs/eval-b-deepeval.json`. Both judges scored every non-refused row at 1.0. The refused response is the exact refusal template and was not scored as a factual answer.

---

# Failure taxonomy

| Category | Count | Description |
| --- | --- | --- |
| retrieval | **0** | Retrieval failed to provide sufficient supporting context. |
| generation | **0** | Supporting context was available, but the generated answer was unsupported or incorrect. |
| both | **0** | Retrieval and generation both contributed to the failure. |
| refuse_correct | **1** | The system correctly refused because the answer was not supported by the corpus. |

**Primary bottleneck:** `refuse_correct` (`q-009` only). Golden recall@5 is 15/15, so the golden-recall-first veto does not apply.

**One-component fix:** None. Packet rule: `refuse_correct` does not require a pipeline fix. No chunker / retriever / prompt / model change was applied as a bottleneck intervention.

See `reports/bottleneck.md` for the full per-row table and before/after notes.

---

# What a green demo would have hidden

A successful demo can hide evaluation differences that only appear when
every golden fixture is scored systematically.

In this evaluation:

- RAGAS and DeepEval produced different **retrieval** scores for `q-009` (1.0 vs 0.0) despite both completing the same 16-fixture run. A chat demo of a few answerable questions would never show that judge disagreement.
- Faithfulness on the 15 answered rows was **1.0** on both frameworks, including the policy-injection neighbor `q-010` (the model cited the real “no override” rule instead of following the hostile system-note). That is a measured generation result, not a handful of “looked fine” answers.
- The only taxonomy hit is correct refusal on the CEO-phone question. Without the unanswerable fixture and the exact-template check, a green demo would not prove the refusal contract.

The final evaluation therefore reports both retrieval coverage and
generation faithfulness rather than relying on a small number of manually
successful examples.

---

# Cost evaluation

## Preflight estimate

From `python -m src.shelfbrief.eval_harness --estimate` and logged preflight
`runs/2026-08-28T16-14-01-eval-preflight.jsonl`:

| Item | Estimated cost |
| --- | --- |
| Evaluation run | **$0.16** (16 fixtures × `$0.01` `COST_PER_FIXTURE_USD`) |
| Cost cap | **$5.00** (`COST_CAP_USD` default) |
| Override | false |

## Actual cost

Generation and judging used Google **free-tier** models (`gemini-3.6-flash` for Eval A, `gemini-3.1-flash-lite` for Eval B). No paid invoice was recorded for these runs.

| Item | Actual cost |
| --- | --- |
| Retrieval evaluation | **$0.00** billed (free-tier judge) |
| Generation evaluation | **$0.00** billed (free-tier generation + judge) |
| Total | **$0.00** billed (preflight projection remains $0.16) |

---

# Harness outputs and integrity

The following output files were produced by the evaluation harness.

| File | Purpose | SHA256 |
| --- | --- | --- |
| `runs/eval-a-dataset.json` | Retrieval evaluation dataset | `ec4df32486225c082268eb6dcc7070d0004bc84e541c64d0945634d149af4710` |
| `runs/eval-a-ragas.json` | RAGAS Context Recall results | `8dfdd6a72bd3bb1d66a3d6f1d448af0fd7bfe7886829c49cc360d244cd886959` |
| `runs/eval-a-deepeval.json` | DeepEval Contextual Recall results | `a27ec1e3196c8140b34b461afc161e348a09c07cb541b22a5076421efd6935d4` |
| `runs/eval-b-dataset.json` | Generation evaluation dataset | `c11642e7733860f6a1cb2e102fc8ec279595b3c34e5b3281401796a4b82c71ee` |
| `runs/eval-b-ragas.json` | RAGAS Faithfulness results | `8a89fc633000f146784217da18a655b41d14a29056746a5217b75ee2aecfc1dd` |
| `runs/eval-b-deepeval.json` | DeepEval Faithfulness results | `8a89fc633000f146784217da18a655b41d14a29056746a5217b75ee2aecfc1dd` |

Hashes were generated from the current `runs/` files with SHA-256. RAGAS and DeepEval faithfulness JSON currently hash the same because both runs produced identical per-row scores (all 1.0, same skip counts and judge id).

---

# Final result

1. Faithfulness evaluation completed on **15/15** non-refused rows (both frameworks, mean **1.0000**).
2. Every fixture is classified: **15 pass**, **1 refuse_correct**, **0** retrieval / generation / both.
3. Primary bottleneck is **`refuse_correct`**. Golden recall@5 **15/15** satisfies golden-recall-first.
4. No one-component pipeline fix was implemented, as required when the primary label is `refuse_correct`.
5. There was no second after-fix harness; before and after scores are the same completed full-fixture numbers.
6. Output hashes and the $0.16 / $5.00 cost preflight are recorded above.
