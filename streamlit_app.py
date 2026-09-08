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
    html, body, [data-testid="stAppViewContainer"], .stApp { min-height: 100%; }
    .stApp {
        background:
            radial-gradient(circle at 76% 9%, rgba(157,133,73,.09), transparent 30rem),
            linear-gradient(120deg, #090b09 0%, #0e110d 58%, #090b09 100%);
        color: #eee6cf;
    }
    [data-testid="stHeader"] { background: transparent; }
    [data-testid="stToolbar"] { visibility: hidden; }
    [data-testid="stMainBlockContainer"] {
        max-width: 1440px;
        padding: 0 2.25rem 1.2rem;
    }
    h1, h2, h3 { font-family: Georgia, "Times New Roman", serif !important; }
    p, label, .stCaption { color: #aaa38f; }
    .archive-kicker, .section-kicker {
        color: #bca36a;
        font-size: .76rem;
        font-weight: 700;
        letter-spacing: .2em;
        text-transform: uppercase;
    }
    .masthead {
        display: flex;
        align-items: center;
        gap: .95rem;
        min-height: 80px;
    }
    .sigil {
        width: 42px;
        height: 42px;
        border: 1px solid #8d7741;
        border-radius: 50%;
        display: grid;
        place-items: center;
        color: #c8aa5f;
        font-size: 1.45rem;
    }
    .masthead-title {
        color: #f0e7ce;
        font-family: Georgia, "Times New Roman", serif;
        font-size: 1.35rem;
        line-height: 1.05;
        margin-top: .28rem;
    }
    .header-rule { border-top: 1px solid rgba(200,177,113,.2); margin-bottom: 3.35rem; }
    .hero-title {
        color: #f0e8d2;
        font-family: Georgia, "Times New Roman", serif;
        font-size: clamp(3.25rem, 5.4vw, 5.45rem);
        font-weight: 400;
        letter-spacing: -.045em;
        line-height: .96;
        margin: 1.15rem 0 1.55rem;
        max-width: 430px;
    }
    .hero-copy {
        color: #c3bda9;
        font-size: 1rem;
        line-height: 1.75;
        max-width: 410px;
    }
    .archive-note {
        color: #c7c0ab;
        border-block: 1px solid rgba(200,177,113,.22);
        padding: 1rem 0;
        margin-top: 7.2rem;
        font-size: .88rem;
        line-height: 1.55;
    }
    .archive-note span { color: #d7bd71; margin-right: .55rem; }
    .thread-label { margin: 7.4rem 0 .65rem; }
    .status-pill {
        color: #a5c985;
        border: 1px solid rgba(200,177,113,.25);
        border-radius: 999px;
        padding: .55rem .95rem;
        width: fit-content;
        margin: 1.2rem 0 0 auto;
        font-size: .8rem;
    }
    .status-pill::before { content: ""; display: inline-block; width: 7px; height: 7px; border-radius: 50%; background: #d1bc72; box-shadow: 0 0 10px #d1bc72; margin-right: .55rem; }
    .st-key-clear_chat button { border-radius: 999px !important; margin-top: 1.2rem; }
    .st-key-chat_panel {
        height: min(72vh, 760px);
        min-height: 580px;
        overflow-y: auto;
        border: 1px solid rgba(200,177,113,.28) !important;
        border-radius: 0 !important;
        background: rgba(18,20,16,.72);
        padding: 1.15rem 1.5rem !important;
        scrollbar-color: #807047 #1b1d18;
    }
    .st-key-chat_panel > div[data-testid="stVerticalBlock"] {
        min-height: calc(min(72vh, 760px) - 2.3rem);
        display: flex;
        flex-direction: column;
    }
    .st-key-chat_panel::before {
        content: "";
        display: block;
        width: 44px;
        height: 38px;
        border-top: 1px solid #e8debe;
        border-left: 1px solid #e8debe;
        margin-bottom: .35rem;
    }
    [data-testid="stChatMessage"] {
        background: transparent;
        border: 0;
        border-bottom: 1px solid rgba(200,177,113,.2);
        border-radius: 0;
        padding: .7rem 0 1rem;
        margin-bottom: .45rem;
    }
    [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] p,
    [data-testid="stChatMessage"] [data-testid="stMarkdownContainer"] li {
        color: #ded7c3;
        font-size: 1rem;
        line-height: 1.65;
    }
    [data-testid="stChatMessageAvatarUser"],
    [data-testid="stChatMessageAvatarAssistant"] { display: none; }
    .st-key-composer {
        margin-top: auto;
        position: sticky;
        bottom: -1.15rem;
        z-index: 3;
        background: #0b0d0b;
        border-top: 1px solid rgba(200,177,113,.2);
        padding: 1rem 0 1.15rem;
    }
    .st-key-chat_panel [data-testid="stChatInput"] {
        background: #0b0d0b;
        border: 1px solid rgba(200,177,113,.3);
        border-radius: 0;
        margin-top: 1.2rem;
    }
    .stButton > button {
        min-height: 2.55rem;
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
        font-size: .72rem;
        padding-top: .8rem;
    }
    @media (max-width: 900px) {
        [data-testid="stMainBlockContainer"] { padding-inline: 1rem; }
        .header-rule { margin-bottom: 1.6rem; }
        .hero-title { max-width: none; font-size: clamp(3rem, 13vw, 4.8rem); }
        .archive-note, .thread-label { margin-top: 2rem; }
        .st-key-chat_panel { height: auto; min-height: 520px; margin-top: 1.5rem; }
    }
    </style>
    """,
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

header_left, header_status, header_action = st.columns([7, 1.15, 1.05], vertical_alignment="center")
with header_left:
    st.markdown(
        '<div class="masthead"><div class="sigil">⌁</div><div><div class="archive-kicker">Tarnished Records</div><div class="masthead-title">The Lands Between</div></div></div>',
        unsafe_allow_html=True,
    )
with header_status:
    st.markdown('<div class="status-pill">Archive ready</div>', unsafe_allow_html=True)
with header_action:
    with st.container(key="clear_chat"):
        if st.button("Clear chat", use_container_width=True):
            st.session_state.messages = []
            st.rerun()

st.markdown('<div class="header-rule"></div>', unsafe_allow_html=True)

left, right = st.columns([.35, .65], gap="large", vertical_alignment="top")
suggested_question = None

with left:
    st.markdown('<div class="section-kicker">Lore Archives</div>', unsafe_allow_html=True)
    st.markdown('<div class="hero-title">Seek<br>knowledge<br>from the<br>Lands<br>Between.</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="hero-copy">Ask about characters, events, factions, and the chronology contained in the two supplied lore PDFs.</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="archive-note"><span>✦</span> Answers use retrieved passages from the local lore corpus.<br>&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Sources show PDF positions, not sentence-level citations.</div>',
        unsafe_allow_html=True,
    )
    st.markdown('<div class="section-kicker thread-label">Begin with a thread</div>', unsafe_allow_html=True)
    suggestion_columns = st.columns(2)
    for index, suggestion in enumerate(SUGGESTIONS):
        if suggestion_columns[index % 2].button(
            suggestion,
            key=f"suggestion-{index}",
            use_container_width=True,
        ):
            suggested_question = suggestion
    st.markdown(
        '<div class="archive-footer">Unofficial academic project · 2 lore PDFs · 136 pages</div>',
        unsafe_allow_html=True,
    )

with right:
    with st.container(key="chat_panel", border=True):
        if not st.session_state.messages:
            st.markdown(
                '<div style="min-height:390px;display:grid;place-items:center;color:#706b5d;font-family:Georgia,serif;font-size:1.15rem;letter-spacing:.08em;">THE ARCHIVE AWAITS A QUESTION</div>',
                unsafe_allow_html=True,
            )
        for message in st.session_state.messages:
            with st.chat_message(message["role"]):
                st.markdown(message["content"])
                if message["role"] == "assistant":
                    render_sources(message.get("sources", []))

        with st.container(key="composer"):
            st.markdown('<div class="section-kicker">Ask the archive</div>', unsafe_allow_html=True)
            typed_question = st.chat_input(
                "What became of Godwyn after the Night of Black Knives?",
                max_chars=2000,
            )

question = typed_question or suggested_question
if question and (question := question.strip()):
    st.session_state.messages.append({"role": "user", "content": question})
    try:
        with st.spinner("Consulting the archive…"):
            result = archive.ask(question)
        answer = result.get("answer") if isinstance(result, dict) else None
        if not isinstance(answer, str) or not answer.strip():
            raise RuntimeError("The model provider returned an invalid answer.")
        sources = map_sources(result.get("context"))
        st.session_state.messages.append({"role": "assistant", "content": answer, "sources": sources})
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
