# Eval Day A — Framework scoring (retrieval)

> Run RAGAS + DeepEval on 100% of golden fixtures. Side-by-side with golden recall@k.

## Side-by-side

| Metric | Value |
| ------ | ----- |
| RAGAS context recall | **1.0000 (16/16 rows)** |
| DeepEval contextual recall | **0.9375 (16/16 rows)** |
| Golden recall@3 | **15/15** |
| Golden recall@5 | **15/15** |

## A/B eval framework table (real row counts, 100% of fixtures)

| Package | Ran? (command + row count) | What you learned | Shipped? |
| ------- | --------------------------- | ---------------- | -------- |
| ragas | **Yes — `python -m src.shelfbrief.eval_harness`, 16/16 rows** | RAGAS Context Recall successfully evaluated all 16 golden fixtures. Mean context recall was **1.0000**. | **Yes — default grading framework** |
| deepeval | **Yes — `python -m src.shelfbrief.eval_harness`, 16/16 rows** | DeepEval Contextual Recall successfully evaluated all 16 golden fixtures. Mean contextual recall was **0.9375**. It agreed with RAGAS on 15 rows and scored **q-009 = 0.0**, where RAGAS scored 1.0, showing a difference in how the frameworks/judges handle the unanswerable fixture. | **Yes — twin evaluation framework** |

## Framework comparison

Both frameworks completed evaluation on **100% of the same 16 golden fixtures** using the same judge model, `gemini-3.6-flash`.

- **RAGAS:** 1.0000 mean context recall
- **DeepEval:** 0.9375 mean contextual recall
- **Agreement:** 15/16 rows
- **Disagreement:** `q-009`, scored **1.0 by RAGAS** and **0.0 by DeepEval**

The disagreement appears to reflect a difference in metric/judge interpretation of the unanswerable or "not in corpus" fixture rather than a retrieval failure.