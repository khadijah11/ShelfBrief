import json
from pathlib import Path

import chromadb
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer


# step 1: configuration
# BGE converts text into numerical vectors
MODEL_NAME = "BAAI/bge-small-en-v1.5"

EMBEDDING_DIM = 384

CANARY_TEXT = "ShelfBrief embedding compatibility canary v1"

# using LlamaIndex chunks from day 1
CHUNKS_FILE = "runs/llamaindex-chunks.json"

# file to save information about the embedding model
METADATA_FILE = "runs/index-metadata.json"

# folder to save Chroma's database
CHROMA_DIR = "runs/chroma"

# file to save FAISS's index
FAISS_FILE = "runs/faiss.index"

# FAISS only stores vectors, so a separate file is needed to remember which vector belongs to which chunk
FAISS_METADATA_FILE = "runs/faiss-metadata.json"


# step 2:load the chunks
def load_chunks(path: str) -> list[dict]:
    """
    Each chunk contains information such as:
    - id       -> stable chunk ID
    - doc_id   -> which document it came from
    - text     -> actual chunk content
    - chunker  -> which chunker produced it
    """

    chunks_path = Path(path)

    # read the contents of the json file
    with chunks_path.open("r", encoding="utf-8") as file:
        chunks = json.load(file)
    return chunks


# step 3: load the embedding model
def load_embedding_model() -> SentenceTransformer:
    """
    SentenceTransformer is the library we are using
    to run the BGE model.

    BGE itself is the actual embedding model.
    """
    model = SentenceTransformer(MODEL_NAME)

    return model


# step 4: embed the chunks
def embed_chunks(model: SentenceTransformer, chunks: list[dict]):
    """
    Convert the text of every chunk into an embedding vector.

    Example:

        "Employees can claim home internet..."
                    ↓
                  BGE
                    ↓
        [0.12, -0.04, 0.87, ...]
                    ↑
              384 numbers
    """

    # extract only the text from the chunks
    texts = [chunk["text"] for chunk in chunks]

    # convert the text into embeddings
    # normalize_embeddings=True ensures that the embeddings are normalized to have a length of 1
    vectors = model.encode(texts, normalize_embeddings=True)

    return vectors


# step 5: save the mebedding metadata
def save_embedding_metadata(model: SentenceTransformer):
    """
    Save information about the embedding model and a fixed
    canary embedding used to detect embedding compatibility drift.
    """

    canary_vector = model.encode(
        CANARY_TEXT,
        normalize_embeddings=True,
    )

    metadata = {
        "embedding_model": MODEL_NAME,
        "embedding_dim": EMBEDDING_DIM,
        "chunk_source": CHUNKS_FILE,
        "canary_text": CANARY_TEXT,
        "canary_embedding": canary_vector.tolist(),
    }

    metadata_path = Path(METADATA_FILE)

    with metadata_path.open("w", encoding="utf-8") as file:
        json.dump(metadata, file, indent=2)

    print(f"Saved metadata to {metadata_path}")


# step 6: build the chroma index
def build_chroma_index(chunks: list[dict], vectors):
    """
    Chroma will store:
    - the vectors
    - the chunk ID
    - the original chunk text
    - some metadata about the chunk
    """

    # PersistentClient saves the Chroma database to a folder
    client = chromadb.PersistentClient(path=CHROMA_DIR)

    # create the collection
    collection = client.get_or_create_collection("shelfbrief")

    # add the chunks and their vectors to Chroma
    collection.upsert(
        # stable IDs allow to identify the chunks later
        ids = [chunk["id"] for chunk in chunks],

        # Chroma needs the embedding vectors
        embeddings = vectors.tolist(),

        # Chroma needs the original chunk text for retrieval
        documents = [chunk["text"] for chunk in chunks],

        # Chroma needs some metadata about the chunk
        metadatas = [
            {
                "doc_id": Path(chunk["doc_id"]).stem,
                "chunker": chunk["chunker"]
            }
            for chunk in chunks
        ],
    )

    print(f"Chroma index built with {len(chunks)} chunks")

    return collection


# step 7: test Chroma
def test_chroma_index(collection, model: SentenceTransformer):
    """
    Test whether chroma can find relevant chunks for a given query.
    """

    queries = [
    "Who handles a SEV1 incident?",
    "Where should employees ask general handbook questions?",
    "What expenses can Engineering employees claim?",
    "How do employees report phishing or document tampering?",
    "What is the current leave policy?",
    ]

    for query in queries:
        # convert the query into an embedding
        query_vector = model.encode(query, normalize_embeddings=True)

        # find the 3 most similar chunks
        results = collection.query(
            query_embeddings = query_vector.tolist(),
            n_results = 3
        )

        print("\nQuery:")
        print(query)
        print("\n3 most similar chunks:")
        
        for i, document in enumerate(results["documents"][0]):
            # get the stable ID of the returned chunk
            chunk_id = results["ids"][0][i]

            print(f"\nResult {i+1}: {chunk_id}")

            print(f"Document: {document[:300]}")

# step 8: build the FAISS index
def build_faiss_index(chunks: list[dict], vectors):
    """
    build a FAISS index to store the vectors and the chunk IDs
    """

    # FAISS works with Numpy arrays and expects the values to be float32
    matrix = np.array(vectors, dtype=np.float32)

    # create the FAISS index
    # IndexFlatIP uses inner product similarity
    index = faiss.IndexFlatIP(EMBEDDING_DIM)

    # add the vectors to the index
    index.add(matrix)

    # save the index to a file
    faiss.write_index(index, FAISS_FILE)
    print(f"\nFAISS index built: {index.ntotal} vectors")

    # FAISS identifies vectors by their position:
    #
    # 0 -> first vector
    # 1 -> second vector
    # 2 -> third vector
    #
    # it doesn't know the actual chunk IDs
    # mapping between the position and chunk ID is needed

    mapping = {
        str(i): chunk["id"]
        for i, chunk in enumerate(chunks)
    }

    # save the mapping to a json file
    with Path(FAISS_METADATA_FILE).open("w", encoding="utf-8") as file:
        json.dump(mapping, file, indent=2)
    print(f"Saved FAISS metadata to {FAISS_METADATA_FILE}")

    return index

# step 9: test FAISS
def test_faiss_index(index, chunks: list[dict], model: SentenceTransformer):
    """
    Test whether FAISS can find relevant chunks for a given query.
    """
    # use exactly the same query for a fair comparison
    queries = [
        "Who handles a SEV1 incident?",
        "Where should employees ask general handbook questions?",
        "What expenses can Engineering employees claim?",
        "How do employees report phishing or document tampering?",
        "What is the current leave policy?",
    ]

    for query in queries:
        # convert the question into an embedding using the same BGE model
        query_vector = model.encode(query, normalize_embeddings=True)

        # FAISS expects a 2-dimensional NumPy array
        query_vector = np.asarray(
            [query_vector],
            dtype="float32"
        )

        # search for the 3 closest vectors
        scores, indices = index.search(query_vector, 3)

        print("\nQuery:")
        print(query)
        print("\n3 most similar chunks:")

        for rank, vector_index in enumerate(indices[0]):
            # FAISS gives the position of the vector so the position is used to get the original chunk
            chunk = chunks[vector_index]

            print(f"\nResult {rank + 1}: {chunk['id']}")

            # similarity score returned by FAISS
            print(f"Score: {scores[0][rank]:.4f}")

            # print the first 300 characters of the chunk
            print(chunk["text"][:300])

    
# step 10: Main
if __name__ == "__main__":
    # load the chunks
    chunks = load_chunks(CHUNKS_FILE)
    print(f"Loaded {len(chunks)} chunks")

    # load the local BGE embedding model
    model = load_embedding_model()
    print(f"Loaded embedding model: {MODEL_NAME}")

    # convert all chunks into vectors
    vectors = embed_chunks(model, chunks)
    print(f"Number of vectors: {len(vectors)}")
    print(f"Embedding dimension: {len(vectors[0])}")

    # verify that the vectors have the dimension expected from the selected BGE model
    if len(vectors[0]) != EMBEDDING_DIM:
        raise ValueError(
            f"Expected embedding dimension {EMBEDDING_DIM}, "
            f"but got {len(vectors[0])}"
        )
    print("Embedding dimension check: OK")   

    # save information about embedding setup
    save_embedding_metadata(model)

    # build the Chroma index
    chroma_collection = build_chroma_index(chunks, vectors)

    # test Chroma retrieval
    test_chroma_index(chroma_collection, model)

    # build the FAISS index
    faiss_index = build_faiss_index(chunks, vectors)

    # test FAISS retrieval
    test_faiss_index(faiss_index, chunks, model)