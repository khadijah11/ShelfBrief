from src.shelfbrief.generate import answer
from src.shelfbrief.retriever import (
    load_embedding_model,
    load_index_metadata,
    validate_embedding_model,
    load_chroma_collection,
)


def main():
    """
    Run the ShelfBrief command-line interface.
    """

    print("Loading ShelfBrief...")

    # Load embedding model
    model = load_embedding_model()

    # Load index metadata
    metadata = load_index_metadata()

    # Validate embedding model matches the index
    validate_embedding_model(
        model,
        metadata,
    )

    # Load Chroma collection
    collection = load_chroma_collection()

    print("ShelfBrief is ready!")
    print("Type your question, or type 'exit' to quit.\n")

    while True:

        # Get a question from the user
        query = input("You: ").strip()

        # Exit commands
        if query.lower() in {"exit", "quit"}:
            print("\nGoodbye!")
            break

        # Ignore empty input
        if not query:
            continue

        try:

            # Run the complete RAG pipeline
            final_answer, refused = answer(
                query,
                model,
                collection,
            )

            print("\nShelfBrief:")

            print(final_answer)

            print()

        except Exception as error:

            print(
                f"\nAn error occurred: {error}\n"
            )


if __name__ == "__main__":
    main()