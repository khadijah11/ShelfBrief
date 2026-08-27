from langchain_text_splitters import RecursiveCharacterTextSplitter
from llama_index.core import Document
from llama_index.core.node_parser import SentenceSplitter

from .ingest import load_corpus

import json
from pathlib import Path

def chunk_with_langchain(documents: list[dict[str, str]]) -> list[dict[str, str]]:
    """
    Chunk the documents using the Langchain RecursiveCharacterTextSplitter.

    Input: 
        documents loaded by ingest.py

    Output: 
        a list fof chunks with:
        - stable chunk ID
        - original document ID
        - chunk text
        - name of the chunker used
    """

    # create the LangChain text splitter
    # chunk_size controls the approximate max size of each chunk
    # chunk_overlap controls the overlap between chunks - it keeps some text from the previous chunk so it is not lost at boundaries
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50,
    )

    # store all the chunks produced by this chunker
    chunks = []

    # go through every document loaded by ingest.py
    for doc in documents:

        # split the document into chunks
        split_texts = splitter.split_text(doc["text"])

        # give every chunka stable ID
        for index, text in enumerate(split_texts):
            chunks.append({
                "id": f"{doc['id']}#{index}",
                "doc_id": doc["id"],
                "text": text,
                "chunker": "langchain",
            })
    return chunks

def chunk_with_llamaindex(documents: list[dict[str, str]]) -> list[dict[str, str]]:
    """
    Chunk documents usinh LLamaIndex's SentenceSplitter

    LLamaIndex represnts chunks as Nodes.
    """

    # create the LlamaIndex sentence splitter
    # SentenceSplitter tries to keep sentence boundaries intact while creating chunks of the requested size
    splitter = SentenceSplitter(
        chunk_size=500,
        chunk_overlap=50,
    )

    # store all chunks produced by LlamaIndex Document object
    chunks = []

    # go through every document loaded by ingest.py
    for doc in documents:

        # convert the document text to a LlamaIndex Document object
        llama_document = Document(text=doc["text"])

        # split the document into LlamaIndex Nodes
        nodes = splitter.get_nodes_from_documents([llama_document])

        # convert each LlamaIndex Node to a chunk dictionary
        for index, node in enumerate(nodes):
            chunks.append({
                "id": f"{doc['id']}#{index}",
                "doc_id": doc["id"],
                "text": node.text,
                "chunker": "llamaindex",
            })
    return chunks

def save_chunks(chunks: list[dict[str, str]], output_path: str,) -> None:
    """
    Save all generated chunks to a JSON file.

    Each chunk contains:
    - id: stable chunk ID
    - doc_id: original document
    - text: chunk content
    - chunker: which chunking method created it
    """

    # create the output path.
    path = Path(output_path)

    path.parent.mkdir(parents=True, exist_ok=True)

    # write all chunks to the JSON file.
    with path.open("w", encoding="utf-8") as file:
        json.dump(
            chunks,
            file,
            indent=2,
            ensure_ascii=False,
        )

if __name__ == "__main__":
    
    # use ingest.py to load the original documents
    documents = load_corpus()

    print(f"Documents loaded: {len(documents)}")

    # run the first chunking approach.
    langchain_chunks = chunk_with_langchain(documents)

    # run the second chunking approach.
    llamaindex_chunks = chunk_with_llamaindex(documents)

    # save all LangChain chunks
    save_chunks(
        langchain_chunks,
        "runs/langchain-chunks.json",
    )

    # save all LlamaIndex chunks
    save_chunks(
        llamaindex_chunks,
        "runs/llamaindex-chunks.json",
    )

    # compare the basic output of both approaches.
    print(f"LangChain chunks: {len(langchain_chunks)}")
    print(f"LlamaIndex chunks: {len(llamaindex_chunks)}")

    # display one chunk from each approach so we can inspect the actual text produced by the two chunkers.
    if langchain_chunks:
        print("\n--- LangChain first chunk ---")
        print(langchain_chunks[0])

    if llamaindex_chunks:
        print("\n--- LlamaIndex first chunk ---")
        print(llamaindex_chunks[0]) 