# Concepts Check

Context recall measures whether the retrieval context contains the information needed to answer the question.

Faithfulness measures whether the generated answer is actually supported by the retrieved context instead of making up information. 

If I only change the chunking strategy, context recall is the metric most directly affected because chunking changes what pieces of information are available for retrieval. Faithfulness should not directly change just because the chunks are split differently, although it could be indirectly affected if the retrieved context becomes clearer or more complete. 

Therefore, chunking is mainly evaluated by how well it helps the retriever bring the necessary information into the context, while faithfulness evaluates how well the generation stays grounded in that context.