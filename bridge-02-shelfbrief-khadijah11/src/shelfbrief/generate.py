# Day 3: answer(query) -> retrieve -> prompt with chunks -> cite chunk IDs.
# Hard contract #1 (refusal contract) is enforced here as a post-check,
# not as a prompt instruction:
#   1. top retrieval score < calibrated threshold -> refusal template, zero citations
#   2. any cited ID not in the actually retrieved set -> force refusal template
#   3. unanswerable fixtures -> entire response equals the refusal template


import os
import re
import json
import time

from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI
from google import genai
from pathlib import Path
from datetime import datetime

from src.shelfbrief.retriever import (
    load_embedding_model,
    load_index_metadata,
    validate_embedding_model,
    load_chroma_collection,
    retrieve,
)

# load environment variables from the .env file
load_dotenv()


# step 1: configuration
# OpenRouter generation model
OPENROUTER_MODEL = "nvidia/nemotron-3.5-lightning:free"

# Google Gemini generation model
# GOOGLE_MODEL = "gemini-3.6-flash"
GOOGLE_MODEL = "gemini-3.1-flash-lite"

# number of chunks to retrieve before generation
TOP_K = 3

# refusal message
REFUSAL_MESSAGE = (
    "I couldn't find enough information in the provided documents "
    "to answer this question."
)

# minimum retrieval similarity score required to generate an answer
REFUSAL_SCORE_THRESHOLD = 0.25

# directory where answer-call logs will be stored
RUNS_DIR = Path("runs/logs")


# step 2: build the prompt
def build_prompt(query: str, retrieved_chunks: list[dict]) -> str:
    """
    Build the prompt that will be sent to the generation model.

    Both OpenAI and Google will receive the SAME prompt
    so that the A/B comparison is fair.
    """

    # store the retrieved chunks here
    context_parts = []

    for chunk in retrieved_chunks:

        # include the chunk ID so that the model knows
        # which ID it should cite in its answer
        context_parts.append(f"[chunk_id: {chunk['chunk_id']}]\n" f"{chunk['text']}")

    # combine all retrieved chunks into one context
    context = "\n\n".join(context_parts)

    # build the final prompt
    prompt = f"""
You are an internal company knowledge assistant.

Answer the user's question using ONLY the provided context.

If the context contains the answer, give a concise and direct answer.

Every factual statement based on the context must include a citation.

Use this exact citation format:

[chunk_id: <exact chunk ID>]

For example:

[chunk_id: onboarding-and-benefits.md#0]

Do not modify the chunk ID.
Do not invent chunk IDs.

If the context does not contain enough information to answer the question,
say that the information is not available in the provided documents.

Context:

{context}

User question:

{query}
"""

    return prompt


# step 3: extract citations from the generated answer
def extract_citations(answer: str) -> list[str]:
    """
    Extract chunk IDs from citations in the generated answer.

    Expected citation format:

        [chunk_id: onboarding-and-benefits.md#0]

    The function returns only the actual chunk ID.
    """

    # find citations that contain the chunk_id label
    citations = re.findall(r"\[chunk_id:\s*([^\]]+)\]", answer)

    return citations


# step 4: validate citations
def validate_citations(answer: str, retrieved_chunks: list[dict]) -> bool:
    """
    Check that the generated answer contains citations
    and that every citation refers to a retrieved chunk.
    """

    # extract the citations produced by the model
    cited_ids = extract_citations(answer)

    # no citations means the answer cannot be trusted
    if not cited_ids:
        return False

    # collect IDs that were actually retrieved
    retrieved_ids = {chunk["chunk_id"] for chunk in retrieved_chunks}

    # every citation must belong to the retrieved set
    return all(citation_id in retrieved_ids for citation_id in cited_ids)


# step 5: apply citation validation
def validate_generated_answer(
    answer: str, retrieved_chunks: list[dict]
) -> tuple[str, bool]:
    """
    Validate the citations produced by the generation model.

    If any citation does not belong to the retrieved chunks,
    refuse the answer.
    """

    # check whether every citation came from retrieved chunks
    citations_valid = validate_citations(answer, retrieved_chunks)

    # invalid citations force a refusal
    if not citations_valid:
        return REFUSAL_MESSAGE, True

    return answer, False


# step 6: validate retrieval confidence


def retrieval_is_confident(retrieved_chunks: list[dict]) -> bool:
    """
    Check whether retrieval returned a sufficiently
    relevant chunk for the question.
    """

    # no retrieved chunks means there is no evidence to answer from
    if not retrieved_chunks:
        return False

    # retrieve() sorts results from most relevant to least relevant,
    # so the first result has the highest similarity score
    top_score = retrieved_chunks[0]["similarity_score"]

    # refuse if the strongest result is below our threshold
    return top_score >= REFUSAL_SCORE_THRESHOLD


# step 7: log the answer call
def log_answer_call(
    query: str,
    retrieved_chunks: list[dict],
    answer: str,
    refused: bool,
    latency_ms: float,
    model_name: str,
) -> None:
    """
    Save one answer call as a JSONL record.

    The log contains the query, retrieved chunk IDs,
    retrieval scores, final answer, refusal status,
    latency, model, and configuration.
    """

    # make sure the runs directory exists
    RUNS_DIR.mkdir(parents=True, exist_ok=True)

    # create a filesystem-safe timestamp
    timestamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S-%f")

    # create the log file path
    log_path = RUNS_DIR / f"{timestamp}.jsonl"

    # build the record required by the Day 3 contract
    log_record = {
        "query": query,
        "retrieved_chunk_ids": [chunk["chunk_id"] for chunk in retrieved_chunks],
        "scores": [chunk["similarity_score"] for chunk in retrieved_chunks],
        "answer": answer,
        "refused": refused,
        "latency_ms": latency_ms,
        "model": model_name,
        "config": {
            "top_k": TOP_K,
            "refusal_score_threshold": (REFUSAL_SCORE_THRESHOLD),
        },
    }

    # JSONL means one JSON object per line
    with log_path.open("w", encoding="utf-8") as file:

        file.write(json.dumps(log_record))

        file.write("\n")

    print(f"\nLog written to: {log_path}")


# step 8: OpenRouter generation
def generate_with_openrouter(prompt: str) -> str:
    """
    Send the prompt to the OpenRouter generation model.
    """

    # OpenRouter uses an OpenAI-compatible API
    client = OpenAI(
        api_key=os.environ["OPENROUTER_API_KEY"],
        base_url="https://openrouter.ai/api/v1",
    )

    # send the prompt to the selected OpenRouter model
    # response = client.chat.completions.create(
    #     model=OPENROUTER_MODEL, messages=[{"role": "user", "content": prompt}]
    # )

    # # return the generated text
    # return response.choices[0].message.content
    response = client.chat.completions.create(
        model=OPENROUTER_MODEL,
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ]
    )

    print(
        f"Actual OpenRouter model used: {response.model}"
    )

    return response.choices[0].message.content


# step 9: Google generation
def generate_with_google(prompt: str) -> str:
    """
    Send the prompt to the Google Gemini generation model.
    """

    # create the Google GenAI client
    # GOOGLE_API_KEY is read from the environment
    client = genai.Client(api_key=os.environ["GOOGLE_API_KEY"])

    # send the SAME prompt to Gemini
    response = client.models.generate_content(model=GOOGLE_MODEL, contents=prompt)

    # return the generated text
    return response.text


# step 10: answer pipeline
def answer(
    query: str,
    model,
    collection,
) -> tuple[str, bool]:
    """
    Answer a query using retrieval, generation,
    retrieval confidence checking, citation validation,
    and JSONL logging.

    Returns:
        final_answer
        refused
    """

    # start measuring the total time taken
    start_time = time.perf_counter()

    # retrieve relevant chunks
    retrieved_chunks = retrieve(query, model, collection, top_k=TOP_K)

    # check whether retrieval is confident enough
    # before calling the generation model
    if not retrieval_is_confident(retrieved_chunks):

        # return the fixed refusal message
        final_answer = REFUSAL_MESSAGE
        refused = True

        # calculate total latency in milliseconds
        latency_ms = (time.perf_counter() - start_time) * 1000

        # log the refusal too
        log_answer_call(
            query=query,
            retrieved_chunks=retrieved_chunks,
            answer=final_answer,
            refused=refused,
            latency_ms=latency_ms,
            model_name=GOOGLE_MODEL,
        )

        return final_answer, refused

    # build the prompt from the retrieved chunks
    prompt = build_prompt(query, retrieved_chunks)

    # generate the answer
    generated_answer = generate_with_google(prompt)

    # validate the citations against the retrieved chunks
    final_answer, refused = validate_generated_answer(
        generated_answer, retrieved_chunks
    )

    # calculate total latency in milliseconds
    latency_ms = (time.perf_counter() - start_time) * 1000

    # log the completed answer call
    log_answer_call(
        query=query,
        retrieved_chunks=retrieved_chunks,
        answer=final_answer,
        refused=refused,
        latency_ms=latency_ms,
        model_name=GOOGLE_MODEL,
    )

    return final_answer, refused


# step 11: save A/B comparison results
def save_ab_result(
    query: str,
    retrieved_chunks: list[dict],
    gemini_answer: str,
    gemini_refused: bool,
    openrouter_answer: str,
    openrouter_refused: bool,
) -> None:
    """
    Save one A/B comparison result to the runs folder.
    """

    # make sure the runs folder exists
    runs_dir = Path("runs")
    runs_dir.mkdir(exist_ok=True)

    # file where all A/B results will be stored
    output_file = runs_dir / "generationmodel-results.json"

    # create the result for this comparison
    result = {
        "timestamp": datetime.now().isoformat(),
        "query": query,
        "retrieved_chunks": [
            {
                "chunk_id": chunk["chunk_id"],
                "similarity_score": chunk["similarity_score"],
            }
            for chunk in retrieved_chunks
        ],
        "gemini": {
            "model": GOOGLE_MODEL,
            "answer": gemini_answer,
            "refused": gemini_refused,
            "citations": extract_citations(gemini_answer),
        },
        "openrouter": {
            "model": OPENROUTER_MODEL,
            "answer": openrouter_answer,
            "refused": openrouter_refused,
            "citations": extract_citations(openrouter_answer),
        },
    }

    # load existing results if the file already exists
    if output_file.exists():

        with open(output_file, "r", encoding="utf-8") as file:

            results = json.load(file)

    else:

        results = []

    # add the new comparison
    results.append(result)

    # save all results
    with open(output_file, "w", encoding="utf-8") as file:

        json.dump(results, file, indent=2)


# step 12: main

if __name__ == "__main__":

    # load the BGE embedding model
    model = load_embedding_model()

    print(f"Loaded embedding model")

    # load the metadata saved during indexing
    metadata = load_index_metadata()

    # make sure the query embedding model matches
    # the model used to create the index
    validate_embedding_model(model, metadata)

    # load the Chroma collection
    collection = load_chroma_collection()

    print(f"Loaded Chroma collection")

    # test question
    query = "What's the reimbursement cap for a new laptop?"

    print(f"\nQuery: {query}")

    # # run the complete RAG answer pipeline
    # final_answer, refused = answer(
    #     query,
    #     model,
    #     collection
    # )

    # print("\nFinal answer:")
    # print(final_answer)

    # print(f"\nRefused: {refused}")

    # retrieve the same chunks that will be given
    # to BOTH generation models
    retrieved_chunks = retrieve(query, model, collection, top_k=TOP_K)

    print("\nRetrieved chunks:")

    for i, chunk in enumerate(retrieved_chunks):

        print(f"\nResult {i + 1}: " f"{chunk['chunk_id']}")

        print(f"Score: " f"{chunk['similarity_score']:.4f}")

    # build ONE prompt from the retrieved chunks
    prompt = build_prompt(query, retrieved_chunks)

    # run Gemini
    print("\n========== GOOGLE GEMINI ==========")

    gemini_answer = generate_with_google(prompt)

    print(gemini_answer)

    # test OpenRouter
    print("\n========== OPENROUTER ==========")

    openrouter_answer = generate_with_openrouter(prompt)
    print(openrouter_answer)

    # validate Gemini answer
    gemini_final_answer, gemini_refused = validate_generated_answer(
        gemini_answer, retrieved_chunks
    )

    # validate OpenRouter answer
    openrouter_final_answer, openrouter_refused = validate_generated_answer(
        openrouter_answer, retrieved_chunks
    )

    save_ab_result(
        query=query,
        retrieved_chunks=retrieved_chunks,
        gemini_answer=gemini_final_answer,
        gemini_refused=gemini_refused,
        openrouter_answer=openrouter_final_answer,
        openrouter_refused=openrouter_refused,
    )

    print("\n========== A/B COMPARISON ==========")

    print("\nGemini final answer:")
    print(gemini_final_answer)

    print(f"Gemini refused: {gemini_refused}")

    print("\nOpenRouter final answer:")
    print(openrouter_final_answer)

    print(f"OpenRouter refused: {openrouter_refused}")

    # # test question
    # query = "How many earned leave days do full-time employees get per year under the current policy?"

    # print(
    #     f"\nQuery: {query}"
    # )

    # # retrieve the same chunks that will be given
    # # to BOTH generation models
    # retrieved_chunks = retrieve(
    #     query,
    #     model,
    #     collection,
    #     top_k=TOP_K
    # )

    # print("\nRetrieved chunks:")

    # for i, chunk in enumerate(retrieved_chunks):

    #     print(
    #         f"\nResult {i + 1}: "
    #         f"{chunk['chunk_id']}"
    #     )

    #     print(
    #         f"Score: "
    #         f"{chunk['similarity_score']:.4f}"
    #     )

    # # build ONE prompt from the retrieved chunks
    # prompt = build_prompt(
    #     query,
    #     retrieved_chunks
    # )

    # # # run OpenAI
    # # print(
    # #     "\n========== OPENAI =========="
    # # )

    # # openai_answer = generate_with_openai(
    # #     prompt
    # # )

    # # print(openai_answer)

    # # run Google Gemini
    # print(
    #     "\n========== GOOGLE GEMINI =========="
    # )

    # google_answer = generate_with_google(
    #     prompt
    # )

    # print(google_answer)

    # # extract citations from the answer
    # citations = extract_citations(
    #     google_answer
    # )

    # print("\nCitations found:")
    # print(citations)

    # # validate the citations against the retrieved chunks
    # citations_valid = validate_citations(
    #     google_answer,
    #     retrieved_chunks
    # )

    # print(
    #     f"Citations valid: {citations_valid}"
    # )

    # # validate the generated answer before returning it
    # final_answer, refused = validate_generated_answer(
    #     google_answer,
    #     retrieved_chunks
    # )

    # print("\nFinal answer:")
    # print(final_answer)

    # print(f"\nRefused: {refused}")
