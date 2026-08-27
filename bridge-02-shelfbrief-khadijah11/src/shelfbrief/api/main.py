# FastAPI backend for ShelfBrief.
#
# This file is intentionally thin. It does NOT reimplement retrieval,
# generation, citation validation, refusal logic, or logging. All of
# that already lives in src/shelfbrief/generate.py and
# src/shelfbrief/retriever.py, and continues to run unchanged inside
# generate.answer().
#
# Responsibilities of this file:
#   1. Load the embedding model + Chroma collection ONCE at startup.
#   2. Expose POST /ask, which calls generate.answer() exactly as the
#      existing pipeline expects, then extracts citations from the
#      returned answer text using the existing extract_citations().
#
# IMPORTANT: this app must be started from the project root, since
# generate.py / retriever.py / indexing.py use paths like "runs/chroma"
# and "runs/logs" relative to the current working directory.

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from src.shelfbrief import generate
from src.shelfbrief.retriever import (
    load_embedding_model,
    load_index_metadata,
    validate_embedding_model,
    load_chroma_collection,
)

from src.shelfbrief.api.schemas import AskRequest, AskResponse


# step 1: startup/shutdown lifecycle
#
# Load the embedding model, validate it against the index metadata,
# and load the Chroma collection ONCE when the app starts. These are
# stored on app.state so every request reuses them instead of
# reloading the model or reopening Chroma per call.

@asynccontextmanager
async def lifespan(app: FastAPI):
    # load the same BGE model the existing pipeline uses
    model = load_embedding_model()

    # load the metadata saved during indexing
    metadata = load_index_metadata()

    # fail closed if the query-time model doesn't match the indexed model
    validate_embedding_model(model, metadata)

    # load the Chroma collection created during indexing
    collection = load_chroma_collection()

    # store on app state for reuse across requests
    app.state.model = model
    app.state.collection = collection

    print("ShelfBrief API startup complete: model and Chroma collection loaded.")

    yield

    # nothing to tear down explicitly; Chroma's PersistentClient
    # and the SentenceTransformer model don't require manual closing


# step 2: create the FastAPI app

app = FastAPI(
    title="ShelfBrief API",
    lifespan=lifespan,
)


# step 3: CORS
#
# Allows a browser frontend (on a different origin/port) to call this
# API. No auth is added here, per the current scope.

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# step 4: POST /ask
#
# Calls the existing generate.answer(query, model, collection) pipeline
# exactly as-is. This preserves, unchanged:
#   - retrieval (retriever.retrieve)
#   - the retrieval-confidence refusal gate
#   - Gemini generation
#   - citation validation / the citation-based refusal gate
#   - JSONL logging (log_answer_call)
#
# Citations are obtained by calling the existing
# generate.extract_citations() on the returned answer text, without
# changing what generate.answer() returns or how it decides to refuse.

@app.post("/ask", response_model=AskResponse)
async def ask(request: AskRequest) -> AskResponse:

    model = app.state.model
    collection = app.state.collection

    try:
        final_answer, refused = generate.answer(
            request.query,
            model,
            collection,
        )
    except Exception as error:
        # surface pipeline failures as a 500 rather than letting them
        # propagate as an unhandled exception; the pipeline's own
        # refusal logic is untouched and still runs inside answer()
        raise HTTPException(
            status_code=500,
            detail=f"Answer pipeline failed: {error}",
        )

    # extract citations from the final answer using the existing,
    # already-imported regex-based extractor. On a refusal, this will
    # naturally return an empty list since REFUSAL_MESSAGE contains no
    # [chunk_id: ...] tags.
    citations = generate.extract_citations(final_answer)

    return AskResponse(
        answer=final_answer,
        refused=refused,
        citations=citations,
    )