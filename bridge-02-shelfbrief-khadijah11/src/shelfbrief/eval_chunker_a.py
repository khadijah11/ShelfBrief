import json
import sys
from pathlib import Path

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer


# step 1: configuration

# BGE is the same embedding model used by the shipped retrieval system
MODEL_NAME = "BAAI/bge-small-en-v1.5"

# BGE-small produces 384-dimensional embeddings
EMBEDDING_DIM = 384

# LangChain fixed-size chunks (chunker A)
CHUNKS_FILE = "runs/langchain-chunks.json"

# Golden retrieval questions
QUESTIONS_FILE = "fixtures/questions.json"

# number of chunks retrieved for the evaluation
TOP_K = 5

# minimum Recall@5 required by the self-check
RECALL_THRESHOLD = 0.55


# step 2: load chunks

def load_chunks(path: str) -> list[dict]:
    """
    Load the fixed-size LangChain chunks.

    These are the chunks produced by chunker A.
    """

    chunks_path = Path(path)

    # open and read the JSON file
    with chunks_path.open("r", encoding="utf-8") as file:
        chunks = json.load(file)

    return chunks


# step 3: load the golden questions

def load_questions(path: str) -> list[dict]:
    """
    Load the golden retrieval questions.

    Questions marked answerable=false are skipped because
    they do not have an expected document to retrieve.
    """

    questions_path = Path(path)

    # open and read the JSON file
    with questions_path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    return data["questions"]


# step 4: load the BGE embedding model

def load_embedding_model() -> SentenceTransformer:
    """
    Load the same BGE model used by the retrieval pipeline.
    """

    model = SentenceTransformer(MODEL_NAME)

    return model


# step 5: create embeddings

def embed_chunks(
    model: SentenceTransformer,
    chunks: list[dict]
):
    """
    Convert every LangChain chunk into a BGE embedding.
    """

    # extract the text from every chunk
    texts = [
        chunk["text"]
        for chunk in chunks
    ]

    # convert the chunk text into normalized vectors
    vectors = model.encode(
        texts,
        normalize_embeddings=True
    )

    return vectors


# step 6: build a temporary FAISS index

def build_index(vectors):
    """
    Build a temporary FAISS index using the LangChain chunks.

    The index only exists while this self-check is running.
    It does not replace the shipped Chroma or FAISS indexes.
    """

    # FAISS expects float32 NumPy arrays
    matrix = np.asarray(
        vectors,
        dtype="float32"
    )

    # use inner-product similarity
    # because the vectors are normalized, this corresponds
    # to cosine similarity
    index = faiss.IndexFlatIP(
        EMBEDDING_DIM
    )

    # add all chunk embeddings to the index
    index.add(matrix)

    return index


# step 7: check whether a document matches the expected document

def matches_expected_doc(
    retrieved_doc_id: str,
    expected_doc_id
) -> bool:
    """
    Check whether the retrieved document is one of the
    documents expected by the golden question.

    expected_doc_id can be:
    - a single document ID
    - a list of acceptable document IDs
    """

    # q-008 accepts either the Engineering or Sales guide
    if isinstance(expected_doc_id, list):
        return retrieved_doc_id in expected_doc_id

    return retrieved_doc_id == expected_doc_id


# step 8: retrieve from the temporary FAISS index

def retrieve(
    query: str,
    model: SentenceTransformer,
    index,
    chunks: list[dict]
):
    """
    Retrieve the top 5 chunks for a question.
    """

    # convert the question into a BGE embedding
    query_vector = model.encode(
        query,
        normalize_embeddings=True
    )

    # FAISS expects a 2-dimensional float32 array
    query_vector = np.asarray(
        [query_vector],
        dtype="float32"
    )

    # search for the top 5 chunks
    scores, indices = index.search(
        query_vector,
        TOP_K
    )

    results = []

    for rank, vector_index in enumerate(indices[0]):

        # FAISS uses -1 when there is no result
        if vector_index == -1:
            continue

        # get the original chunk using its vector position
        chunk = chunks[vector_index]

        # make sure the document ID matches the golden fixture format
        doc_id = chunk["doc_id"].removesuffix(".md")

        results.append({
            "chunk_id": chunk["id"],
            "doc_id": doc_id,
            "score": float(scores[0][rank]),
            "text": chunk["text"]
        })

    return results


# step 9: main

if __name__ == "__main__":

    # load the LangChain fixed-size chunks
    chunks = load_chunks(
        CHUNKS_FILE
    )

    print(
        f"Loaded {len(chunks)} LangChain chunks"
    )

    # load the golden questions
    questions = load_questions(
        QUESTIONS_FILE
    )

    print(
        f"Loaded {len(questions)} golden questions"
    )

    # load the BGE embedding model
    model = load_embedding_model()

    print(
        f"Loaded embedding model: {MODEL_NAME}"
    )

    # verify that the model produces the expected dimension
    test_vector = model.encode(
        "test",
        normalize_embeddings=True
    )

    if len(test_vector) != EMBEDDING_DIM:
        raise ValueError(
            f"Expected embedding dimension "
            f"{EMBEDDING_DIM}, but got "
            f"{len(test_vector)}"
        )

    print(
        f"Embedding dimension check: "
        f"{EMBEDDING_DIM}"
    )

    # create embeddings for the LangChain chunks
    vectors = embed_chunks(
        model,
        chunks
    )

    print(
        f"Created {len(vectors)} embeddings"
    )

    # build the temporary FAISS index
    index = build_index(
        vectors
    )

    print(
        f"Built temporary FAISS index with "
        f"{index.ntotal} vectors"
    )

    # keep track of successful Recall@5 hits
    recall_at_5_hits = 0

    # count only answerable questions
    scored_questions = 0

    # evaluate every golden question
    for question in questions:

        # skip questions that do not have an answer in the corpus
        if question["answerable"] is False:
            print(
                f"\nSkipping {question['id']} "
                f"(answerable=false)"
            )
            continue

        scored_questions += 1

        # retrieve the top 5 chunks
        results = retrieve(
            question["question"],
            model,
            index,
            chunks
        )

        # check whether the expected document appears
        # anywhere in the top 5
        recall_at_5 = any(
            matches_expected_doc(
                result["doc_id"],
                question["expected_doc_id"]
            )
            for result in results
        )

        if recall_at_5:
            recall_at_5_hits += 1

        print(
            f"\n{question['id']}: "
            f"Recall@5={recall_at_5}"
        )

        print(
            f"Expected: "
            f"{question['expected_doc_id']}"
        )

        print(
            f"Retrieved: "
            f"{[result['doc_id'] for result in results]}"
        )

    # calculate overall Recall@5
    recall_at_5 = (
        recall_at_5_hits / scored_questions
        if scored_questions > 0
        else 0
    )

    print(
        "\n========== CHUNKER A SELF-CHECK =========="
    )

    print(
        f"Scored questions: "
        f"{scored_questions}"
    )

    print(
        f"Recall@5: "
        f"{recall_at_5_hits}/{scored_questions} "
        f"({recall_at_5:.2%})"
    )

    # fail the self-check if Recall@5 is below 0.55
    if recall_at_5 < RECALL_THRESHOLD:

        print(
            f"\nSELF-CHECK FAILED: "
            f"Recall@5 ({recall_at_5:.2%}) "
            f"is below the required "
            f"threshold ({RECALL_THRESHOLD:.2%})."
        )

        # non-zero exit code means the check failed
        sys.exit(1)

    # zero exit code means the check passed
    print(
        f"\nSELF-CHECK PASSED: "
        f"Recall@5 ({recall_at_5:.2%}) "
        f">= {RECALL_THRESHOLD:.2%}"
    )

    sys.exit(0)