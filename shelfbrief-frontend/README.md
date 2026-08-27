# ShelfBrief frontend

Vite + React chat UI for ShelfBrief. It only calls the FastAPI `POST /ask` endpoint; retrieval, generation, citations, and refusal stay in the Python pipeline.

Full stack notes (eval harness, refusal contract, env keys) live in `../bridge-02-shelfbrief-khadijah11/README.md`.

## Two terminals

**Terminal 1 — backend** (from `bridge-02-shelfbrief-khadijah11`, venv on):

```bash
uvicorn src.shelfbrief.api.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — this folder:**

```bash
copy .env.example .env
npm install
npm run dev
```

Open **http://localhost:5173/**. Default API URL:

```
VITE_API_URL=http://127.0.0.1:8000
```
