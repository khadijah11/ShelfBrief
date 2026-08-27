# Day 2: embed + index chunks (chromadb / faiss-cpu), expose
# retrieve(query, k) -> [{chunk_id, score, text}].
# Hard contract #4: index metadata must store embedding_model + embedding_dim;
# retrieval fails closed on mismatch; implement canary re-embed check.

import json
from pathlib import Path

import chromadb
import faiss
import numpy as np

from sentence_transformers import SentenceTransformer


# step 1: configuration

MODEL_NAME = "BAAI/bge-small-en-v1.5"

# Chroma database created by indexing.py
CHROMA_DIR = "runs/chroma"

# name of the collection we created inside Chroma
COLLECTION_NAME = "shelfbrief"

# number of chunks we want to retrieve
DEFAULT_TOP_K = 3

# metadata saved when the index was created
METADATA_FILE = "runs/index-metadata.json"

# FAISS index created by indexing.py
FAISS_FILE = "runs/faiss.index"

# mapping between FAISS vector positions and chunk IDs
FAISS_METADATA_FILE = "runs/faiss-metadata.json"

# chunks used to create the FAISS index
CHUNKS_FILE = "runs/llamaindex-chunks.json"

# tolerance for checking if the canary embedding is the same
CANARY_TOLERANCE = 1e-6 # 1e-6 is 0.000001


# step 2: load the embedding model

def load_embedding_model() -> SentenceTransformer:

    model = SentenceTransformer(MODEL_NAME)

    return model


# step 3: load the index metadata

def load_index_metadata() -> dict:
    """
    Load the metadata saved when the index was created.
    """

    metadata_path = Path(METADATA_FILE)

    with metadata_path.open("r", encoding="utf-8") as file:
        metadata = json.load(file)

    return metadata


# step 4: validate the embedding model
def validate_embedding_model(
    model: SentenceTransformer,
    metadata: dict
):
    indexed_model = metadata["embedding_model"]
    indexed_dimension = metadata["embedding_dim"]

    # 1. model name check
    if MODEL_NAME != indexed_model:
        raise ValueError(
            f"Embedding model mismatch: "
            f"index uses '{indexed_model}', "
            f"but retriever uses '{MODEL_NAME}'"
        )

    # 2. dimension check
    test_vector = model.encode(
        "test",
        normalize_embeddings=True
    )

    if len(test_vector) != indexed_dimension:
        raise ValueError(
            f"Embedding dimension mismatch: "
            f"index uses {indexed_dimension}, "
            f"but query model produces {len(test_vector)}"
        )

    # 3. canary check
    canary_text = metadata.get("canary_text")
    indexed_canary = metadata.get("canary_embedding")

    if canary_text is None or indexed_canary is None:
        raise ValueError(
            "Index metadata is missing embedding canary information. "
            "Rebuild the index."
        )

    current_canary = model.encode(
        canary_text,
        normalize_embeddings=True,
    )

    indexed_canary = np.asarray(
        indexed_canary,
        dtype=np.float32,
    )

    current_canary = np.asarray(
        current_canary,
        dtype=np.float32,
    )

    if not np.allclose(
        current_canary,
        indexed_canary,
        atol=1e-6,
        rtol=1e-6,
    ):
        raise ValueError(
            "Embedding canary mismatch: the current embedding model "
            "does not reproduce the index compatibility signature."
        )

    print("Embedding model check: OK")
    print(
        f"Embedding dimension check: {indexed_dimension}"
    )
    print("Embedding canary check: OK")


# step 5: load the Chroma collection

def load_chroma_collection():
    """
    Connect to the Chroma database that was created during the indexing step.
    """

    # PersistentClient loads the Chroma databasethat is already saved on disk
    client = chromadb.PersistentClient(
        path=CHROMA_DIR
    )

    # get the collection created in indexing.py
    collection = client.get_collection(
        name=COLLECTION_NAME
    )

    return collection


# step 6: load the FAISS index

def load_faiss_index():
    """
    Load the FAISS vector index that was created during indexing.
    """

    # read the saved FAISS index from disk
    index = faiss.read_index(
        FAISS_FILE
    )

    return index


def load_faiss_metadata() -> dict:
    """
    Load the mapping between FAISS vector positions
    and the original chunk IDs.
    """

    metadata_path = Path(
        FAISS_METADATA_FILE
    )

    # read the JSON mapping
    with metadata_path.open(
        "r",
        encoding="utf-8"
    ) as file:
        metadata = json.load(file)

    return metadata


def load_chunks() -> list[dict]:
    """
    Load the same chunks that were used to create
    the FAISS index.

    FAISS stores vectors, but it does not store
    our original chunk text and document metadata.
    """

    chunks_path = Path(
        CHUNKS_FILE
    )

    with chunks_path.open(
        "r",
        encoding="utf-8"
    ) as file:
        chunks = json.load(file)

    return chunks


# step 7: retrieve relevant chunks using ChromaDB

def retrieve(
    query: str,
    model: SentenceTransformer,
    collection,
    top_k: int = DEFAULT_TOP_K
):
    """
    Take a user's question and return the most relevant chunks from Chroma.
    """

    # convert the user's question into an embedding
    # using the SAME BGE model used for the chunks
    query_vector = model.encode(
        query,
        normalize_embeddings=True
    )

    # search Chroma using the query embedding
    results = collection.query(
        query_embeddings=[query_vector.tolist()],
        n_results=top_k
    )

    # store the retrieved chunks here
    retrieved_chunks = []

    # Chroma returns IDs, documents and metadata separately,
    # so we combine them into one easier-to-use structure
    for i, document in enumerate(results["documents"][0]):

        # getting the stable chunk_id
        chunk_id = results["ids"][0][i]

        # getting the document ID from the metadata
        doc_id = results["metadatas"][0][i]["doc_id"]

        # getting the distance returned by Chroma
        # for normalised vectors, smaller distance means vectors are more similar
        distance = results["distances"][0][i]

        # convert the distance to a similarity score between 0 and 1
        similarity_score = 1 - distance

        retrieved_chunks.append({
            "chunk_id": chunk_id,
            "doc_id": doc_id,
            "distance": distance,
            "similarity_score": similarity_score,
            "text": document
        })

    return retrieved_chunks


# step 8: retrieve relevant chunks from FAISS

def retrieve_faiss(
    query: str,
    model: SentenceTransformer,
    index,
    chunks: list[dict],
    top_k: int = DEFAULT_TOP_K
):
    """
    Take a user's question and return the most relevant
    chunks from the FAISS index.
    """

    # convert the user's question into an embedding
    # using the SAME BGE model used to create the FAISS index
    query_vector = model.encode(
        query,
        normalize_embeddings=True
    )

    # FAISS expects a 2-dimensional NumPy array
    # with float32 values
    query_vector = np.asarray(
        [query_vector],
        dtype="float32"
    )

    # search FAISS for the top-k most similar vectors
    scores, indices = index.search(
        query_vector,
        top_k
    )

    # store the retrieved chunks here
    retrieved_chunks = []

    for rank, vector_index in enumerate(indices[0]):

        # FAISS can return -1 when there is no result
        if vector_index == -1:
            continue

        # use the vector position to find the original chunk
        chunk = chunks[vector_index]

        # FAISS uses IndexFlatIP, so this is the
        # inner-product similarity score
        similarity_score = float(
            scores[0][rank]
        )

        retrieved_chunks.append({
            "chunk_id": chunk["id"],
            "doc_id": chunk["doc_id"].removesuffix(".md"),
            "similarity_score": similarity_score,
            "text": chunk["text"]
        })

    return retrieved_chunks


# step 9: main

if __name__ == "__main__":

    # load the BGE model
    model = load_embedding_model()

    print(
        f"Loaded embedding model: {MODEL_NAME}"
    )

    # load the metadata saved during indexing
    metadata = load_index_metadata()

    # make sure the query model matches the index
    validate_embedding_model(model, metadata)

    # connect to the Chroma collection created during indexing
    collection = load_chroma_collection()

    print(
        f"Loaded Chroma collection: {COLLECTION_NAME}"
    )

    print(
        f"Chunks available: {collection.count()}"
    )

    # test question
    query = "Who handles a SEV1 incident?"

    print(f"\nQuery: {query}")

    # retrieve the top 3 relevant chunks
    results = retrieve(
        query,
        model,
        collection,
        top_k=3
    )

    print("\nRetrieved chunks:")

    for i, chunk in enumerate(results):

        print(
            f"\nResult {i + 1}: {chunk['chunk_id']}"
        )

        print(
            f"Document ID: {chunk['doc_id']}"
        )

        print(
            f"Distance: {chunk['distance']:.4f}"
        )

        print(
            f"Similarity score: {chunk['similarity_score']:.4f}"
        )

        print(
            f"Document: {chunk['text'][:300]}"
        )

        # load the FAISS index
    faiss_index = load_faiss_index()

    print(
        f"\nLoaded FAISS index: "
        f"{faiss_index.ntotal} vectors"
    )

    # load the original chunks used to create the FAISS index
    chunks = load_chunks()

    # run the same query against FAISS
    faiss_results = retrieve_faiss(
        query,
        model,
        faiss_index,
        chunks,
        top_k=3
    )

    print("\nFAISS Retrieved chunks:")

    for i, chunk in enumerate(faiss_results):

        print(
            f"\nResult {i + 1}: "
            f"{chunk['chunk_id']}"
        )

        print(
            f"Document ID: "
            f"{chunk['doc_id']}"
        )

        print(
            f"Similarity score: "
            f"{chunk['similarity_score']:.4f}"
        )

        print(
            f"Document: "
            f"{chunk['text'][:300]}"
        )