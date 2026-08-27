# Decision record — chunking

## Chunker A: `langchain-text-splitters`

- Command run: `python -m src.shelfbrief.chunking`
- Chunk count: 66
- Observations:
  - LangChain produced 66 chunks from the 10 documents in the corpus.
  - It produced relatively fine-grained chunks, but I observed several problematic boundaries.
  - Some policy statements were cut in the middle of a clause or sentence.
  - Lists were also split across chunks, sometimes without enough surrounding context to understand the list.
  - Chunk overlap helped recover some information in certain cases, but it did not prevent all problematic boundaries.



## Chunker B: `llama-index` (SentenceSplitte)

- Command run: `python -m src.shelfbrief.chunking`
- Chunk count: 14
- Observations:
  - LlamaIndex produced 14 chunks from the same 10 documents.
  - The chunks were larger and generally kept related policy information together.
  - Compared with LangChain, it was less likely to cut policy statements midway.
  - There was still an edge case in `on-call-escalation-ladder.md` where chunk `#0` ended with a dangling list marker `2`. and the next chunk contained the actual content.
  - Overall, the chunks were more coherent for this corpus despite this edge case.



## Default chosen

I chose `llama-index`'s `SentenceSplitter` as the default chunker for this corpus. I was initially unable to decide between the two approaches based only on their descriptions, so I experimented with both and tried different `chunk_size` and `chunk_overlap` values. After inspecting the actual chunks, LlamaIndex gave better results for this corpus because it generally preserved complete policy statements and related context instead of cutting them midway. Although it was not perfect, the LangChain output showed more frequent problematic sentence and list boundaries. Therefore, LlamaIndex was the better fit for the structure of this corpus.

## Evidence (>= 2 concrete corpus quotes)

1. **LlamaIndex — orphaned list marker:** In `on-call-escalation-ladder.md`, chunk `#0` ends with the literal text `2.`. The next chunk contains the actual content of item 2. This is an example of LlamaIndex producing an imperfect list boundary, although the surrounding policy content remains largely intact.
2. **LangChain — mid-clause cut:** In `on-call-escalation-ladder.md`, a LangChain chunk ends with:
  `The incident resolves at 2:50pm, and the on-call engineer who acknowledged it at 2:04pm owns the postmortem, due`
   The next chunk continues the sentence and eventually provides `within 5 business days.` This shows that the splitter cut the content in the middle of a clause rather than at a natural sentence boundary.
3. **LangChain — broken document list:** In `employee-handbook-index.md`, the `Documents in this handbook` list was split across chunks. One chunk ends with:
  `- **VPN and Device Access Runbook** — how to set up remote access, enroll a device, and request exceptions.`
   The remaining entries appear in the next chunk without the heading or the surrounding context that identifies them as part of the same list.
4. **Security/injection context:** In the `it-security-notes` example, the LangChain split can separate injected text from the surrounding disclaimer/context. This creates a retrieval risk because a chunk retrieved in isolation may contain the instruction without the context needed to interpret it correctly. In the observed LlamaIndex output, the disclaimer remained attached to the injected text.



## A/B package table


| Package                    | Ran? (command + row count)                      | What you learned                                                                                                                                                          | Shipped? |
| -------------------------- | ----------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------- |
| `langchain-text-splitters` | `python -m src.shelfbrief.chunking` — 66 chunks | Produced finer-grained chunks, but had more mid-clause and list-boundary cuts. Overlap sometimes helped recover context but did not consistently prevent poor boundaries. | No       |
| `llama-index`              | `python -m src.shelfbrief.chunking` — 14 chunks | Produced larger and generally more coherent chunks, preserving policy statements and surrounding context better for this corpus.                                          | Yes      |


