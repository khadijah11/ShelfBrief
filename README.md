# ShelfBrief

Internal Q&A over a **fixed company handbook**. Answers use **only** the provided corpus, cite retrieved chunk IDs, and **refuse in code** when retrieval is too weak or citations are not in the retrieved set.

A chat demo that “usually sounds right” is not the pass criterion. The pass criterion is **scoring retrieval and generation separately**, then fixing **one** failing side.

## What ships by default

| Layer | Tried (A/B) | Shipped default |
| --- | --- | --- |
| Chunking | `langchain-text-splitters` RecursiveCharacterTextSplitter (66 chunks) vs `llama-index` SentenceSplitter (14 chunks) | **LlamaIndex SentenceSplitter** (`chunk_size=500`, `chunk_overlap=50`) |
| Vector store | `chromadb` vs `faiss-cpu` | **Chroma** (`runs/chroma`, collection `shelfbrief`) |
| Generation | `google-genai` (`gemini-3.6-flash`) vs OpenRouter / OpenAI-compatible (`nvidia/nemotron-3.5-lightning:free`) | **Gemini** |
| Eval frameworks | `ragas` vs `deepeval` | Both run on the full fixture set; RAGAS is the default grading language |
| Config / structured output | `pydantic` (API schemas) vs `instructor` | Both imported and used on their days |

Embeddings: local **`BAAI/bge-small-en-v1.5`** (384-dim) via `sentence-transformers`. Index metadata stores `embedding_model`, `embedding_dim`, and a **canary** re-embed check. Retrieve **fails closed** on mismatch.

Corpus: `bridge-02-corpus/` (10 Markdown docs). Do not replace it.

Golden fixtures: `fixtures/questions.json` (**16** questions). Every run labeled **final** must process **100%** of those rows.

## Setup

Python **3.13** (not 3.14 — RAGAS / langchain-community pins in `requirements.txt`).

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

Fill `.env` (never commit the real file):

| Variable | Purpose |
| --- | --- |
| `GOOGLE_API_KEY` | Default generation + eval judges (`gemini-3.6-flash`) |
| `OPENROUTER_API_KEY` | Generation client B (A/B twin) |
| `COST_CAP_USD` | Cost preflight cap. **Default `5.00`** if unset |
| `COST_PER_FIXTURE_USD` | Projected cost per fixture row. **Default `0.01`** if unset |
| `EMBEDDING_MODEL` | Documented identity; ingest/index currently stamp `BAAI/bge-small-en-v1.5` in code |

Run **all commands from the repo root**. Paths such as `runs/chroma` and `fixtures/questions.json` are relative to the working directory.

## Single command: full eval harness

```bash
python -m src.shelfbrief.eval_harness
```

This is the required full-fixture harness. It:

1. Loads **all** rows in `fixtures/questions.json`
2. Prints **projected cost** (`fixture_count × COST_PER_FIXTURE_USD`)
3. Aborts non-zero if projected cost **> `COST_CAP_USD`**, unless `--override-cost-cap` is passed (logged in the run JSONL)
4. Validates embedding identity + canary against `runs/index-metadata.json`
5. Retrieves for every fixture, writes `runs/eval-a-dataset.json`
6. Scores RAGAS Context Recall and DeepEval contextual recall on the full fixture set
7. Builds `runs/eval-b-dataset.json` and scores RAGAS + DeepEval faithfulness

Answer calls are also logged under `runs/logs/<iso>.jsonl` (`query`, `retrieved_chunk_ids`, `scores`, `answer`, `refused`, `latency_ms`, `model`, `config`).

`reports/final-eval.md` must embed harness output **paths**, **sha256** of those files, and a **config snapshot**. If the hash does not match the committed raw output, the submission fails mechanical check.

## Cost preflight (`--estimate`)

Project cost **before** a full eval. Does not start scoring.

```bash
python -m src.shelfbrief.eval_harness --estimate
```

Example (16 fixtures × `$0.01`):

```
Loaded 16 fixture questions
Projected evaluation cost: $0.16
Estimate only. Evaluation not started.
```

If the projection exceeds the cap:

```bash
python -m src.shelfbrief.eval_harness --override-cost-cap
```

Override is logged in the preflight JSONL. Do not submit a completed easy subset as a “final” run if a rate limit stopped you mid-harness.

## Pipeline commands (build days)

Rebuild index after changing the chunker or corpus.

```bash
# Day 1 — load corpus + both chunkers (prints different counts: 66 vs 14)
python -m src.shelfbrief.ingest
python -m src.shelfbrief.chunking

# Day 2 — embed, index Chroma + FAISS, stamp metadata + canary
python -m src.shelfbrief.indexing

# Day 2 — golden recall@3 / @5 (overall + short vs long ≥800 words); also FAISS A/B
python -m src.shelfbrief.eval_retrieval

# Day 2 self-check — fixed-size chunker A; exits non-zero if overall recall@5 < 0.55
python -m src.shelfbrief.eval_chunker_a

# Day 3 — interactive Q&A (Chroma + Gemini + refusal post-check)
python -m src.shelfbrief.cli

# Day 3 — generation A/B smoke (same retrieved context, Gemini vs OpenRouter)
python -m src.shelfbrief.generate
```

## Chat UI (two terminals)

The React app lives in the sibling folder `shelfbrief-frontend/` (next to this repo, under `BRIDGE-02/`). It talks only to FastAPI `POST /ask`, which calls the same `generate.answer()` pipeline (citations + refusal gates unchanged).

You need an index first (`python -m src.shelfbrief.indexing` if `runs/chroma` is missing). Then keep **two terminals** running.

**Terminal 1 — backend** (this repo root, venv activated):

```bash
uvicorn src.shelfbrief.api.main:app --reload --host 127.0.0.1 --port 8000
```

Wait until you see `ShelfBrief API startup complete`. The API is `http://127.0.0.1:8000`. `POST /ask` with `{"query": "..."}` returns `answer`, `refused`, `citations`.

**Terminal 2 — frontend**:

```bash
cd ..\shelfbrief-frontend
copy .env.example .env
npm install
npm run dev
```

Open **http://localhost:5173/**. `.env` must contain `VITE_API_URL=http://127.0.0.1:8000` (already in `.env.example`). Restart Vite if you change that value.

Leave both terminals open. If the UI cannot reach the API, check that terminal 1 is still on port 8000 and that the frontend `.env` URL matches.

## Refusal contract (code, not a prompt wish)

Defined in `src/shelfbrief/generate.py`:

**Refusal template** (entire response must equal this string; **zero citations**):

```
I couldn't find enough information in the provided documents to answer this question.
```

Enforced **after** generation:

1. Top retrieval similarity **< `0.25`** → refusal template, no citations
2. Any cited chunk ID **not** in the retrieved set for that query → force the same template
3. Unanswerable fixtures (e.g. `q-009`): the **entire** response equals the template

Interactive CLI and the API both call `generate.answer()`, so the same gates apply.

## Embedding identity and canary

On index (`python -m src.shelfbrief.indexing`), metadata in `runs/index-metadata.json` includes:

- `embedding_model` / `embedding_dim`
- `canary_text`: `ShelfBrief embedding compatibility canary v1`
- `canary_embedding`: re-embed of that string at ingest time

On retrieve, `validate_embedding_model` re-embeds the canary and **fails closed** if the model name, dimension, or canary vector does not match. A `--model` flag that does not actually swap the cached embedder would fail this check.

## Tests

```bash
pytest
```

Covers citation ∩ retrieved IDs, exact refusal template (including empty / below-threshold retrieval), and embedding canary pass / fail-closed.

## Repo layout

```
README.md
decision-record-chunking.md
docs/corpus-map.md
requirements.txt
.env.example
bridge-02-corpus/              # provided handbook (do not replace)
fixtures/questions.json        # golden + any learner extras
reports/
  concepts-check.md
  retrieval-day2.md
  eval-retrieval.md
  generation-ab.md
  bottleneck.md
  final-eval.md                # hashes + config snapshot + taxonomy + cost
runs/                          # raw harness outputs referenced by hash
src/shelfbrief/
tests/

# sibling folder (same parent directory, BRIDGE-02/)
../shelfbrief-frontend/        # Vite + React chat UI (npm run dev)
```

## Reports to read with this README

| File | What it contains |
| --- | --- |
| `decision-record-chunking.md` | Why LlamaIndex is default; ≥2 corpus quotes; chunker A/B table |
| `docs/corpus-map.md` | What each handbook doc uniquely answers |
| `reports/concepts-check.md` | Context recall vs faithfulness (Day 0) |
| `reports/retrieval-day2.md` | Golden recall@k, stratification, store A/B |
| `reports/eval-retrieval.md` | RAGAS context recall vs DeepEval vs golden recall@k |
| `reports/generation-ab.md` | Gemini vs OpenRouter A/B |
| `reports/bottleneck.md` | Failure taxonomy, primary bottleneck, one-component fix |
| `reports/final-eval.md` | Final scores, hashes, cost estimate vs actual |
