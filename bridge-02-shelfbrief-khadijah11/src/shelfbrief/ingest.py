from pathlib import Path

def load_corpus(corpus_dir: str = "bridge-02-corpus") -> list[dict[str, str]]:
    """
    Load all Markdown documents from the corpus.

    Ingestion is responsible for:
    1. Finding the documents
    2. Reading their text
    3. Giving each document a stable ID

    Chunking is handled separately in chunking.py.
    """

    # create a Path object pointing to our corpus directory
    corpus_path = Path(corpus_dir)

    # this will store all the documents we find
    documents = []

    # iterate over all files in the corpus directory
    for file_path in sorted(corpus_path.glob("**/*.md")):
        # read the file
        with open(file_path, "r", encoding="utf-8") as file:
            text = file.read()

        # give the document a stable ID
        doc_id = file_path.relative_to(corpus_path).as_posix()
        documents.append({"id": doc_id, "text": text})

    return documents

# Temporary test to check that ingestion works
if __name__ == "__main__":
    documents = load_corpus()

    print(f"Documents loaded: {len(documents)}")

    for document in documents:
        print(f"- {document['id']}")