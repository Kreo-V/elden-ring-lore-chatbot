"""Notebook-derived RAG with conversation-aware and lexical retrieval enhancements."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from backend.personas import persona_instruction


@dataclass(frozen=True)
class BaselineConfig:
    pdf_glob: str = "**/*.pdf"
    loader_show_progress: bool = True
    chunk_size: int = 500
    chunk_overlap: int = 50
    embedding_model: str = "all-MiniLM-L6-v2"
    retriever_k: int = 3
    groq_model: str = "openai/gpt-oss-20b"
    temperature: int = 0
    system_prompt: str = (
        "You are a specialized AI assistant for the user's uploaded domain.\n"
        "Answer questions strictly using ONLY the provided context below.\n"
        "If the answer cannot be found in the context, reply: "
        "'I cannot answer based on the provided domain data.'\n\n"
        "Context:\n{context}"
    )


BASELINE = BaselineConfig()


@dataclass(frozen=True)
class ProductionConfig:
    """Conversation-aware settings for the deployed chatbot."""

    cache_version: str = "2026-09-ranni-retrieval-v2"
    chunk_size: int = 800
    chunk_overlap: int = 120
    retriever_k: int = 4
    retriever_candidate_k: int = 12
    history_message_limit: int = 6
    reasoning_effort: str = "low"
    max_answer_tokens: int = 260
    contextualize_prompt: str = (
        "Given the conversation history and the latest user question, rewrite the "
        "question as a concise standalone search query for the Elden Ring lore archive. "
        "Resolve pronouns and references such as 'her', 'the second one', or 'that event' "
        "using the conversation history. Preserve the user's meaning and named entities. "
        "For short identity or relationship questions, add useful archive terms such as "
        "titles, consort, spouse, first or second Elden Lord when they are strongly implied. "
        "Do not answer the question or invent uncertain details; output only the search query. "
        "If the question is already standalone, return it unchanged."
    )
    system_prompt: str = (
        "You are a specialized Elden Ring lore archive assistant.\n"
        "Answer strictly using factual support from the retrieved PDF context below. "
        "Conversation history may resolve references, but it is not factual evidence.\n"
        "Answer directly in a natural conversational style. For most questions, use one "
        "short paragraph of two to five sentences; use a second short paragraph only when "
        "needed for an important qualification. Do not add a title, generic heading, table, "
        "bullet list, or closing source disclaimer unless the user explicitly asks for a list "
        "or the answer contains several distinct items that are clearer as bullets. Never use "
        "headings such as 'Biographical Facts' or phrases such as 'taken directly from the "
        "provided context.' Give the direct answer first and include only the most relevant "
        "supporting details. Preserve "
        "the source's level of certainty: label theories, speculation, and uncertain "
        "claims clearly, especially when the context uses words such as 'theory', "
        "'possibly', 'probably', 'may', or 'speculate'. Never state those claims as canon.\n"
        "Respect section boundaries inside a retrieved passage. Text before a new character "
        "heading belongs to the previous subject; never transfer its actions or traits to the "
        "named character. Attribute a claim only when the passage explicitly connects it to "
        "that character. Prefer a dedicated biographical section over a theory section. "
        "If passages conflict, explain the disagreement briefly. Do not output HTML "
        "entities. If the answer cannot be found in the context, reply exactly: "
        "'I cannot answer based on the provided domain data.'\n\n"
        "Context:\n{context}"
    )
    response_style_prompt: str = (
        "OUTPUT CONTRACT (mandatory): Unless the user explicitly requests a list, table, "
        "comparison, or multiple named items, return exactly one plain paragraph containing "
        "two to five sentences and no more than 110 words. Do not use a Markdown heading, "
        "title, label, bullets, numbering, or table. Do not end with a statement about the "
        "provided context or sources. State the direct answer in the first sentence. If a list "
        "is explicitly requested, keep it brief and omit any generic heading or disclaimer."
    )


PRODUCTION = ProductionConfig()


_QUERY_STOPWORDS = {
    "about",
    "after",
    "could",
    "does",
    "doing",
    "from",
    "have",
    "help",
    "into",
    "just",
    "know",
    "please",
    "tell",
    "their",
    "there",
    "these",
    "this",
    "what",
    "when",
    "where",
    "which",
    "while",
    "who",
    "whose",
    "were",
    "with",
}

_HISTORY_REFERENCE = re.compile(
    r"\b(?:he|she|him|her|hers|his|they|them|their|theirs|it|its|this|that|"
    r"these|those|former|latter|first one|second one|third one|the one|the ones)\b",
    re.IGNORECASE,
)


def normalize_user_question(question: str) -> str:
    """Turn a bare archive subject into an explicit identity question."""

    stripped = question.strip()
    if not stripped:
        return stripped
    words = re.findall(r"[A-Za-z][A-Za-z'-]+", stripped)
    interrogatives = {"how", "what", "when", "where", "which", "who", "why"}
    if 1 <= len(words) <= 3 and not ({word.lower() for word in words} & interrogatives):
        return f"Who or what is {' '.join(words)}?"
    return stripped


def requires_history_context(question: str) -> bool:
    """Use chat history only when the question contains a genuine back-reference."""

    stripped = question.strip()
    if not stripped:
        return False
    if _HISTORY_REFERENCE.search(stripped):
        return True
    return stripped.lower().rstrip("?.!") in {
        "how so",
        "why",
        "why not",
        "what happened next",
        "and then",
        "tell me more",
        "what else",
        "go on",
        "continue",
        "elaborate",
        "can you elaborate",
        "explain more",
    }


def prepare_chain_input(payload: dict[str, Any]) -> dict[str, Any]:
    """Normalize bare names and isolate standalone questions from prior turns."""

    prepared = dict(payload)
    prepared["persona_instruction"] = persona_instruction(str(prepared.get("persona", "archive")))
    question = str(prepared.get("input", ""))
    use_history = bool(prepared.get("chat_history")) and requires_history_context(question)
    prepared["input"] = question.strip() if use_history else normalize_user_question(question)
    if not use_history:
        prepared["chat_history"] = []
    return prepared


def query_focus_terms(query: str) -> list[str]:
    """Return meaningful lowercase terms, including names typed in lowercase."""

    words = re.findall(r"[A-Za-z][A-Za-z'-]+", query)
    return list(
        dict.fromkeys(
            re.sub(r"(?:'s|s')$", "", word.lower())
            for word in words
            if len(word) >= 4 and word.lower() not in _QUERY_STOPWORDS
        )
    )


def merge_retrieval_candidates(
    query: str,
    semantic_documents: list[Any],
    corpus_documents: list[Any],
) -> list[Any]:
    """Add exact-name corpus matches so ANN variance cannot hide a biography."""

    focus_terms = query_focus_terms(query)
    exact_documents = [
        document
        for document in corpus_documents
        if focus_terms
        and any(
            re.search(rf"\b{re.escape(term)}\b", str(document.page_content), re.IGNORECASE)
            for term in focus_terms
        )
    ]

    merged: list[Any] = []
    seen: set[tuple[str, object, str]] = set()
    for document in [*exact_documents, *semantic_documents]:
        metadata = getattr(document, "metadata", {}) or {}
        key = (
            str(metadata.get("source", "")),
            metadata.get("page"),
            str(getattr(document, "page_content", "")),
        )
        if key not in seen:
            seen.add(key)
            merged.append(document)
    return merged


def rank_retrieved_documents(query: str, documents: list[Any], limit: int) -> list[Any]:
    """Prefer direct biographies and trim text belonging to an adjacent section."""

    terms = set(query_focus_terms(query))
    if terms & {"husband", "husbands", "spouse", "spouses"}:
        terms.add("consort")
    requests_theory = bool(terms & {"speculation", "speculative", "theory", "theories"})
    subjects = query_focus_terms(query)
    is_identity_query = bool(
        re.match(r"^\s*(?:who|what)(?:\s+or\s+(?:who|what))?\s+(?:is|are|was|were)\b", query, re.I)
    )

    ranked: list[tuple[bool, float, int, Any]] = []
    for index, document in enumerate(documents):
        content = str(getattr(document, "page_content", ""))
        lowered = content.lower()
        compact = re.sub(r"\s+", " ", content).strip()
        metadata = getattr(document, "metadata", {}) or {}
        is_known_theory_page = (
            Path(str(metadata.get("source", ""))).name == "elden_ring_lore_main.pdf"
            and metadata.get("page") == 48
        )
        score = -index * 0.05
        for term in terms:
            position = lowered.find(term)
            if position < 0:
                continue
            score += min(lowered.count(term), 3) * 1.5
            if position <= 80:
                score += 5
            elif position <= 220:
                score += 2
            if re.search(rf"(?im)^\s*[^\n]{{0,24}}\b{re.escape(term)}\b", content):
                score += 5
        if is_identity_query:
            for subject in subjects:
                identity_pattern = (
                    rf"\b{re.escape(subject)}\b(?:\s+the\s+[a-z'-]+)?\s+"
                    r"(?:daughter|son|child|queen|king|princess|prince|demigod|empyrean|"
                    r"consort|warrior|sorcerer|witch|lord)\b"
                )
                if re.search(identity_pattern, compact, re.IGNORECASE):
                    score += 20
                    break
        is_speculative = any(
            marker in lowered
            for marker in ("a theory on", "speculative", "take it with", "not especially likely")
        ) or is_known_theory_page
        if is_speculative:
            score -= 7
        ranked.append((is_speculative and not requests_theory, score, index, document))

    selected: list[Any] = []
    per_page: dict[tuple[str, object], int] = {}
    for is_deprioritized, _, _, document in sorted(
        ranked, key=lambda item: (item[0], -item[1], item[2])
    ):
        if is_deprioritized:
            continue
        metadata = getattr(document, "metadata", {}) or {}
        page_key = (str(metadata.get("source", "")), metadata.get("page"))
        if per_page.get(page_key, 0) >= 2:
            continue

        content = str(getattr(document, "page_content", ""))
        lowered = content.lower()
        positions = [lowered.find(subject) for subject in subjects if subject in lowered]
        if positions:
            first_subject = min(position for position in positions if position >= 0)
            line_start = content.rfind("\n", 0, first_subject) + 1
            if line_start > 0 and hasattr(document, "model_copy"):
                document = document.model_copy(update={"page_content": content[line_start:]})

        selected.append(document)
        per_page[page_key] = per_page.get(page_key, 0) + 1
        if len(selected) == limit:
            break
    return selected


def validate_corpus(pdf_data_dir: Path, expected_pdf_names: tuple[str, ...]) -> None:
    if not pdf_data_dir.is_dir():
        raise FileNotFoundError("Configured PDF data directory does not exist.")

    present = tuple(sorted(path.name for path in pdf_data_dir.glob("*.pdf")))
    expected = tuple(sorted(expected_pdf_names))
    if present != expected:
        raise FileNotFoundError("The configured corpus must contain exactly the two expected lore PDFs.")

    for filename in expected_pdf_names:
        if (pdf_data_dir / filename).stat().st_size == 0:
            raise ValueError("A configured lore PDF is empty.")


def build_rag_chain(
    pdf_data_dir: Path,
    expected_pdf_names: tuple[str, ...],
    groq_api_key: str,
) -> Any:
    """Build the enhanced production chain from the validated two-PDF corpus."""
    validate_corpus(pdf_data_dir, expected_pdf_names)

    # Imports stay local so the health endpoint and wrapper tests can run without
    # loading model weights or initializing Chroma.
    from langchain_classic.chains import create_history_aware_retriever, create_retrieval_chain
    from langchain_classic.chains.combine_documents import create_stuff_documents_chain
    from langchain_community.document_loaders import DirectoryLoader, PyPDFLoader
    from langchain_community.vectorstores import Chroma
    from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
    from langchain_core.runnables import RunnableLambda
    from langchain_groq import ChatGroq
    from langchain_huggingface import HuggingFaceEmbeddings
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    loader = DirectoryLoader(
        str(pdf_data_dir),
        glob=BASELINE.pdf_glob,
        loader_cls=PyPDFLoader,
        show_progress=BASELINE.loader_show_progress,
    )
    raw_documents = loader.load()

    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=PRODUCTION.chunk_size,
        chunk_overlap=PRODUCTION.chunk_overlap,
    )
    documents = text_splitter.split_documents(raw_documents)

    embeddings = HuggingFaceEmbeddings(model_name=BASELINE.embedding_model)
    vectorstore = Chroma.from_documents(documents=documents, embedding=embeddings)
    candidate_retriever = vectorstore.as_retriever(
        search_kwargs={"k": PRODUCTION.retriever_candidate_k},
    )
    def retrieve_ranked(query: str) -> list[Any]:
        normalized_query = normalize_user_question(query)
        semantic_documents = candidate_retriever.invoke(normalized_query)
        candidates = merge_retrieval_candidates(
            normalized_query,
            semantic_documents,
            documents,
        )
        return rank_retrieved_documents(
            normalized_query,
            candidates,
            PRODUCTION.retriever_k,
        )

    retriever = RunnableLambda(retrieve_ranked)

    llm = ChatGroq(
        model_name=BASELINE.groq_model,
        temperature=BASELINE.temperature,
        api_key=groq_api_key,
        reasoning_effort=PRODUCTION.reasoning_effort,
        model_kwargs={"include_reasoning": False},
        max_tokens=PRODUCTION.max_answer_tokens,
        max_retries=4,
    )
    contextualize_prompt = ChatPromptTemplate.from_messages(
        [
            MessagesPlaceholder("chat_history", optional=True),
            (
                "human",
                PRODUCTION.contextualize_prompt + "\n\nLatest question:\n{input}",
            ),
        ]
    )
    history_aware_retriever = create_history_aware_retriever(
        llm,
        retriever,
        contextualize_prompt,
    )
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", "{persona_instruction}"),
            MessagesPlaceholder("chat_history", optional=True),
            (
                "human",
                PRODUCTION.system_prompt
                + "\n\n"
                + PRODUCTION.response_style_prompt
                + "\n\nQuestion:\n{input}",
            ),
        ]
    )
    combine_docs_chain = create_stuff_documents_chain(llm, prompt)
    chain = create_retrieval_chain(history_aware_retriever, combine_docs_chain)
    return RunnableLambda(prepare_chain_input) | chain
