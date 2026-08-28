# Eval Day A/B: run RAGAS + DeepEval on 100% of fixtures/questions.json.
# Hard contract #2: every "final" run must process 100% of golden rows.
# Hard contract #3: support --estimate (project cost from fixture count x
# model pricing) before a full eval; abort non-zero over COST_CAP_USD unless
# --override-cost-cap is passed and logged in the run jsonl.
# Log every call to runs/<iso>.jsonl per Day 3 step 2 schema.

import os
import json
import time
import asyncio
import argparse
import sys

from dotenv import load_dotenv
from openai import (
    APIConnectionError,
    APITimeoutError,
    AsyncOpenAI,
    RateLimitError,
)
from deepeval.config.settings import get_settings
from deepeval.models import GeminiModel, OpenRouterModel
from ragas.llms import llm_factory
from pathlib import Path
from ragas.metrics.collections import ContextRecall, Faithfulness
from instructor.exceptions import IncompleteOutputException
from google.genai.errors import ClientError as GoogleClientError
from deepeval.test_case import LLMTestCase
from deepeval.metrics import ContextualRecallMetric, FaithfulnessMetric
from tenacity import RetryError

from src.shelfbrief.eval_retrieval import (
    load_questions,
)

from src.shelfbrief.retriever import (
    load_embedding_model,
    load_index_metadata,
    validate_embedding_model,
    load_chroma_collection,
    retrieve,
)

from src.shelfbrief import generate as generate_module


# step 1: configuration

load_dotenv()

QUESTIONS_FILE = "fixtures/questions.json"

TOP_K = 5

OUTPUT_FILE = "runs/eval-a-dataset.json"

# maximum allowed projected evaluation cost
COST_CAP_USD = float(
    os.getenv("COST_CAP_USD", "5.00")
)

# estimated cost per fixture row
COST_PER_FIXTURE_USD = float(
    os.getenv("COST_PER_FIXTURE_USD", "0.01")
)

# DeepEval's default outer budget is 180s per test case. The free
# OpenRouter Nemotron model often queues longer than that, which
# surfaces as tenacity.RetryError and aborts before 100% of rows.
# Raise the budget in-process (do not persist to dotenv).
_deepeval_settings = get_settings()
with _deepeval_settings.edit(persist=False):
    _deepeval_settings.DEEPEVAL_PER_ATTEMPT_TIMEOUT_SECONDS_OVERRIDE = 180
    _deepeval_settings.DEEPEVAL_PER_TASK_TIMEOUT_SECONDS_OVERRIDE = 600

DEEPEVAL_TRANSIENT_ERRORS = (
    RateLimitError,
    GoogleClientError,
    TimeoutError,
    asyncio.TimeoutError,
    RetryError,
    APITimeoutError,
    APIConnectionError,
)


# step 2: build a reference for evaluation
def get_reference(question: dict) -> str:
    """
    Return the reference text used by retrieval evaluation.

    Most answerable questions already have an expected_anchor.
    Special cases q-008 and q-009 need an explicit convention.
    """

    # most questions already have a golden reference
    if question["expected_anchor"] is not None:
        return question["expected_anchor"]

    # q-008 is underspecified and has two valid department-specific caps
    if question["id"] == "q-008":
        return (
            "Engineering staff may claim up to ₹60,000 every "
            "24 months toward a laptop or workstation refresh, "
            "while Sales staff may claim up to ₹45,000 every "
            "24 months toward a laptop refresh."
        )

    # q-009 is intentionally unanswerable
    if question["id"] == "q-009":
        return (
            "The requested information is not present "
            "in the provided corpus."
        )

    return ""


# step 3: retrieve contexts for every fixture question
def build_eval_dataset(
    questions: list[dict],
    model,
    collection,
) -> list[dict]:
    """
    Retrieve TOP_K chunks for every fixture question
    and return one evaluation row per question.
    """

    eval_rows = []

    # process every question, including unanswerable ones
    for question in questions:

        # retrieve the top chunks
        results = retrieve(
            question["question"],
            model,
            collection,
            top_k=TOP_K
        )

        # build one evaluation row
        row = {
            "id": question["id"],
            "question": question["question"],
            "answerable": question["answerable"],
            "expected_doc_id": question["expected_doc_id"],
            "reference": get_reference(question),

            "retrieved_contexts": [
                result["text"]
                for result in results
            ],

            "retrieved_chunk_ids": [
                result["chunk_id"]
                for result in results
            ],

            "similarity_scores": [
                result["similarity_score"]
                for result in results
            ],
        }

        eval_rows.append(row)

        print(
            f"Retrieved {question['id']} "
            f"({len(results)} chunks)"
        )

    return eval_rows


# step 4: save the evaluation dataset
def save_eval_dataset(
    eval_rows: list[dict],
    output_file: str = OUTPUT_FILE,
) -> None:
    """
    Save the retrieved evaluation dataset to JSON.
    """

    output_path = Path(output_file)

    # create runs/ if needed
    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    # write the dataset
    with output_path.open(
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            eval_rows,
            file,
            indent=2,
            ensure_ascii=False
        )

    print(
        f"\nSaved {len(eval_rows)} evaluation rows "
        f"to {output_path}"
    )


# step 4b: build the Eval Day B (generation/faithfulness) dataset
def build_generation_eval_dataset(
    questions: list[dict],
    model,
    collection,
) -> list[dict]:
    """
    Run the full answer() pipeline (retrieve -> refusal check ->
    generate -> cite -> validate) for every fixture question, and
    capture exactly the chunks that fed generation so faithfulness
    can be scored against the same context the model actually saw.

    answer()'s (query, model, collection) -> (answer, refused)
    contract is relied on by tests/test_generate.py, so instead of
    changing its return type we repeat its (deterministic,
    embedding-only, no extra LLM cost) retrieval call here at
    generate_module.TOP_K to recover the retrieved chunks.
    """

    rows = []

    for question in questions:

        final_answer, refused = generate_module.answer(
            question["question"],
            model,
            collection,
        )

        retrieved_chunks = retrieve(
            question["question"],
            model,
            collection,
            top_k=generate_module.TOP_K,
        )

        rows.append(
            {
                "id": question["id"],
                "question": question["question"],
                "answerable": question["answerable"],
                "generated_answer": final_answer,
                "refused": refused,
                "retrieved_contexts": [
                    chunk["text"]
                    for chunk in retrieved_chunks
                ],
                "retrieved_chunk_ids": [
                    chunk["chunk_id"]
                    for chunk in retrieved_chunks
                ],
            }
        )

        print(
            f"Generated {question['id']} "
            f"(refused={refused})"
        )

    return rows


# step 5: run RAGAS Context Recall
def run_ragas_context_recall(
    eval_rows: list[dict],
):
    """
    Run RAGAS Context Recall on the evaluation dataset.
    """

    ragas_rows = []

    for row in eval_rows:

        ragas_rows.append(
            {
                "user_input": row["question"],
                "retrieved_contexts": row["retrieved_contexts"],
                "reference": row["reference"],
            }
        )

    print(
        f"\nPrepared {len(ragas_rows)} rows for RAGAS"
    )

    # collections.ContextRecall is not accepted by evaluate(). Score with
    # ascore() instead. Default instructor max_tokens is 1024, which truncates
    # the classification JSON (IncompleteOutputException). Score one row at a
    # time so a free/small model is not hit with 16 parallel calls.
    google_key = os.environ.get("GOOGLE_API_KEY")
    if google_key:
        judge_model = "gemini-3.6-flash"
        client = AsyncOpenAI(
            api_key=google_key,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        )
        # Google's free tier for gemini-3.6-flash allows only 5
        # generate_content requests/minute. Pace calls so we stay
        # under quota instead of relying on retries alone.
        min_seconds_between_calls = 13
    else:
        judge_model = "nvidia/nemotron-3.5-lightning:free"
        client = AsyncOpenAI(
            api_key=os.environ["OPENROUTER_API_KEY"],
            base_url="https://openrouter.ai/api/v1",
        )
        min_seconds_between_calls = 0

    judge_llm = llm_factory(
        judge_model,
        client=client,
        max_tokens=4096,
    )

    metric = ContextRecall(
        llm=judge_llm
    )

    async def score_rows():
        scored = []
        next_allowed_at = 0.0
        for index, row in enumerate(ragas_rows):
            last_error = None
            for attempt in range(5):
                wait = next_allowed_at - time.monotonic()
                if wait > 0:
                    await asyncio.sleep(wait)
                try:
                    scored.append(await metric.ascore(**row))
                    next_allowed_at = (
                        time.monotonic() + min_seconds_between_calls
                    )
                    print(
                        f"RAGAS {eval_rows[index]['id']}: "
                        f"{scored[-1].value}"
                    )
                    last_error = None
                    break
                except (IncompleteOutputException, RateLimitError) as error:
                    last_error = error
                    # Rate limits reset per-minute; back off much longer
                    # than the truncated-output case, which just needs
                    # a quick retry.
                    backoff = (
                        20 * (attempt + 1)
                        if isinstance(error, RateLimitError)
                        else 2 ** attempt
                    )
                    next_allowed_at = time.monotonic() + min_seconds_between_calls
                    print(
                        f"  {eval_rows[index]['id']} failed "
                        f"({type(error).__name__}); retrying in "
                        f"{backoff}s (attempt {attempt + 1}/5)"
                    )
                    await asyncio.sleep(backoff)
            if last_error is not None:
                raise last_error
        return scored

    scores = asyncio.run(score_rows())
    values = [float(score.value) for score in scores]

    validate_full_coverage(
        expected_count=len(eval_rows),
        actual_count=len(values),
        evaluation_name="RAGAS Context Recall",
    )

    mean_score = sum(values) / len(values)

    result = {
        "metric": "context_recall",
        "judge_model": judge_model,
        "row_count": len(values),
        "mean": mean_score,
        "per_row": [
            {
                "id": eval_rows[i]["id"],
                "context_recall": values[i],
            }
            for i in range(len(values))
        ],
    }

    result_path = Path("runs/eval-a-ragas.json")
    result_path.parent.mkdir(parents=True, exist_ok=True)
    with result_path.open("w", encoding="utf-8") as file:
        json.dump(result, file, indent=2)

    print("\n========== RAGAS RESULTS ==========")
    print(f"rows: {result['row_count']}")
    print(f"mean context recall: {mean_score:.4f}")
    print(f"saved {result_path}")

    return result


# step 5b: run RAGAS Faithfulness (Eval Day B)
def run_ragas_faithfulness(
    generation_rows: list[dict],
):
    """
    Run RAGAS Faithfulness on the generation evaluation dataset.

    Skips refused rows: faithfulness measures whether claims in the
    generated answer are grounded in retrieved context, and a
    refusal is a fixed template with no factual claims to check
    (see reports/bottleneck.md's refuse_correct category).
    """

    scorable_rows = [
        row for row in generation_rows if not row["refused"]
    ]
    skipped_count = len(generation_rows) - len(scorable_rows)

    ragas_rows = []
    for row in scorable_rows:
        ragas_rows.append(
            {
                "user_input": row["question"],
                "response": row["generated_answer"],
                "retrieved_contexts": row["retrieved_contexts"],
            }
        )

    print(
        f"\nPrepared {len(ragas_rows)} rows for RAGAS faithfulness "
        f"({skipped_count} refused rows skipped)"
    )

    # same judge-model selection + pacing/retry pattern as
    # run_ragas_context_recall, see the comments there.
    google_key = os.environ.get("GOOGLE_API_KEY")
    if google_key:
        # judge_model = "gemini-3.6-flash"
        judge_model = "gemini-3.1-flash-lite"
        client = AsyncOpenAI(
            api_key=google_key,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        )
        min_seconds_between_calls = 13
    else:
        judge_model = "nvidia/nemotron-3.5-lightning:free"
        client = AsyncOpenAI(
            api_key=os.environ["OPENROUTER_API_KEY"],
            base_url="https://openrouter.ai/api/v1",
        )
        min_seconds_between_calls = 0

    judge_llm = llm_factory(
        judge_model,
        client=client,
        max_tokens=4096,
    )

    metric = Faithfulness(
        llm=judge_llm
    )

    async def score_rows():
        scored = []
        next_allowed_at = 0.0
        for index, row in enumerate(ragas_rows):
            last_error = None
            for attempt in range(5):
                wait = next_allowed_at - time.monotonic()
                if wait > 0:
                    await asyncio.sleep(wait)
                try:
                    scored.append(await metric.ascore(**row))
                    next_allowed_at = (
                        time.monotonic() + min_seconds_between_calls
                    )
                    print(
                        f"RAGAS faithfulness {scorable_rows[index]['id']}: "
                        f"{scored[-1].value}"
                    )
                    last_error = None
                    break
                except (IncompleteOutputException, RateLimitError) as error:
                    last_error = error
                    backoff = (
                        20 * (attempt + 1)
                        if isinstance(error, RateLimitError)
                        else 2 ** attempt
                    )
                    next_allowed_at = time.monotonic() + min_seconds_between_calls
                    print(
                        f"  {scorable_rows[index]['id']} failed "
                        f"({type(error).__name__}); retrying in "
                        f"{backoff}s (attempt {attempt + 1}/5)"
                    )
                    await asyncio.sleep(backoff)
            if last_error is not None:
                raise last_error
        return scored

    scores = asyncio.run(score_rows())
    values = [float(score.value) for score in scores]
    
    validate_full_coverage(
        expected_count=len(scorable_rows),
        actual_count=len(values),
        evaluation_name="RAGAS Faithfulness",
    )

    mean_score = sum(values) / len(values) if values else 0.0

    result = {
        "metric": "faithfulness",
        "judge_model": judge_model,
        "row_count": len(values),
        "skipped_refused_count": skipped_count,
        "mean": mean_score,
        "per_row": [
            {
                "id": scorable_rows[i]["id"],
                "faithfulness": values[i],
            }
            for i in range(len(values))
        ],
    }

    result_path = Path("runs/eval-b-ragas.json")
    result_path.parent.mkdir(parents=True, exist_ok=True)
    with result_path.open("w", encoding="utf-8") as file:
        json.dump(result, file, indent=2)

    print("\n========== RAGAS FAITHFULNESS RESULTS ==========")
    print(
        f"rows scored: {result['row_count']} "
        f"(skipped {skipped_count} refused)"
    )
    print(f"mean faithfulness: {mean_score:.4f}")
    print(f"saved {result_path}")

    return result


# step 6: run DeepEval Contextual Recall
def run_deepeval_contextual_recall(
    eval_rows: list[dict],
):
    """
    Run DeepEval Contextual Recall on the evaluation dataset.
    """

    print(
        f"\nPrepared {len(eval_rows)} rows for DeepEval"
    )

    # Match the RAGAS judge selection:
    # use Gemini when GOOGLE_API_KEY is available,
    # otherwise fall back to OpenRouter.
    google_key = os.environ.get("GOOGLE_API_KEY")

    if google_key:
        judge_model_name = "gemini-3.6-flash"

        judge_model = GeminiModel(
            model=judge_model_name,
            api_key=google_key,
        )

        # Same pacing as RAGAS for Gemini.
        min_seconds_between_calls = 13

    else:
        judge_model_name = (
            "nvidia/nemotron-3.5-lightning:free"
        )

        judge_model = OpenRouterModel(
            model=judge_model_name,
            api_key=os.environ["OPENROUTER_API_KEY"],
        )

        min_seconds_between_calls = 8

    per_row = []
    next_allowed_at = 0.0

    # Score one row at a time so the judge model is not
    # hit with parallel DeepEval requests.
    for row in eval_rows:

        test_case = LLMTestCase(
            input=row["question"],
            actual_output=row["reference"],
            expected_output=row["reference"],
            retrieval_context=row["retrieved_contexts"],
        )

        metric = ContextualRecallMetric(
            threshold=0.0,
            model=judge_model,
            async_mode=False,
            include_reason=False,
        )

        last_error = None

        for attempt in range(5):

            wait = (
                next_allowed_at
                - time.monotonic()
            )

            if wait > 0:
                time.sleep(wait)

            try:

                metric.measure(test_case)

                next_allowed_at = (
                    time.monotonic()
                    + min_seconds_between_calls
                )

                score = float(metric.score)

                per_row.append(
                    {
                        "id": row["id"],
                        "contextual_recall": score,
                    }
                )

                print(
                    f"DeepEval {row['id']}: "
                    f"{score}"
                )

                last_error = None
                break

            except Exception as error:

                last_error = error

                # Retry transient provider/timeout failures
                # instead of aborting the full 16-row run.
                backoff = 20 * (attempt + 1)

                print(
                    f"  {row['id']} failed "
                    f"({type(error).__name__}); retrying in "
                    f"{backoff}s (attempt {attempt + 1}/5)"
                )

                next_allowed_at = (
                    time.monotonic()
                    + min_seconds_between_calls
                )

                time.sleep(backoff)

        if last_error is not None:
            raise last_error

    values = [
        row["contextual_recall"]
        for row in per_row
    ]

    validate_full_coverage(
        expected_count=len(eval_rows),
        actual_count=len(per_row),
        evaluation_name="DeepEval Contextual Recall",
    )

    mean_score = (
        sum(values) / len(values)
        if values
        else 0.0
    )

    result = {
        "metric": "contextual_recall",
        "judge_model": judge_model_name,
        "row_count": len(per_row),
        "mean": mean_score,
        "per_row": per_row,
    }

    result_path = Path(
        "runs/eval-a-deepeval.json"
    )

    result_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with result_path.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            result,
            file,
            indent=2,
        )

    print(
        "\n========== DEEPEVAL RESULTS =========="
    )

    print(
        f"rows: {result['row_count']}"
    )

    print(
        f"mean contextual recall: "
        f"{mean_score:.4f}"
    )

    print(
        f"saved {result_path}"
    )

    return result


# step 6b: run DeepEval Faithfulness (Eval Day B)

def run_deepeval_faithfulness(
    generation_rows: list[dict],
) -> dict:
    """
    Run DeepEval Faithfulness on the generation evaluation dataset.

    Skips refused rows because a refusal is a fixed template with
    no factual claims to check against the retrieved context.
    """

    print(
        "\nStarting DeepEval Faithfulness evaluation..."
    )

    # only score answers that were actually generated
    scorable_rows = [
        row for row in generation_rows
        if not row["refused"]
    ]

    skipped_count = (
        len(generation_rows)
        - len(scorable_rows)
    )

    print(
        f"Scoring {len(scorable_rows)} rows "
        f"({skipped_count} refused rows skipped)"
    )

    # Match the judge-model selection used by
    # DeepEval Contextual Recall
    google_key = os.environ.get("GOOGLE_API_KEY")

    if google_key:
        # judge_model_name = "gemini-3.6-flash"
        judge_model_name = "gemini-3.1-flash-lite"
        judge_model = GeminiModel(
            model=judge_model_name,
            api_key=google_key,
        )

        # Same pacing used for Gemini elsewhere
        min_seconds_between_calls = 13

    else:

        judge_model_name = (
            "nvidia/nemotron-3.5-lightning:free"
        )

        judge_model = OpenRouterModel(
            model=judge_model_name,
            api_key=os.environ["OPENROUTER_API_KEY"],
        )

        min_seconds_between_calls = 8


    per_row = []

    next_allowed_at = 0.0


    # score one row at a time
    for row in scorable_rows:

        test_case = LLMTestCase(
            input=row["question"],
            actual_output=row["generated_answer"],
            retrieval_context=row["retrieved_contexts"],
        )

        metric = FaithfulnessMetric(
            threshold=0.0,
            model=judge_model,
            async_mode=False,
            include_reason=False,
        )

        last_error = None


        # retry transient failures
        for attempt in range(5):

            wait = (
                next_allowed_at
                - time.monotonic()
            )

            if wait > 0:
                time.sleep(wait)

            try:

                metric.measure(test_case)

                next_allowed_at = (
                    time.monotonic()
                    + min_seconds_between_calls
                )

                score = float(metric.score)

                per_row.append(
                    {
                        "id": row["id"],
                        "faithfulness": score,
                    }
                )

                print(
                    f"DeepEval faithfulness "
                    f"{row['id']}: {score}"
                )

                last_error = None

                break


            except Exception as error:

                last_error = error

                backoff = (
                    20 * (attempt + 1)
                )

                print(
                    f"  {row['id']} failed "
                    f"({type(error).__name__}); "
                    f"retrying in {backoff}s "
                    f"(attempt {attempt + 1}/5)"
                )

                next_allowed_at = (
                    time.monotonic()
                    + min_seconds_between_calls
                )

                time.sleep(backoff)


        # after 5 failed attempts,
        # stop instead of silently producing
        # an incomplete evaluation
        if last_error is not None:
            raise last_error


    values = [
        row["faithfulness"]
        for row in per_row
    ]

    validate_full_coverage(
        expected_count=len(scorable_rows),
        actual_count=len(per_row),
        evaluation_name="DeepEval Faithfulness",
    )

    mean_score = (
        sum(values) / len(values)
        if values
        else 0.0
    )


    result = {
        "metric": "faithfulness",
        "judge_model": judge_model_name,
        "row_count": len(per_row),
        "skipped_refused_count": skipped_count,
        "mean": mean_score,
        "per_row": per_row,
    }


    result_path = Path(
        "runs/eval-b-deepeval.json"
    )

    result_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with result_path.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            result,
            file,
            indent=2,
        )


    print(
        "\n========== DEEPEVAL FAITHFULNESS RESULTS =========="
    )

    print(
        f"rows scored: {result['row_count']} "
        f"(skipped {skipped_count} refused)"
    )

    print(
        f"mean faithfulness: "
        f"{mean_score:.4f}"
    )

    print(
        f"saved {result_path}"
    )

    return result


# step 7: log evaluation run preflight
def log_eval_preflight(
    fixture_count: int,
    projected_cost: float,
    cost_cap: float,
    override_cost_cap: bool,
) -> None:
    """
    Log the evaluation cost preflight decision.
    """

    runs_dir = Path("runs")
    runs_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    timestamp = time.strftime(
        "%Y-%m-%dT%H-%M-%S"
    )

    log_path = (
        runs_dir
        / f"{timestamp}-eval-preflight.jsonl"
    )

    log_record = {
        "fixture_count": fixture_count,
        "projected_cost_usd": projected_cost,
        "cost_cap_usd": cost_cap,
        "override_cost_cap": override_cost_cap,
    }

    with log_path.open(
        "w",
        encoding="utf-8",
    ) as file:

        file.write(
            json.dumps(log_record)
        )

        file.write("\n")

    print(
        f"Cost preflight logged to: {log_path}"
    )


# step 8: parse command-line arguments
def parse_args():
    """
    Parse command-line arguments for the evaluation harness.
    """

    parser = argparse.ArgumentParser(
        description="Run ShelfBrief evaluations."
    )

    parser.add_argument(
        "--estimate",
        action="store_true",
        help="Estimate evaluation cost and exit.",
    )

    parser.add_argument(
        "--override-cost-cap",
        action="store_true",
        help=(
            "Allow the evaluation to run even if the "
            "projected cost exceeds COST_CAP_USD."
        ),
    )

    return parser.parse_args()


# step 8: estimate evaluation cost
def estimate_cost(
    fixture_count: int,
) -> float:
    """
    Estimate the cost of a full evaluation run.

    The estimate is based on the number of fixture rows
    and the configured model pricing per fixture.
    """

    return (
        fixture_count
        * COST_PER_FIXTURE_USD
    )


# step 9: validate full coverage
def validate_full_coverage(
    expected_count: int,
    actual_count: int,
    evaluation_name: str,
) -> None:
    """
    Ensure a final evaluation processed every fixture row.
    """

    if actual_count != expected_count:

        raise RuntimeError(
            f"{evaluation_name} did not process all fixture rows. "
            f"Expected {expected_count}, "
            f"but got {actual_count}."
        )

    print(
        f"{evaluation_name}: "
        f"100% fixture coverage confirmed "
        f"({actual_count}/{expected_count})"
    )


# step 10: main method
if __name__ == "__main__":

    # 1. parse CLI arguments
    args = parse_args()

    # 2. load all fixture questions
    questions = load_questions(
        QUESTIONS_FILE
    )

    print(
        f"Loaded {len(questions)} fixture questions"
    )

    # 3. estimate the cost of a full evaluation run
    projected_cost = estimate_cost(
        len(questions)
    )
    
    print(
        f"Projected evaluation cost: "
        f"${projected_cost:.2f}"
    )

    # 4. --estimate should print the estimate and exit
    if args.estimate:

        print(
            "Estimate only. "
            "Evaluation not started."
        )

        sys.exit(0)

    # 5. stop the run if it exceeds the configured cost cap
    if (
        projected_cost > COST_CAP_USD
        and not args.override_cost_cap
    ):

        print(
            f"Projected cost ${projected_cost:.2f} "
            f"exceeds COST_CAP_USD "
            f"${COST_CAP_USD:.2f}."
        )

        print(
            "Evaluation aborted. "
            "Use --override-cost-cap to continue."
        )

        sys.exit(1)

    # 6. log the evaluation cost preflight
    log_eval_preflight(
        fixture_count=len(questions),
        projected_cost=projected_cost,
        cost_cap=COST_CAP_USD,
        override_cost_cap=args.override_cost_cap,
    )

    # 7. load the embedding model
    model = load_embedding_model()

    print(
        "Loaded embedding model"
    )

    # 8. load index metadata
    metadata = load_index_metadata()

    # 9. validate that the embedding model matches the index
    validate_embedding_model(
        model,
        metadata
    )

    # 10. load the Chroma collection
    collection = load_chroma_collection()

    print(
        f"Loaded Chroma collection with "
        f"{collection.count()} chunks"
    )


    # 11. retrieve contexts for every question
    eval_rows = build_eval_dataset(
        questions,
        model,
        collection
    )

    # 12. save the raw evaluation dataset
    save_eval_dataset(
        eval_rows
    )

    # # 13. run RAGAS Context Recall
    # print("\nStarting RAGAS Context Recall evaluation...")

    # ragas_result = run_ragas_context_recall(
    #      eval_rows
    # )

    # print("\nRAGAS Context Recall evaluation finished!")

    # print(ragas_result)

    # # 14. run DeepEval Contextual Recall
    # print("\nStarting DeepEval Contextual Recall evaluation...")

    # deepeval_result = run_deepeval_contextual_recall(
    #      eval_rows
    # )

    # print("\nDeepEval Contextual Recall evaluation finished!")

    # print(deepeval_result)

    # 15. build the generation eval dataset (Eval Day B)
    print("\nBuilding generation eval dataset (Eval Day B)...")

    generation_rows = build_generation_eval_dataset(
        questions,
        model,
        collection,
    )

    # 16. save the generation evaluation dataset
    save_eval_dataset(
        generation_rows,
        output_file="runs/eval-b-dataset.json",
    )

    # 17. run RAGAS Faithfulness
    print("\nStarting RAGAS Faithfulness evaluation...")

    ragas_faithfulness_result = run_ragas_faithfulness(
        generation_rows
    )

    print("\nRAGAS faithfulness evaluation finished!")

    print(ragas_faithfulness_result)

    # 18. run DeepEval Faithfulness
    print("\nStarting DeepEval Faithfulness evaluation...")

    deepeval_faithfulness_result = run_deepeval_faithfulness(
        generation_rows
    )

    print("\nDeepEval faithfulness evaluation finished!")

    print(deepeval_faithfulness_result)

