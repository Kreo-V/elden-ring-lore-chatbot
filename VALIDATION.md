# Validation record

Validation date: 8 September 2026 (Asia/Singapore).

| Area | Status | Evidence |
|---|---|---|
| Original preservation | Pass | Both supplied notebooks are byte-identical to their Downloads copies; SHA-256 assertions are automated. |
| Corpus identity | Pass | Exactly two expected PDFs; hashes and 99 + 37 page counts are asserted in tests. |
| PDF extraction preflight | Pass | All 136 pages produced non-empty text with `pypdf`. No OCR was added. |
| Baseline inventory | Pass | `BASELINE_PARITY.md` records Cells 1-7 settings and the only path substitution. |
| Baseline corpus processing | Pass | The pinned loader/parser/splitter set reproduced 136 raw documents and exactly 768 chunks in the original file order. `PyPDFLoader` reported zero-based page metadata. |
| Wrapper API | Pass | 10 automated tests cover health/readiness, input validation, source mapping, unavailable/timeout/rate-limit behavior, static isolation, exact file hashes, transcript-free invocation, and secure key forwarding to the Groq client. |
| Browser UI | Pass | Keyboard behavior, pending lockout, in-memory clear, safe text rendering, retry, retrieved sources, readiness, rate-limit feedback, responsive layout, visible focus, and reduced motion are implemented. The local page was refreshed and visibly reported `Archive ready`. |
| WebMCP contract | Pass | The browser discovered `ask_lore_archive` with the expected schema and annotations. Its visible transcript behavior and backend answer path were validated. |
| Lifecycle | Pass | With the private key loaded from `.env`, cached model weights, both PDFs, Chroma, and the complete chain initialized once; `/ready` changed from 503 to 200. |
| Capacity | Measured | One-worker chain initialization completed in 37.16 seconds and used about 642.8 MiB RSS locally. The 512 MB Render plans are below this observed requirement; the blueprint selects the 2 GB `1c-2g` plan. |
| Live RAG | Pass | A live `Who is Queen Marika?` request returned HTTP 200, a non-empty answer, and three sources: main PDF pages 33 and 30, plus timeline PDF page 14. The secret remains only in the gitignored `.env`. |
| Retrieval construction | Pass | The specified `all-MiniLM-L6-v2` weights loaded, all 768 chunks indexed in Chroma, and four fixed questions returned `k=3` chunks from the expected PDFs. |
| Retrieval parity | Partial | File order, chunk count, settings, and representative retrieval are recorded. Exact chunk-order comparison to a fresh original-notebook run remains pending because the saved notebook records source filenames but not chunk text. |
| Public deployment | Not started | Requires a private Git repository plus the user's Render account and secret configuration. |

Live acceptance questions should include: Queen Marika, the Greater Will, the Shattering, Godwyn, Malenia/Radahn, at least one topic unique to each PDF, and one out-of-domain question. Record answer relevance and retrieved file/page positions without requiring identical nondeterministic wording.

Representative retrieval result (zero-based loader positions shown here; the API displays one-based PDF positions):

| Question | Retrieved file/page sequence |
|---|---|
| Who is Queen Marika? | main p32, main p29, timeline p13 |
| What is the Greater Will? | timeline p2, timeline p2, timeline p7 |
| What caused the Shattering? | main p44, timeline p32, main p37 |
| Who is Godwyn the Golden? | main p33, timeline p17, main p33 |
