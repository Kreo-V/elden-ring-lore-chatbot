# How the enhanced RAG chatbot works

This document describes the current FastAPI application's implementation. The source of truth is `backend/rag_pipeline.py`, with request handling in `backend/main.py`, presentation in `backend/personas.py`, and browser context selection in `frontend/conversation-history.mjs`.

## 1. Why use retrieval-augmented generation?

A language model can generate plausible explanations without knowing whether they match the project's sources. RAG adds an explicit retrieval step: search a chosen collection, supply the selected passages to the model, and ask it to answer from that evidence.

Here, the domain is Elden Ring lore and the collection is fixed to two supplied PDFs. The model's weights are not updated. Adding chat history does not train the model, and changing a character's personality does not create another knowledge base.

The design combines semantic similarity with lightweight lexical rules because a semantically similar passage is not always the best biography or relationship explanation for a named character. These enhancements aim to improve source selection; they are not a measured guarantee of correctness.

## 2. Ingestion and indexing

At startup, `PipelineRuntime.initialize()` validates configuration and builds one chain in a single-thread executor. Startup does not block the liveness endpoint; readiness stays unavailable until initialization finishes.

1. **Validate the collection.** `validate_corpus()` requires exactly the two expected filenames at the configured PDF directory's top level and rejects empty files. The loader subsequently uses the recursive `**/*.pdf` glob, so keep nested PDF directories empty to preserve the intended two-document corpus.
2. **Load PDF pages.** LangChain's `DirectoryLoader` uses `PyPDFLoader` to extract page text. Documents retain source filenames and zero-based page metadata. The supplied PDFs total 136 pages.
3. **Split text.** `RecursiveCharacterTextSplitter` targets 800 characters per chunk with 120 characters of overlap. Overlap helps retain context around boundaries, but it cannot guarantee complete sentences or complete character sections.
4. **Embed locally.** `HuggingFaceEmbeddings` loads `all-MiniLM-L6-v2`. Each passage is represented as a numeric vector for semantic search. The embedding model can be downloaded on first use; the Docker build caches it.
5. **Build Chroma.** `Chroma.from_documents()` indexes the passages and their metadata. No persistent index directory is configured here; the index is constructed again when the process restarts.

The original notebooks use a 500-character chunk size, 50-character overlap, and retrieval `k=3`. Those remain recorded in `BaselineConfig` for historical comparison. The application builder uses the enhanced `ProductionConfig`: 800/120 and up to four selected passages.

## 3. Validate the question and choose conversation context

The browser sends `POST /api/chat` with the question, persona, and optional history. Pydantic rejects unsupported personas, extra fields, whitespace-only questions, and malformed history. Questions are limited to 2,000 characters. History must consist of alternating user/assistant pairs, with at most six messages.

The browser keeps the full saved transcript for display but sends only the latest three successful exchanges. Failed or interrupted exchanges are excluded. It drops older complete pairs as needed to keep its serialized question/history payload under approximately 8,000 bytes; the server's default request limit is 8,192 bytes. This is a small bounded memory window, not unlimited recall.

`prepare_chain_input()` distinguishes standalone questions from likely follow-ups using pronouns and reference phrases, plus continuations such as “tell me more” or “what happened next.” This is a heuristic and can misclassify an ambiguous question.

- A standalone question clears supplied history before retrieval and generation, reducing contamination from a previous topic.
- A question containing a likely back-reference keeps the bounded history. LangChain's history-aware retriever asks the Groq model to rewrite it into a standalone search query.
- A bare one-to-three-word subject without an interrogative, such as `Ranni`, is normalized to an identity question such as `Who or what is Ranni?`.

For example, after “Who is Queen Marika?”, “Who is her consort?” can use the earlier exchange to resolve “her.” This does not make the earlier generated answer an independent source of lore. The grounding prompt explicitly treats history as reference-resolution context rather than factual evidence.

## 4. Retrieve and rank evidence

### Semantic candidates

The normalized or rewritten query is embedded using the same model as the passages. Chroma retrieves up to 12 semantically relevant documents.

### Exact-term candidate expansion

`query_focus_terms()` extracts meaningful lowercase terms, removes a small stopword set, and normalizes possessives. `merge_retrieval_candidates()` scans corpus chunks for whole-word matches and merges those with semantic results, deduplicating by source, page, and passage text.

This is **not** BM25 or a learned hybrid-search service. It is deterministic lexical candidate expansion intended to keep direct named-character passages available even when vector search misses them. Exact-term matching also uses topical words, not a full named-entity recognizer.

### Lexical reranking and trimming

`rank_retrieved_documents()` scores and filters the merged candidates using rules including:

- Query-term occurrence, with capped frequency bonuses.
- Extra weight for terms near a passage's beginning or a line boundary.
- Identity-query patterns that connect a subject to roles such as queen, witch, daughter, or consort.
- Adding `consort` as a search term for spouse/husband questions.
- Deprioritizing recognized speculative passages unless the question asks about theories. The implementation includes a corpus-specific marker for one known theory page.
- Selecting no more than two passages per source page to avoid filling the context with one page's overlapping chunks.
- Trimming preceding lines before the first matched subject where supported by the document object, to reduce leakage from a previous section.

The result is **up to four passages**, possibly fewer after filtering. The trimming logic is heuristic; it does not fully parse the PDF's section hierarchy. Corpus-specific rules need review if the collection changes.

## 5. Generate a grounded answer

`create_stuff_documents_chain()` places the selected passages into the prompt. `create_retrieval_chain()` connects the history-aware retriever to this generation step.

The generation model is `openai/gpt-oss-20b`, accessed through `ChatGroq`. It uses temperature 0, low reasoning effort, no returned reasoning trace, and a 260-token answer cap. Low temperature does not promise identical answers or factual accuracy.

The prompts instruct the model to:

- Answer using factual support from retrieved PDF text.
- Preserve speculation, uncertainty, and disagreement instead of turning them into canon.
- Respect character section boundaries and avoid assigning one subject's actions to another.
- Lead with a direct answer and usually use one paragraph of 2–5 sentences, up to 110 words.
- Return `I cannot answer based on the provided domain data.` when evidence is unavailable.

These are model instructions, not formal verification. There is no entailment checker validating every sentence against the PDFs. The original corpus itself may be incomplete, speculative, or inaccurate.

Typical provider requests per successful answer, before retries:

| Question / mode | Calls to Groq |
| --- | --- |
| Standalone, neutral archive | One answer-generation call |
| Follow-up with retained history, neutral archive | Query rewrite + answer generation |
| Standalone, character mode | Answer generation + character rewrite |
| Follow-up with retained history, character mode | Query rewrite + answer generation + character rewrite |

The character rewrite is skipped when the answer is exactly the unknown-answer fallback. Provider retries can increase the actual number of requests and latency.

## 6. Character presentation

`persona_instruction()` adds a style instruction before grounded generation. Ranni uses a composed, reserved voice and occasional archaic wording; Melina uses reflective, compassionate guidance. The neutral archive keeps explanations plain.

For Ranni and Melina, `present_character_answer()` then makes a separate call to the same Groq model. It receives the generated answer and asks for a character-style rewrite that preserves names, meaning, facts, and uncertainty. It is not given a second independent lore source and is instructed to add no lore.

This second pass improves recognizable character expression but adds latency and provider usage. It can still introduce wording drift. Character styles are prompted behaviors, not separately trained character language models.

## 7. Source references and the HTTP response

The API extracts source metadata from the retrieved context, returns document basenames rather than server paths, converts PDF page indexes to one-based page numbers, and deduplicates document/page pairs.

The response contains `answer`, `sources`, and a generated `request_id`. One source reference can represent multiple overlapping chunks from the same page. PDF page positions may differ from printed page numbers. The UI's source list indicates the pages retrieved for the answer; it does not prove that each generated sentence is supported by each listed page.

The browser renders generated content as text rather than injecting model-supplied HTML. It saves messages, source references, character identities, and custom conversation titles in localStorage. A custom title survives subsequent messages and page reloads. Browser storage is independent for each origin and profile; there is no server-side account or cross-device synchronization.

## 8. Optional voice pipeline

```text
Character answer text
    -> browser POST /api/voice
    -> FastAPI proxy to loopback worker on port 8010
    -> Microsoft Zira Desktop creates offline base speech
    -> selected local RVC v2 model + matching index converts the timbre
    -> WAV returned to the browser audio player
```

The provided RanniV2 and Melina models are RVC voice-conversion models, not text generators. The current worker uses CPU conversion, ContentVec features, RMVPE pitch extraction, pitch shift 0, index rate 0.65, and protection 0.33. Source speech controls much of the rhythm and accent.

On Windows the worker uses Zira and lazily loads RVC converters. The separate Ubuntu container uses Piper 1.8.0 base speech and sequential speech/conversion child processes that release model memory after each clip. Both permit one conversion at a time and cache repeated text/persona combinations, keeping at most 50 WAV files. Background music is ducked during character playback. See [AWS voices](AWS_VOICES.md) for Linux memory limits, swap, networking, and setup.

Weights, model indexes, downloaded runtime dependencies, logs, and generated audio are excluded from version control. Cloning the repository does not install or supply the private character models. Cloud text chat does not automatically provide these voices.

## 9. Runtime boundaries and limitations

- **One process, one RAG executor thread.** This avoids loading multiple embedding models and indexes but serializes RAG work; concurrent requests can queue.
- **Timeouts.** The API waits up to 90 seconds by default. A shielded background task may continue after the HTTP timeout and keep the worker busy.
- **Rate limiting.** FastAPI tracks requests per observed client IP in memory, defaulting to 12 per minute. It is not shared between processes or replicas and requires deployment-specific proxy/IP consideration.
- **Readiness.** `/health` means the process is alive. `/ready` is successful only after the chain initializes. Missing keys or corpus/model errors prevent readiness.
- **Data flow.** Groq receives relevant user questions, retained context, retrieved passages, and optional answer-rewrite text. Local embeddings and RVC conversion do not make the complete application offline.
- **No authentication or durable server chat store.** This is an academic demo foundation, not a complete multi-user production service.
- **No measured accuracy claim.** Unit tests check behavior and boundaries; they do not establish retrieval recall, grounded-answer accuracy, or voice similarity.

## 10. Evaluation approach

Use the automated test suite for regression checks. For a meaningful academic evaluation, maintain a labeled question set containing direct biographies, relationships, events, ambiguous follow-ups, theory questions, and unsupported topics. Record expected supporting pages and acceptable claims.

Compare the notebook baseline against the enhanced pipeline on that same set. Measure retrieval hit rate at the selected context size, factual support, uncertainty preservation, refusal behavior, latency, and provider calls. Assess character style separately from factual correctness and audio similarity separately from text style. Any scores should identify the corpus, configuration, test set, and run date; this repository does not invent benchmark results.
