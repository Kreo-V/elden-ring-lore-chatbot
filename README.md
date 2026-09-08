# The Lands Between - Lore Archives

A responsive FastAPI chatbot that preserves the supplied Elden Ring RAG pipeline and serves its frontend and API from one origin.

## What is included

- Unmodified source notebooks under `baseline/`.
- The exact two lore PDFs under `data/pdfs/` (136 pages total).
- A faithful Cells 3-6 extraction in `backend/rag_pipeline.py`; only the Colab path changed.
- One-process initialization, one RAG worker thread, bounded request timeout, local single-process rate limiting, safe errors, readiness checks, and display-only source deduplication.
- An accessible browser chat with safe text rendering and in-memory transcript display.

Keep the repository private unless redistribution of the two lore PDFs is authorized. The PDFs are never mounted as public files.

## Local setup

Use Python 3.12.14.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` locally and set `GROQ_API_KEY`. Never paste or commit the key. Start one worker from the repository root:

```powershell
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --workers 1
```

Open `http://localhost:8000`. `/health` reports process liveness; `/ready` becomes ready after both PDFs, embeddings, Chroma index, and the Groq chain initialize.

## Tests

```powershell
pytest -q
```

Wrapper tests use fakes and do not spend Groq quota. Complete the live notebook-versus-wrapper checks in `VALIDATION.md` once the private key is configured.

## Render deployment

1. Push this project to a private GitHub repository.
2. Create a Render Python Web Service from that repository, or apply `render.yaml`.
3. Set `GROQ_API_KEY` as a Render secret. Do not put it in the blueprint or frontend.
4. Build with `pip install -r requirements.txt`.
5. Start with `uvicorn backend.main:app --host 0.0.0.0 --port $PORT --workers 1`.
6. Keep `PDF_DATA_DIR=./data/pdfs`. The measured one-worker initialization used about 643 MiB RSS, so the 512 MB Free and `0.5c-512mb` service plans are not sufficient without changing the forbidden baseline. `render.yaml` selects the 2 GB `1c-2g` plan; review current pricing before applying it.
7. Use `/health` for the provider health check if cold initialization exceeds the grace period; separately require `/ready` before handover.
8. Submit real questions from a private window, restart the service, and repeat before recording the public URL and deployed commit here.

The Groq key owner is responsible for provider usage limits. The Render account owner is responsible for keeping the service available. The PDFs must remain reproducibly available from the private deployment source because runtime files are disposable.

## Google Cloud Run deployment

The included `Dockerfile` packages the existing FastAPI site for Cloud Run and
caches the embedding model during the image build. Configure the service with:

- 1 CPU and 1 GiB memory
- minimum instances `0` and maximum instances `1`
- container port `8080`
- public access for a shareable website
- `GROQ_API_KEY` supplied from Google Secret Manager

Cloud Run can connect directly to the GitHub repository for automatic builds.
Do not upload `.env`; it is excluded from both Git and Docker build contexts.
The service URL remains stable, but a scaled-to-zero instance needs a short
warm-up while the PDFs are indexed.

## Free Streamlit Community Cloud deployment

The root `streamlit_app.py` is the recommended no-billing deployment entry
point. It preserves the same PDFs, chunking, embedding model, retriever, Groq
model, temperature, and system prompt while providing a Streamlit-hosted chat.

1. Push this project to a private GitHub repository.
2. Sign in to Streamlit Community Cloud with GitHub and create an app from the
   repository.
3. Select `streamlit_app.py` as the entry point.
4. In Advanced settings, add `GROQ_API_KEY = "..."` to Secrets. Never commit
   `.env` or the key.
5. Deploy and allow the first session to download the embedding model and index
   the 136-page corpus. Sleeping apps repeat this warm-up when they wake.

The public app is globally limited to 12 generated answers per minute to reduce
accidental Groq quota exhaustion. The API key owner remains responsible for
provider usage.
