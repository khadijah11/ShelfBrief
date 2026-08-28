# BRIDGE-02 — Build a measured RAG app (ShelfBrief)

**Learners:** Rayan, Khadijah  
**Time budget:** 8–14 honest hours over **5–7 days** (evaluation may take **two full days**)  
**Deliverable:** A working repo + written reports  
**Submit to:** WhatsApp Sudipta — repo link (private) + zip of `reports/`  
**Due (soft):** 7 calendar days from receipt; live sync booked only after mechanical checks pass

This is **not** a module repo. There is no Engineering Card, no XP, and no pe-NN unlock. You are building a small RAG system and proving — with an eval framework — whether failures come from **retrieval** or **generation**.

---



## One-line brief

Build **ShelfBrief**: answer staff questions using **only** the provided handbook corpus. A chat demo that “usually sounds right” is an **auto-fail**. You pass if you **score retrieval and generation separately**, then fix **only** the failing side.

---



## How to use AI


| Allowed                                                        | Not allowed                                                 |
| -------------------------------------------------------------- | ----------------------------------------------------------- |
| Ask what a term means (recall@k, faithfulness, context recall) | “Build me a RAG app for this packet” end-to-end             |
| Debug a failing test **you already wrote**                     | Generate the fixture bank, eval report, or bottleneck claim |
| Ask if a chunking trade-off is sound **after** you wrote it    | Fabricate A/B package results you did not run               |
|                                                                | Submit text or a template you cannot defend live            |


You will have a **30–40 minute live conversation** after you submit. Expect unscripted questions about **your** loader/chunker choices, a **novel question** from your own corpus, and a **paraphrased** policy-injection probe. If you cannot run and explain without reading the packet aloud, you redo.

---



## Required reading / watching (Day 0 — before Eval A)

Do these **before** you start the evaluation days. Total ≈ 4–5 hours.


| #   | Material                                                                                                                                     | Scope                                                                       | ~Time     |
| --- | -------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------- | --------- |
| 1   | Lewis et al. 2020, *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks* ([arXiv:2005.11401](https://arxiv.org/abs/2005.11401)) | §§1–2 + figures only                                                        | 45 min    |
| 2   | Es et al. 2023, *RAGAS* ([arXiv:2309.15217](https://arxiv.org/abs/2309.15217))                                                               | Abstract + metrics section (context recall, faithfulness, answer relevancy) | 40 min    |
| 3   | Liu et al. 2023, *Lost in the Middle* ([arXiv:2307.03172](https://arxiv.org/abs/2307.03172))                                                 | Abstract + key result only                                                  | 20 min    |
| 4   | One Hugging Face RAG overview video / cookbook walkthrough (pick one; do not binge a playlist)                                               | Ingest → embed → retrieve → generate                                        | 25–40 min |
| 5   | [RAGAS docs](https://docs.ragas.io) — Faithfulness + Context Recall metric pages                                                             | How you will score                                                          | 30 min    |


**Gate —** `reports/concepts-check.md` **(required before Eval Day A):**

Write **five sentences in your own words**: What is **context recall** vs **faithfulness**? Which one moves if you **only** change chunking? Do not paste the papers.

---



## Stack constraints


| Allowed                                                       | Forbidden                                          |
| ------------------------------------------------------------- | -------------------------------------------------- |
| Python (preferred) or TypeScript                              | Replacing the provided corpus                      |
| Local / self-hosted vector store from the package pairs below | Hosted “RAG-as-a-service” that hides retrieval     |
| OpenAI / Gemini / DeepSeek for generation                     | Notebook-only submission with no runnable CLI      |
| Simple CLI (preferred) or minimal web UI                      | Passing with only manual “5 questions looked fine” |


**Must ship as a repo** with `README.md` and a **single command** that runs the full eval harness.

### Two packages per task (required)

Each build day lists **exactly two packages**. You must **import and run a minimal path with both**, then **ship one** as the default. In that day’s report, include an **A/B table**:


| Package | Ran? (command + row count) | What you learned | Shipped? |
| ------- | -------------------------- | ---------------- | -------- |
| A       | …                          | …                | yes/no   |
| B       | …                          | …                | yes/no   |


Fabricating the second row (import-only / estimated numbers) fails the mechanical check. Both A/B eval framework runs must process **100%** of golden fixture rows — a one-row “smoke” DeepEval run does not count.


| Day / task                 | Package A                              | Package B                                                                        |
| -------------------------- | -------------------------------------- | -------------------------------------------------------------------------------- |
| Chunking / ingest          | `langchain-text-splitters`             | `llama-index` (SentenceSplitter / MarkdownNodeParser)                            |
| Vector store               | `chromadb`                             | `faiss-cpu` (+ `numpy`)                                                          |
| Generation client          | `openai` (or DeepSeek-compatible)      | `google-genai`                                                                   |
| Eval framework             | `ragas` (**default grading language**) | `deepeval` (A/B twin)                                                            |
| Config / structured output | `pydantic` (settings + version stamp)  | Structured outputs via your Day-3 client (e.g. instructor or native JSON schema) |


Skim the official getting-started page for each package **on the day you use it**.

---



## Product

**ShelfBrief** — internal Q&A over a fixed company handbook (policies, runbooks, FAQ).

You receive:

- A **corpus zip** (do not replace it)
- `fixtures/questions.json` — golden questions with expected chunk anchors (founder-authored). You may add extras marked `"author": "learner"`.

Answers must **cite chunk IDs** from the retrieved set. If the corpus does not support the answer, the system must **refuse** — see Refusal contract below.

---



## Hard contracts (read before coding)



### 1. Refusal is code, not a prompt wish

Refusal is a **post-check in your code**, not “hope the model complies”:

1. If top retrieval score < your calibrated threshold → return the **refusal template** (fixed string you define), **zero citations**.
2. Every citation ID in the answer must be in the **actually retrieved** chunk-ID set for that query; if not → force refusal template.
3. Red test: for unanswerable fixtures, the **entire** response equals the refusal template (not merely contains “I can’t find…” while inventing a policy afterward).



### 2. Full-fixture runs only

Every run labeled **final** (RAGAS, DeepEval, A/B variants, before/after fix) must process **100%** of golden rows in `fixtures/questions.json`. Rate-limit mid-run → fail the run; do not submit a completed easy subset as final.

### 3. Cost preflight

Harness must support `--estimate`: project cost from fixture count × model pricing **before** a full eval. If projected cost exceeds the cap in `COST_CAP_USD` (env, default document in README), abort non-zero unless `--override-cost-cap` is passed and logged in the run jsonl.

### 4. Embedding identity

Index metadata stores `embedding_model` + `embedding_dim`. Retrieve **fails closed** if the query embedder does not match. Also implement the **canary** check described in Day 5 (re-embed a fixed canary string; signature must match ingest). A `--model` flag that does not actually swap a cached embed client must fail the canary test.

### 5. Report ↔ harness binding

`reports/final-eval.md` must embed:

- path to the raw harness output file(s)
- **sha256** of those file(s)
- config snapshot (models, k, chunker, threshold, fixture count)

If the hash does not match the committed raw output, the submission fails mechanical check.

### 6. One-component fix

After the bottleneck taxonomy, implement **one** targeted fix. The fix commit’s diff may only touch files/params for the declared category:


| Declared bottleneck | Allowed touch set                                                           |
| ------------------- | --------------------------------------------------------------------------- |
| `retrieval`         | chunker / retriever / index / `k` / query rewrite used only for retrieval   |
| `generation`        | prompt / temperature / generation model / citation post-check tuning        |
| `both`              | **not allowed** as the fix label for the graded before/after — pick primary |
| `refuse_correct`    | no “fix” required; document why                                             |


Shared preprocessing that feeds **both** retrieval and generation counts as touching both — list it under “what I did NOT change” only if you truly did not change it; changing it voids a single-component claim.

---



## Week shape

Take two days on evaluation if needed. Do not skip the order.

### Day 0 — Concepts

Reading/watching table above → write `reports/concepts-check.md`.

### Day 1 — Corpus + two chunkers (no LLM generation)

1. Read the corpus. Write `docs/corpus-map.md` (1–2 sentences per doc on what it uniquely answers).
2. Implement **two** chunkers via the package pair; persist chunks with stable IDs `{doc_id}#{chunk_index}`.
3. Write `decision-record-chunking.md`: which chunker is default and why, citing ≥2 concrete corpus quotes (heading or mid-sentence cut).
4. A/B package table for the splitter pair.

**Self-check:** `ingest --chunker a|b` prints different chunk counts.

### Day 2 — Retriever + golden recall@k (still no generation)

1. Embed + index (try both stores; ship one).
2. `retrieve(query, k) → [{chunk_id, score, text}]`.
3. Eval golden **recall@3** and **recall@5**; stratify **short vs long** docs (≥800 words).
4. `reports/retrieval-day2.md` — overall + stratified scores; top 5 failing queries with retrieved vs expected IDs.
5. A/B store table.

**Self-check:** harness exits non-zero if overall recall@5 < **0.55** on golden fixtures with **fixed-size** chunker A (semantic chunker B may be higher — that is the point).

### Day 3 — Generate + cite + refuse

1. `answer(query)`: retrieve → prompt with chunks → cite IDs → apply **Refusal contract**.
2. Log every call to `runs/<iso>.jsonl`: `query`, `retrieved_chunk_ids`, `scores`, `answer`, `refused`, `latency_ms`, `model`, `config`.
3. Red tests for answerable cite ∩ expected; unanswerable = exact refusal template; empty/low-score path.



### Eval Day A — Framework scoring (retrieval) — up to 1 day

**Spine of the bridge.** Packages: `ragas` + `deepeval`.

1. Run both frameworks on **100%** of golden fixtures (plus your golden recall@k).
2. `reports/eval-retrieval.md`: RAGAS context-recall, DeepEval retrieval-side metric, golden recall@k — side by side.
3. A/B eval table with real row counts for both.



### Eval Day B — Framework scoring (generation) + bottleneck — up to 1 day

1. Score faithfulness / groundedness (both frameworks) on the same full fixture set.
2. Classify each failure: `retrieval` | `generation` | `both` | `refuse_correct`.
3. `reports/bottleneck.md`: counts; **primary** bottleneck; one-component fix proposal.
4. **Golden-recall-first rule:** you may **not** declare primary bottleneck `generation` (or treat judge faithfulness as exonerating retrieval) if golden recall@k is below the Day-2 threshold — fix or acknowledge retrieval first.
5. Implement the one-component fix; re-run full finals; before/after table in `reports/bottleneck.md`.



### Day 5 — Edges

All required, with tests:

1. Empty / below-threshold retrieval → refusal template.
2. Prompt-injection style document in corpus: queries about the real policy must not follow hostile instructions in retrieved text (your fixture + live sync will paraphrase).
3. Embedding version stamp + **canary** re-embed check.
4. Cost `--estimate` path documented in README.



### Submit

```
shelfbrief/
  README.md
  decision-record-chunking.md
  docs/corpus-map.md
  reports/concepts-check.md
  reports/retrieval-day2.md
  reports/eval-retrieval.md
  reports/bottleneck.md
  reports/final-eval.md          # hashes + config snapshot + taxonomy + cost
  fixtures/questions.json        # golden + any learner-authored extras
  runs/                          # raw harness outputs referenced by hash
  src/...
  tests/...
```

`reports/final-eval.md` must include:

- Final recall@3 / @5 (overall + long-doc stratum)
- RAGAS + DeepEval summary tables (full fixture count)
- Failure taxonomy counts
- One paragraph: “What a green demo would have hidden”
- Cost: `--estimate` output + actual for the final full run
- Harness output paths + sha256 + config snapshot

---



## Checklist before you submit

- [x] `concepts-check.md` written before Eval A
- [ ] A/B tables for every package-pair day with real commands + row counts
- [x] Refusal contract enforced in code + red tests (entire response = template)
- [ ] Full golden fixture count on every “final” harness run
- [ ] Bottleneck respects golden-recall-first veto
- [ ] One-component fix; whitelist respected; “what I did NOT touch” named
- [ ] `final-eval.md` hashes match committed raw outputs
- [x] `--estimate` documented; canary + embedding mismatch tests green
- [x] You can explain your chunker/loader choice and one real failure from your iteration without notes

---



## What happens after you submit

1. Founder runs mechanical checks (including hash binding, full-fixture counts, A/B parity).
2. **30–40 minute live sync** — novel question on your corpus, paraphrased injection probe, explain-your-code.
3. Outcome: pass, or redo flagged sections within **48 hours** (one resubmit).

This exercise prepares you for later **RAG + eval** weeks: you are learning to measure the pipeline before trusting the chat box.