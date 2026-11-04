# The Lands Between — Elden Ring Lore Chatbot

A personal academic project by **Vince Gadin**, exploring enhanced retrieval-augmented generation (RAG), conversation-aware search, character roleplay, and local voice conversion through an unofficial Elden Ring lore companion.

Ask about the characters, factions, and history of the Lands Between. The application searches a fixed collection of **two lore PDFs (136 pages)** and uses retrieved passages to generate an explanation. Choose a neutral archivist, Ranni, or Melina; inspect retrieved source pages; save and name conversations; and optionally listen to character-style voices on Windows.

This is an inference application, not a fine-tuned language model. It does not train a model on the PDFs or learn new facts from saved chats. The archive can contain interpretation or speculation, and generated answers can still be wrong.

## Features

- **Enhanced RAG:** semantic retrieval, exact-term candidate expansion, deterministic lexical reranking, and section-aware passage trimming.
- **Follow-up questions:** recent successful exchanges help resolve references without using conversation history as factual evidence.
- **Character behavior:** Ranni uses measured, lightly archaic language; Melina uses gentle, reflective guidance. Both use the same archive.
- **Optional character voices:** Windows Zira or Ubuntu Piper speech synthesis followed by the supplied RVC character models. See [Ubuntu deployment](docs/AWS_VOICES.md).
- **Saved conversations:** browser-local history, custom names, per-chat characters, retries, and deletion with confirmation.
- **Responsive interface:** sliding overlay sidebar, character avatars, Navy & Gold / Black & Gold / Default themes, animated artwork, music controls, and a first-visit About card.
- **FastAPI backend:** liveness/readiness endpoints, request validation, bounded requests, rate limiting, and safe client-facing errors.

## Architecture

```mermaid
flowchart TD
    PDFs[Two lore PDFs] --> Load[Load pages and split text]
    Load --> Embed[Local all-MiniLM-L6-v2 embeddings]
    Embed --> Chroma[Chroma vector index]
    User[Browser: question and optional recent history] --> API[FastAPI /api/chat]
    API --> Query[Normalize question / resolve follow-up references]
    Query --> Search[Semantic candidates + exact-term matches]
    Chroma --> Search
    Load --> Search
    Search --> Rank[Lexical reranking and section trimming]
    Rank --> Answer[Groq: gpt-oss-20b grounded answer]
    Answer --> Persona[Optional character rewrite]
    Persona --> UI[Answer + retrieved PDF page references]
    UI --> History[Browser localStorage]
    UI --> Voice[Optional Zira or Piper speech + RVC]
```

The backend loads the corpus and builds the index once per application process. The browser and API share one origin. The model generating answers runs through **Groq**; PDF embedding and retrieval run on the application server. The optional voice worker is a separate local process.

For a detailed walkthrough of the retrieval rules, prompts, failure cases, and model-call flow, see **[How the RAG pipeline works](docs/RAG_ARCHITECTURE.md)**.

## Models and retrieval settings

These values describe the current production pipeline in `backend/rag_pipeline.py`, rather than the original notebook baseline.

| Component | Current configuration |
| --- | --- |
| Language model | `openai/gpt-oss-20b`, accessed through Groq |
| Embedding model | `all-MiniLM-L6-v2`, loaded with HuggingFaceEmbeddings |
| Vector store | Chroma, built from the supplied corpus at startup |
| Text splitter | RecursiveCharacterTextSplitter |
| Chunk size / overlap | 800 / 120 **characters**, not tokens |
| Semantic candidates | 12, supplemented with exact-term corpus matches |
| Final context | Up to 4 selected passages; at most 2 per PDF page |
| Generation | Temperature 0, low reasoning effort, 260-token output cap |
| Default answer style | Prompted to use 2–5 sentences and at most 110 words; not a guarantee |
| Recent history | Up to 6 messages: 3 completed exchanges |
| Character rewrite | Same Groq model, separate request, 320-token output cap |
| Character voice | Supplied RanniV2 / Melina RVC v2 models, 48 kHz; Windows Zira or Ubuntu Piper base speech |

## Run locally

Prefer a ZIP download? Visit [Releases](https://github.com/Kreo-V/elden-ring-lore-chatbot/releases/latest), download the source package, extract it, and follow [QUICK_START.md](QUICK_START.md). The package includes the app and supplied assets, but requires Python 3.12 and your own Groq key. Optional voice model weights are not bundled. Private-repository downloads require repository access.

### Windows launcher

1. Install Python 3.12 (the project pins Python 3.12.14).
2. Clone this repository and open its folder.
3. Double-click **`start_local.bat`**. It creates `.venv` if needed and installs missing dependencies.
4. On first setup, edit the generated `.env` and set `GROQ_API_KEY` to your own Groq API key.
5. Run the launcher again and open **http://localhost:8000**.

Keep the server window open while chatting. Press Ctrl+C to stop the main server. Initial startup may take longer while the embedding model downloads and the corpus is indexed. Wait for **Archive ready**.

### Manual setup

Run from the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env and set GROQ_API_KEY before starting.
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --workers 1
```

On Linux/macOS, activate with `source .venv/bin/activate` and copy the environment template with `cp .env.example .env`. Text chat is portable. Ubuntu voices use the separate [Linux voice container](docs/AWS_VOICES.md).

### Environment settings

| Variable | Default / purpose |
| --- | --- |
| `GROQ_API_KEY` | Required server-side provider key |
| `PDF_DATA_DIR` | `data/pdfs`; relative paths resolve from the project root |
| `ALLOWED_ORIGINS` | Comma-separated allowed browser origins; localhost and 127.0.0.1 by default |
| `REQUEST_TIMEOUT_SECONDS` | `90` seconds |
| `REQUESTS_PER_MINUTE` | `12` per client IP per process in the FastAPI app |
| `MAX_REQUEST_BYTES` | `8192` |

The configured corpus must contain exactly `elden_ring_lore_main.pdf` and `elden_ring_lore_timeline.pdf`. They are read on the server and are not mounted as public frontend files.

## Optional character voices

For the separate Ubuntu/EC2 voice container, CPU resource limits, private networking, and model mounts, follow [AWS voice deployment](docs/AWS_VOICES.md). The Windows instructions below still apply to the local desktop setup.

The current 2 GiB AWS demo uses short voice previews: long answers speak their first two sentences, bounded to 160 characters and four seconds of audio with a gentle fade. The full written reply stays visible. Both supplied character models generated real 48 kHz audio, but generation can take minutes and full-paragraph narration failed memory/time limits on that host. See the deployment document for measured timings and configuration.

Text roleplay and audio are separate features. Character chat works without the voice runtime.

1. Complete the main Python setup first.
2. Supply your own matching model pairs:

```text
data/voices/ranni/model.pth
data/voices/ranni/model.index
data/voices/melina/model.pth
data/voices/melina/model.index
```

3. Ensure Windows has **Microsoft Zira Desktop** installed.
4. Run **`setup_voice.bat`** to install the isolated `.voice-venv`, pinned RVC engine, and shared analysis models.
5. Run **`start_local.bat`**. When installed, it starts the voice worker at `127.0.0.1:8010`.
6. Choose Ranni or Melina and use **Listen as Ranni/Melina**, or enable **Read character replies aloud** in the sidebar.

Zira synthesizes a base WAV offline. RVC changes its timbre using the selected character model and index. This is synthetic voice conversion, not playback of original game dialogue; accent and delivery still depend on the base speech. Conversion runs on CPU, can be slow, and permits one conversion at a time. Up to 50 generated WAV files are cached locally. The worker may stay running after the main server closes to reuse loaded models.

**Voice weights, downloaded runtime files, and generated clips are intentionally excluded from Git.** A fresh clone requires the model pairs above. The Linux Docker image does not include this Windows voice engine. See `voice-server.log` for local worker errors.

## Conversations, appearance, and audio

Open the three-line menu for saved conversations. Use **New chat**, the **pencil icon** to name a chat, or the trash icon to delete it after confirmation. Custom names are retained when new messages arrive. Changing the selected character affects new replies; older messages retain their original identity.

History and preferences live in browser `localStorage`, not a server account or cloud database. Return with the same browser profile and origin: `localhost` and `127.0.0.1` have separate storage. Clearing site data removes those saved chats. New chats have no earlier conversation context. Failed and interrupted turns remain visible but are excluded from the context sent to the model.

The sidebar controls the theme, background motion, automatic character narration, and music. Background music defaults to 22% volume, ducks to 4.5% during character playback, and pauses in a hidden tab. Browsers may require a click before playback starts. Reduced-motion preferences pause the artwork animation by default.

The **About** button beside Archive ready reopens the project explanation shown on a first visit.

## API

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | Process liveness, independent of model readiness |
| `GET /ready` | Readiness after corpus, embeddings, index, and chain initialization |
| `POST /api/chat` | Generate a grounded answer with optional history and persona |
| `GET /api/voices` | Availability of the local voice worker and models |
| `POST /api/voice` | Request WAV audio for Ranni or Melina through the local worker |

Example chat request:

```json
{
  "question": "Who is Queen Marika?",
  "persona": "archive",
  "chat_history": []
}
```

`persona` accepts `archive`, `ranni`, or `melina`. History contains alternating `{ "role": "user" | "assistant", "content": "..." }` messages representing completed exchanges, up to six messages. The response contains `answer`, `sources` (document name and one-based PDF page), and `request_id`.

Questions are limited to 2,000 characters and the default request body limit is 8 KiB. Validation errors, unavailable archives, rate limits, provider failures, and timeouts produce distinct HTTP errors. The frontend provides friendly messages and retries.

## Deployment

The included **Dockerfile** builds the FastAPI frontend/API image, installs `requirements-cloud.txt`, and caches the embedding model during the build. It serves port 8080 by default and expects `GROQ_API_KEY` at runtime.

```powershell
docker build -t elden-ring-chatbot .
docker run --rm -p 8080:8080 --env-file .env elden-ring-chatbot
```

For an AWS EC2 or other container deployment, use one application worker, supply secrets through the hosting environment, preserve access to the two PDFs, and use `/ready` to check successful initialization. The vector index is rebuilt at process startup. Memory and startup time should be measured on the target host; **2–4 GB RAM is a starting estimate for testing**, not a measured minimum or a free-tier guarantee. This repository does not provision AWS resources.

`render.yaml` is an existing Render deployment template. The image can also be adapted to Cloud Run or other container hosts. Review provider-specific configuration and costs before deployment. Voices require the separate worker; see [EC2 voice deployment](docs/AWS_VOICES.md) for the Ubuntu setup.

The alternative `streamlit_app.py` uses the shared RAG builder but has a separate Streamlit interface and session-based history; it does not include the complete custom frontend or the local character-audio controls.

## Testing

```powershell
python -m pytest -q
node --test tests/test_background_music.mjs tests/test_character_audio.mjs tests/test_chat_errors.mjs tests/test_conversation_history.mjs
```

Python tests cover the API, retrieval configuration and heuristics, formatting, persona behavior, and voice proxy. JavaScript tests cover browser history/context boundaries, custom names, audio behavior, music preferences, and error messages. Automated tests use fakes for provider calls and do not establish the factual accuracy of generated lore. See `VALIDATION.md` for live validation notes.

## Repository guide

```text
backend/                 FastAPI, retrieval pipeline, personas, voice proxy
frontend/                HTML/CSS/JavaScript UI, avatars, artwork, music
data/pdfs/               Fixed two-PDF lore corpus
baseline/                Original academic notebooks
docs/RAG_ARCHITECTURE.md  Detailed current-pipeline explanation
voice/                   Windows Zira / Ubuntu Piper and RVC worker
tests/                   Python and JavaScript checks
start_local.bat          Windows app launcher
setup_voice.bat          Optional local voice setup
Dockerfile               Text-chat container image
.env.example             Environment template without real credentials
```

`BASELINE_PARITY.md` and the notebooks record earlier baseline work. The current enhanced pipeline intentionally differs in chunk sizes, retrieval, follow-up handling, prompts, and presentation; historical parity notes are not claims that the current production chain is unchanged.

## Privacy, limitations, and attribution

Questions, relevant recent context, retrieved passages, and character-rewrite answers are sent to **Groq** as needed to generate replies. Embeddings, retrieval, and optional voice conversion run locally on the server/computer. Initial model/runtime setup downloads dependencies from external providers. Browser history is not used to train the model.

Retrieved page references identify where supporting passages were found; they are **not verified sentence-level citations**. A second character rewrite can alter nuance despite its preservation prompt. The app has no user authentication or distributed quota control; its in-process rate limiter is suitable for a small demo, not a shared production quota system. A timed-out model task may continue in the background worker.

This is an **unofficial fan and academic project**, not affiliated with FromSoftware or Bandai Namco. Elden Ring, character artwork, supplied music, lore documents, and third-party voice models retain their respective owners' rights. Their inclusion does not grant redistribution rights. Keep the repository private unless you have permission to redistribute the supplied assets. No blanket license is asserted over third-party material.
