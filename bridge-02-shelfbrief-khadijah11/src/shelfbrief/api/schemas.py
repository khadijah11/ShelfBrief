# Pydantic request/response models for the ShelfBrief API.
#
# This file contains no RAG logic. It only defines the shape of data
# going in and out of the /ask endpoint, plus basic input validation
# (rejecting empty/whitespace-only queries).

from pydantic import BaseModel, field_validator


class AskRequest(BaseModel):
    """
    Request body for POST /ask.

    Example:
        {"query": "What is the current leave policy?"}
    """

    query: str

    @field_validator("query")
    @classmethod
    def query_must_not_be_blank(cls, value: str) -> str:
        """
        Reject empty or whitespace-only queries before they ever
        reach the retrieval/generation pipeline.
        """

        if not value or not value.strip():
            raise ValueError("query must not be empty or whitespace-only")

        return value


class AskResponse(BaseModel):
    """
    Response body for POST /ask.

    - answer:    the final answer text returned by the existing
                 generate.answer() pipeline (already refusal-checked
                 and citation-validated upstream).
    - refused:   whether the existing pipeline refused to answer,
                 exactly as returned by generate.answer().
    - citations: chunk IDs extracted from `answer` using the existing
                 generate.extract_citations() function. Naturally empty
                 for refusals, since the refusal message contains no
                 [chunk_id: ...] tags.
    """

    answer: str
    refused: bool
    citations: list[str]