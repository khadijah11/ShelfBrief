# Generation Model A/B Comparison

## Purpose

Compare Gemini 3.6 Flash with a second generation client/model
for answer quality, citation correctness, and refusal behaviour
in the ShelfBrief RAG pipeline.

## Models Compared


| Client       | Requested Model  | Actual Model                       |
| ------------ | ---------------- | ---------------------------------- |
| Google GenAI | gemini-3.6-flash | gemini-3.6-flash                   |
| OpenRouter   | openrouter/free  | nvidia/nemotron-3.5-lightning:free |


Note: OpenRouter was initially tested using the `openrouter/free`
router, which can dynamically select different free models.
Only the final four runs where the actual returned model was
consistently `nvidia/nemotron-3.5-lightning:free` are treated as
a controlled comparison.

## Test Results


| #   | Question                         | Gemini                      | NVIDIA Nemotron                 | Result                       |
| --- | -------------------------------- | --------------------------- | ------------------------------- | ---------------------------- |
| 1   | Earned leave days per year       | Correct, valid citation     | Correct, valid citation         | Tie                          |
| 2   | Sick leave under 2024 policy     | Correct and concise         | Correct with additional context | Gemini slightly more concise |
| 3   | Engineering hardware refresh cap | Correct, valid citation     | Correct, valid citation         | Tie                          |
| 4   | Laptop reimbursement cap         | Correct multi-source answer | Correct multi-source answer     | Tie                          |




## Summary

Both Gemini 3.6 Flash and NVIDIA Nemotron 3.5 Lightning
produced correct answers with valid citations for all four
controlled test queries.

Gemini generally produced slightly more concise responses.
NVIDIA Nemotron occasionally included additional relevant context.

Both models correctly handled a question requiring information
from multiple retrieved documents.

Given this small sample of four controlled queries, there was
no significant quality difference between the two models.

## Decision

Gemini remains the default generation model for ShelfBrief.

Reasons:

- Consistent fixed model identity
- Concise answers
- Correct citation behaviour in the tested queries
- Existing integration already works with the RAG pipeline

OpenRouter/NVIDIA Nemotron was successfully tested as the
second generation client/model for A/B comparison.