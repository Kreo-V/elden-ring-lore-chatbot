from __future__ import annotations

import os
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any

import streamlit as st

from backend.rag_pipeline import build_rag_chain
from backend.settings import settings


SUGGESTIONS = (
    "Who is Queen Marika?",
    "What is the Greater Will?",
    "What caused the Shattering?",
    "Who is Godwyn the Golden?",
)


class HostedArchive:
    """Serialize generation and place a small global cap on public Groq usage."""

    def __init__(self, chain: Any, requests_per_minute: int = 12) -> None:
        self.chain = chain
        self.requests_per_minute = requests_per_minute
        self.lock = threading.Lock()
        self.recent_requests: deque[float] = deque()

    def ask(self, question: str) -> dict[str, Any]:
        with self.lock:
            now = time.monotonic()
            while self.recent_requests and now - self.recent_requests[0] >= 60:
                self.recent_requests.popleft()
            if len(self.recent_requests) >= self.requests_per_minute:
                raise RuntimeError("The archive is receiving too many questions. Please wait a minute.")
            self.recent_requests.append(now)
            return self.chain.invoke({"input": question})


def get_secret(name: str) -> str | None:
    try:
        value = st.secrets.get(name)
    except (FileNotFoundError, KeyError):
        value = None
    return str(value).strip() if value else None


@st.cache_resource(show_spinner=False)
def load_archive(_api_key: str) -> HostedArchive:
    chain = build_rag_chain(
        settings.pdf_data_dir,
        settings.expected_pdf_names,
        _api_key,
    )
    return HostedArchive(chain, settings.requests_per_minute)


def map_sources(context: object) -> list[dict[str, object]]:
    if not isinstance(context, list):
        return []

    sources: list[dict[str, object]] = []
    seen: set[tuple[str, int | None]] = set()
    for document in context:
        metadata = getattr(document, "metadata", None)
        if not isinstance(metadata, dict):
            continue
        raw_source = metadata.get("source")
        name = Path(str(raw_source)).name if raw_source else "Unknown document"
        raw_page = metadata.get("page")
        page = raw_page + 1 if isinstance(raw_page, int) and raw_page >= 0 else None
        key = (name, page)
        if key not in seen:
            seen.add(key)
            sources.append({"document": name, "page": page})
    return sources


def render_sources(sources: list[dict[str, object]]) -> None:
    if not sources:
        return
    with st.expander(f"Retrieved sources · {len(sources)}"):
        for source in sources:
            page = f" · page {source['page']}" if source.get("page") else ""
            st.caption(f"{source['document']}{page}")


st.set_page_config(
    page_title="The Lands Between · Lore Archives",
    page_icon="◈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
    <style>
    :root { color-scheme: dark; }
    .stApp {
        background:
            radial-gradient(circle at 74% 12%, rgba(157,133,73,.13), transparent 28rem),
            radial-gradient(circle at 8% 94%, rgba(84,94,67,.14), transparent 30rem),
            linear-gradient(145deg, #090a09 0%, #11130f 48%, #090a09 100%);
        color: #eee6cf;
    }
    [data-testid="stHeader"] { background: transparent; }
    [data-testid="stToolbar"] { visibility: hidden; }
    [data-testid="stMainBlockContainer"] {
        max-width: 1180px;
        padding-top: 2.4rem;
        padding-bottom: 6rem;
    }
    h1, h2, h3 { font-family: Georgia, "Times New Roman", serif !important; }
    h1 {
        color: #eee6cf !important;
        font-size: clamp(2.7rem, 6vw, 5.4rem) !important;
        font-weight: 400 !important;
        line-height: .98 !important;
        letter-spacing: -.035em !important;
        max-width: 780px;
        margin-bottom: 1.1rem !important;
    }
    p, label, .stCaption { color: #aaa38f; }
    .archive-kicker {
        color: #bca36a;
        font-size: .76rem;
        font-weight: 700;
        letter-spacing: .2em;
        text-transform: uppercase;
        margin-bottom: .9rem;
    }
    .archive-rule { border-top: 1px solid rgba(200,177,113,.22); margin: 1.6rem 0 2rem; }
    .archive-note {
        color: #c8c0aa;
        border-block: 1px solid rgba(200,177,113,.22);
        padding: 1rem 0;
        margin: 1.5rem 0;
    }
    [data-testid="stChatMessage"] {
        background: rgba(18,20,17,.78);
        border: 1px solid rgba(200,177,113,.18);
        border-radius: 2px;
        padding: .6rem .9rem;
        margin-bottom: .7rem;
    }
    [data-testid="stChatInput"] {
        background: rgba(12,14,12,.96);
        border-color: rgba(200,177,113,.28);
    }
    .stButton > button {
        min-height: 2.7rem;
        color: #eee6cf;
        background: rgba(255,255,255,.025);
        border: 1px solid rgba(200,177,113,.24);
        border-radius: 2px;
    }
    .stButton > button:hover {
        color: #dfc788;
        border-color: #6e6041;
        background: rgba(188,163,106,.08);
    }
    [data-testid="stStatusWidget"] { visibility: hidden; }
    .archive-footer {
        color: #777363;
        font-size: .78rem;
        text-align: center;
        padding-top: 2rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

top_left, top_right = st.columns([5, 1])
with top_left:
    st.markdown('<div class="archive-kicker">Lore Archives · The Lands Between</div>', unsafe_allow_html=True)
with top_right:
    if st.button("Clear chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

st.title("Seek knowledge from the Lands Between.")
st.markdown(
    "Ask about characters, events, factions, and chronology contained in the two supplied lore PDFs."
)
st.markdown(
    '<div class="archive-note">◈ Answers are grounded in retrieved passages. Sources identify PDF pages, not sentence-level citations.</div>',
    unsafe_allow_html=True,
)

api_key = get_secret("GROQ_API_KEY") or os.getenv("GROQ_API_KEY") or settings.groq_api_key
if not api_key:
    st.error("The archive owner must configure GROQ_API_KEY in the app's Secrets settings.")
    st.stop()

try:
    with st.spinner("Opening the archive and indexing 136 pages…"):
        archive = load_archive(api_key)
except Exception:
    st.error("The lore archive could not initialize. The owner can inspect the private app logs.")
    st.stop()

if "messages" not in st.session_state:
    st.session_state.messages = []

if not st.session_state.messages:
    st.caption("BEGIN WITH A THREAD")
    columns = st.columns(2)
    for index, suggestion in enumerate(SUGGESTIONS):
        if columns[index % 2].button(suggestion, key=f"suggestion-{index}", use_container_width=True):
            st.session_state.pending_question = suggestion

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message["role"] == "assistant":
            render_sources(message.get("sources", []))

typed_question = st.chat_input("Ask the archive…", max_chars=2000)
question = typed_question or st.session_state.pop("pending_question", None)

if question:
    question = question.strip()
    if question:
        st.session_state.messages.append({"role": "user", "content": question})
        try:
            with st.spinner("Consulting the archive…"):
                result = archive.ask(question)
            answer = result.get("answer") if isinstance(result, dict) else None
            if not isinstance(answer, str) or not answer.strip():
                raise RuntimeError("The model provider returned an invalid answer.")
            sources = map_sources(result.get("context"))
            st.session_state.messages.append(
                {"role": "assistant", "content": answer, "sources": sources}
            )
        except RuntimeError as exc:
            st.session_state.messages.append({"role": "assistant", "content": str(exc), "sources": []})
        except Exception:
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "content": "The model provider could not complete the answer. Please try again shortly.",
                    "sources": [],
                }
            )
        st.rerun()

st.markdown(
    '<div class="archive-footer">Unofficial academic project · Corpus: 2 lore PDFs · 136 pages</div>',
    unsafe_allow_html=True,
)
