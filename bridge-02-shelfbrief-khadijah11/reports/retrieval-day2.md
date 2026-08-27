# Retrieval — Day 2

> Golden recall@3 / recall@5, overall + stratified (short vs long docs, >= 800 words).
> Harness must exit non-zero if overall recall@5 < 0.55 with fixed-size chunker A.

## Overall


| Metric   | Value        |
| -------- | ------------ |
| recall@3 | 100% (15/15) |
| recall@5 | 100% (15/15) |


## Stratified (short vs long docs)


| Stratum            | recall@3     | recall@5     |
| ------------------ | ------------ | ------------ |
| short              | 100% (10/10) | 100% (10/10) |
| long (>=800 words) | 100% (5/5)   | 100% (5/5)   |


## Top 5 failing queries (retrieved vs expected IDs)

No failing queries. All 15 answerable golden questions retrieved the expected document within the top 3 results.

## A/B vector store table

| Package   | Ran? (command + row count) | What you learned | Shipped? |
| --------- | --------------------------- | ---------------- | -------- |
| chromadb  | Yes — `python -m src.shelfbrief.eval_retrieval`, 14 chunks indexed | Achieved 100% recall@3 and recall@5 on the 15 answerable golden questions. | Yes |
| faiss-cpu | Yes — `python -m src.shelfbrief.eval_retrieval`, 14 vectors | Achieved 100% recall@3 and recall@5, matching ChromaDB on the current golden fixture. | No |


Both vector stores produced identical retrieval performance on the current golden evaluation. ChromaDB was selected as the shipped vector store because it provides convenient persistence and stores the chunk documents and metadata alongside the embeddings.

## Self-check

The fixed-size LangChain chunker (chunker A) was evaluated separately using
the same BGE embedding model and golden questions.

Recall@5: 15/15 (100.00%)

The self-check passed because Recall@5 was above the required 0.55 threshold.
The harness exits with code 1 when Recall@5 falls below the threshold.