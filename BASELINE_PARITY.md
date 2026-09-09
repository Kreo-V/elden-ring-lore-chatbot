# Baseline parity record

Authoritative source: `baseline/PT_M1_Notebook_Gadin.ipynb`, Cells 1-7. `baseline/1st.ipynb` is the matching consolidated copy supplied by the user. Both are retained byte-for-byte and contain no detected `gsk_` key material.

## Exact pipeline inventory

| Stage | Preserved baseline value | Source |
|---|---|---|
| Loader | `DirectoryLoader(DATA_PATH, glob="**/*.pdf", loader_cls=PyPDFLoader, show_progress=True)` | Cell 3 / notebook code cell 8 |
| Loader behavior | `PyPDFLoader` page mode; plain extraction; no image extraction or OCR; directory loading is single-threaded by default | Cell 3 plus selected package defaults |
| Corpus order | `elden_ring_lore_main.pdf`, then `elden_ring_lore_timeline.pdf` in the original run | Cell 7 output and Cell 8 transcript output |
| Corpus result | 136 raw page documents; 768 chunks in the original run | Cell 3 output |
| Splitter | `RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=50)` | Cell 3 |
| Splitter defaults | separators `\n\n`, `\n`, space, then character; Python `len`; separator retained; whitespace stripped; no start index | selected package defaults |
| Embeddings | `HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")` | Cell 4 |
| Embedding options | no `model_kwargs`, no `encode_kwargs`; normalization is not enabled | Cell 4 |
| Vector store | `Chroma.from_documents(documents=documents, embedding=embeddings)`; in-memory/no persistence directory supplied | Cell 4 |
| Distance | Chroma collection default (squared L2) because no metadata override is supplied | selected package default |
| Retriever | `vectorstore.as_retriever(search_kwargs={"k": 3})`; default similarity search; no threshold or filters | Cell 4 |
| LLM | `ChatGroq(model_name="openai/gpt-oss-20b", temperature=0)` | Cell 5 |
| Generation options | no token limit or other generation parameter supplied; provider/package defaults remain in effect | Cell 5 |
| Prompt | Preserved verbatim in `backend/rag_pipeline.py`; system then human `{input}` | Cell 5 |
| Document formatting | `create_stuff_documents_chain(llm, prompt)` defaults: document text from `page_content`, joined with two newlines | Cell 6 plus selected package defaults |
| Chain | `create_retrieval_chain(retriever, combine_docs_chain)` | Cell 6 |
| Contract | `rag_chain.invoke({"input": user_query})`; answer at `answer`, retrieved documents at `context` | Cell 7 |
| History | Not passed into the chain | Cells 5-7 |

The web extraction changes only the notebook-specific data directory. `/content/drive/MyDrive/my_data` becomes an absolute `pathlib` path resolved from `backend/settings.py`. HTTP validation, rate limiting, concurrency, timeout handling, source display, and lifecycle management wrap the chain and do not alter retrieved documents or generation input.

## Corpus manifest

| File | SHA-256 | Extracted pages |
|---|---|---:|
| `elden_ring_lore_main.pdf` | `86DA2E50F410219CDA06FD59EF2FFFBB2CCE90244F0943E14FA80764835C7C62` | 99 |
| `elden_ring_lore_timeline.pdf` | `CF60C7210F07E66E7B41778301AB74FDC86384D5F541E080BBEC2259DCB8B2B9` | 37 |

All 136 pages yielded extractable text in a `pypdf` preflight. `PyPDFLoader` page metadata uses zero-based `page` positions in the selected dependency set; the response wrapper adds one only for display and labels it as a PDF page position.

## Reproducible environment

The notebook installed dependencies without version pins. The web project records a validated compatible set in `requirements.txt` and targets Python 3.12.14 in `.python-version`. In particular, `pypdf==6.18.0` reproduces the notebook's 136-page / 768-chunk result with `langchain-text-splitters==1.1.2`; an earlier parser build produced a different count and was rejected. The selected versions retain the exact imported classes and call signatures above.

The reference notebooks and `BASELINE` configuration remain unchanged for reproducibility. The deployed web app uses a separately recorded `PRODUCTION` configuration authorized by the user: 800/120 chunks, lexical re-ranking of 12 semantic candidates plus deterministic exact-name matches into four focused passages, a six-message history window used only for genuine back-references, standalone-query rewriting for follow-ups, and an answer prompt that preserves speculative qualifiers and character-section boundaries. Bare character names are normalized into identity questions before retrieval. Groq reasoning is set to low with a 260-token answer cap and a mandatory concise conversational response contract; production instructions are placed in the user message as recommended for GPT-OSS reasoning models. The embedding model and Groq generation model remain unchanged.

The Streamlit interface also applies presentation-only cleanup to model output: unsolicited headings, source disclaimers, and bullet formatting are converted into concise prose, while explicit list requests retain list formatting. This post-processing does not alter retrieval, source selection, or factual generation.

The deployed resource cache includes an explicit production pipeline version. Changing that version invalidates Streamlit's cached in-memory chain so a code deployment cannot continue serving an older retriever after GitHub has updated the app.
