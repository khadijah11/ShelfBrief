import json
from pathlib import Path

from sentence_transformers import SentenceTransformer

from src.shelfbrief.retriever import (
    load_embedding_model,
    load_index_metadata,
    validate_embedding_model,
    load_chroma_collection,
    retrieve,
)

from src.shelfbrief.retriever import (
    load_embedding_model,
    load_index_metadata,
    validate_embedding_model,
    load_chroma_collection,
    retrieve,
    load_faiss_index,
    load_chunks,
    retrieve_faiss,
)


# step 1: configuration

# file containing the golden retrieval questions
QUESTIONS_FILE = "fixtures/questions.json"

# number of chunks retrieved for evaluation
TOP_K = 5

# refusal threshold for unanswerable questions
REFUSAL_THRESHOLD = 0.25

REFUSAL_TEMPLATE = (
    "I'm sorry, but I can't answer that from the available company documents."
    )


# step 2: load the golden questions

def load_questions(path: str) -> list[dict]:
    """
    Load the golden questions from questions.json.

    Each question contains information such as:
    - id              -> stable question ID
    - question        -> user's query
    - answerable      -> whether the corpus contains an answer
    - expected_doc_id -> document we expect retrieval to find
    """

    questions_path = Path(path)

    # open and read the JSON file
    with questions_path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    # the actual questions are stored inside the top-level "questions" field
    return data["questions"]

# step 3: calculate document lengths

def get_document_lengths(
    corpus_dir: str = "bridge-02-corpus"
) -> dict[str, int]:
    """
    Count the number of words in each corpus document.

    Documents with 800 or more words will be classified
    as long documents.
    """

    corpus_path = Path(corpus_dir)

    document_lengths = {}

    # find all markdown documents in the corpus
    for file_path in corpus_path.glob("**/*.md"):

        # read the document
        text = file_path.read_text(
            encoding="utf-8"
        )

        # use the filename without .md as the document ID
        doc_id = file_path.stem

        # count whitespace-separated words
        word_count = len(text.split())

        document_lengths[doc_id] = word_count

    return document_lengths


# step 4: classify documents by length

def get_length_bucket(
    doc_id: str,
    document_lengths: dict[str, int]
) -> str:
    """
    Classify a document as short or long.

    800 words or more = long
    Less than 800 words = short
    """

    word_count = document_lengths[doc_id]

    if word_count >= 800:
        return "long"

    return "short"

# step 5: check whether a retrieved document is expected

def matches_expected_doc(
    retrieved_doc_id: str,
    expected_doc_id
) -> bool:
    """
    Check whether a retrieved document matches the expected document for a question.

    expected_doc_id can be:
    - a string
    - a list of acceptable document IDs
    """

    # if the fixture contains multiple acceptable documents, a match with ANY of them counts as a hit
    if isinstance(expected_doc_id, list):
        return retrieved_doc_id in expected_doc_id

    # otherwise compare the single expected document ID
    return retrieved_doc_id == expected_doc_id


# step 6: calculate recall@k

def evaluate_question(
    question: dict,
    model: SentenceTransformer,
    collection,
    document_lengths: dict[str, int]
) -> dict:
    """
    Run retrieval for one golden question and determine whether the expected document was found in the top 3 and top 5 results.
    """

    query = question["question"]
    expected_doc_id = question["expected_doc_id"]

    # retrieve the top 5 chunks
    results = retrieve(
        query,
        model,
        collection,
        top_k=TOP_K
    )

    top_score = (
        results[0]["similarity_score"]
        if results
        else 0
    )

    # check the first 3 retrieved chunks
    recall_at_3 = any(
        matches_expected_doc(
            result["doc_id"],
            expected_doc_id
        )
        for result in results[:3]
    )

    # check all 5 retrieved chunks
    recall_at_5 = any(
        matches_expected_doc(
            result["doc_id"],
            expected_doc_id
        )
        for result in results[:5]
    )

        # determine the length bucket of the expected document
    expected_doc_id_for_length = expected_doc_id

    # q-008 has multiple acceptable documents.
    # If any acceptable document is long, classify it as long.
    if isinstance(expected_doc_id_for_length, list):

        length_bucket = (
            "long"
            if any(
                document_lengths[doc_id] >= 800
                for doc_id in expected_doc_id_for_length
            )
            else "short"
        )

    else:

        length_bucket = get_length_bucket(
            expected_doc_id_for_length,
            document_lengths
        )

    return {
        "question_id": question["id"],
        "question": query,
        "expected_doc_id": expected_doc_id,
        "retrieved": [
            result["doc_id"]
            for result in results
        ],
        "top_score": top_score,
        "recall_at_3": recall_at_3,
        "recall_at_5": recall_at_5,
        "length_bucket": length_bucket,
    }


# step 7: evaluate FAISS retrieval

def evaluate_faiss_question(
    question: dict,
    model: SentenceTransformer,
    faiss_index,
    faiss_chunks: list[dict]
) -> dict:
    """
    Run FAISS retrieval for one golden question
    and determine whether the expected document
    was found in the top 3 and top 5 results.
    """

    query = question["question"]
    expected_doc_id = question["expected_doc_id"]

    # retrieve the top 5 chunks from FAISS
    results = retrieve_faiss(
        query,
        model,
        faiss_index,
        faiss_chunks,
        top_k=TOP_K
    )

    # check the first 3 retrieved chunks
    recall_at_3 = any(
        matches_expected_doc(
            result["doc_id"],
            expected_doc_id
        )
        for result in results[:3]
    )

    # check all 5 retrieved chunks
    recall_at_5 = any(
        matches_expected_doc(
            result["doc_id"],
            expected_doc_id
        )
        for result in results[:5]
    )

    return {
        "question_id": question["id"],
        "question": query,
        "expected_doc_id": expected_doc_id,
        "retrieved": [
            result["doc_id"]
            for result in results
        ],
        "recall_at_3": recall_at_3,
        "recall_at_5": recall_at_5,
    }


# step 8: main

if __name__ == "__main__":

    # load all golden questions
    questions = load_questions(QUESTIONS_FILE)

    print(
        f"Loaded {len(questions)} golden questions"
    )

        # load word counts for all corpus documents
    document_lengths = get_document_lengths()

    print("\n========== DOCUMENT LENGTHS ==========")

    for doc_id, word_count in sorted(
        document_lengths.items()
    ):

        bucket = get_length_bucket(
            doc_id,
            document_lengths
        )

        print(
            f"{doc_id}: "
            f"{word_count} words "
            f"({bucket})"
        )

    # load the BGE model
    model = load_embedding_model()

    print(
        "Loaded embedding model"
    )

    # load the metadata saved during indexing
    metadata = load_index_metadata()

    # make sure the query embedding model matches the model used to create the index
    validate_embedding_model(
        model,
        metadata
    )

    # load the Chroma collection created during indexing
    collection = load_chroma_collection()

    print(
        f"Loaded Chroma collection with "
        f"{collection.count()} chunks"
    )

        # load the FAISS index
    faiss_index = load_faiss_index()

    # load the same chunks used to create the FAISS index
    faiss_chunks = load_chunks()

    print(
        f"Loaded FAISS index with "
        f"{faiss_index.ntotal} vectors"
    )

    # store evaluation results here
    results = []

    # evaluate every golden question
    for question in questions:

        # questions marked answerable=false are not included in recall scoring because there is no expected document
        if question["answerable"] is False:
            # print(
            #     f"\nSkipping {question['id']} "
            #     f"(answerable=false)"
            # )
            results_for_unanswerable = retrieve(
            question["question"],
            model,
            collection,
            top_k=TOP_K
            )

            top_score = (
                results_for_unanswerable[0]["similarity_score"]
                if results_for_unanswerable
                else 0
            )

            print(
                f"\n{question['id']} (answerable=false): "
                f"Top score={top_score:.4f}"
            )

            print(
                f"Retrieved: "
                f"{[result['doc_id'] for result in results_for_unanswerable]}"
            )
            continue

        result = evaluate_question(
            question,
            model,
            collection,
            document_lengths
        )

        results.append(result)

        print(
            f"\n{result['question_id']}: "
            f"Top score={result['top_score']:.4f} "
            f"Recall@3={result['recall_at_3']} "
            f"Recall@5={result['recall_at_5']}"
        )

        print(
            f"Expected: {result['expected_doc_id']}"
        )

        print(
            f"Retrieved: {result['retrieved']}"
        )
        
    # calculate the overall recall
    # count how many questions were successfully retrieved within the top 3 results
    recall_at_3_hits = sum(
        result["recall_at_3"] 
        for result in results
    )

    # count how many questions were successfully retrieved within the top 5 results
    recall_at_5_hits = sum(
        result["recall_at_5"] 
        for result in results
    )

    # total number of answerable questions
    total_questions = len(results)

    # calculate recall@3
    recall_at_3 = (
        recall_at_3_hits / total_questions
        if total_questions > 0 
        else 0
    )

    # calculate recall@5
    recall_at_5 = (
        recall_at_5_hits / total_questions
        if total_questions > 0 
        else 0
    )

    print("\n========== OVERALL RETRIEVAL RESULTS ==========")

    print(
        f"Scored questions: {total_questions}"
    )

    print(
        f"Recall@3: "
        f"{recall_at_3_hits}/{total_questions} "
        f"({recall_at_3:.2%})"
    )

    print(
        f"Recall@5: "
        f"{recall_at_5_hits}/{total_questions} "
        f"({recall_at_5:.2%})"
    )

    # calculate recall separately for short and long documents

    print("\n========== STRATIFIED RETRIEVAL RESULTS ==========")

    for bucket in ["short", "long"]:

        # get questions belonging to this document-length bucket
        bucket_results = [
            result
            for result in results
            if result["length_bucket"] == bucket
        ]

        bucket_total = len(bucket_results)

        # count recall@3 hits
        bucket_recall_at_3_hits = sum(
            result["recall_at_3"]
            for result in bucket_results
        )

        # count recall@5 hits
        bucket_recall_at_5_hits = sum(
            result["recall_at_5"]
            for result in bucket_results
        )

        # calculate recall@3
        bucket_recall_at_3 = (
            bucket_recall_at_3_hits / bucket_total
            if bucket_total > 0
            else 0
        )

        # calculate recall@5
        bucket_recall_at_5 = (
            bucket_recall_at_5_hits / bucket_total
            if bucket_total > 0
            else 0
        )

        print(
            f"\n{bucket.upper()} DOCUMENTS"
        )

        print(
            f"Questions: {bucket_total}"
        )

        print(
            f"Recall@3: "
            f"{bucket_recall_at_3_hits}/{bucket_total} "
            f"({bucket_recall_at_3:.2%})"
        )

        print(
            f"Recall@5: "
            f"{bucket_recall_at_5_hits}/{bucket_total} "
            f"({bucket_recall_at_5:.2%})"
        )

    print("\n========== FAISS RETRIEVAL RESULTS ==========")

    # store FAISS evaluation results here
    faiss_results = []

    # evaluate every answerable golden question
    for question in questions:

        # skip unanswerable questions
        if question["answerable"] is False:
            continue

        result = evaluate_faiss_question(
            question,
            model,
            faiss_index,
            faiss_chunks
        )

        faiss_results.append(result)

        print(
            f"\n{result['question_id']}: "
            f"Recall@3={result['recall_at_3']} "
            f"Recall@5={result['recall_at_5']}"
        )

        print(
            f"Expected: {result['expected_doc_id']}"
        )

        print(
            f"Retrieved: {result['retrieved']}"
        )


    # calculate FAISS overall recall

    faiss_recall_at_3_hits = sum(
        result["recall_at_3"]
        for result in faiss_results
    )

    faiss_recall_at_5_hits = sum(
        result["recall_at_5"]
        for result in faiss_results
    )

    faiss_total_questions = len(faiss_results)

    faiss_recall_at_3 = (
        faiss_recall_at_3_hits / faiss_total_questions
        if faiss_total_questions > 0
        else 0
    )

    faiss_recall_at_5 = (
        faiss_recall_at_5_hits / faiss_total_questions
        if faiss_total_questions > 0
        else 0
    )


    print("\n========== FAISS OVERALL RESULTS ==========")

    print(
        f"Scored questions: "
        f"{faiss_total_questions}"
    )

    print(
        f"Recall@3: "
        f"{faiss_recall_at_3_hits}/{faiss_total_questions} "
        f"({faiss_recall_at_3:.2%})"
    )

    print(
        f"Recall@5: "
        f"{faiss_recall_at_5_hits}/{faiss_total_questions} "
        f"({faiss_recall_at_5:.2%})"
    )