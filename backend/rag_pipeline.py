"""Faithful extraction of notebook Cells 3-6 with deployment-only path changes."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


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

    chunk_size: int = 800
    chunk_overlap: int = 120
    retriever_k: int = 4
    retriever_fetch_k: int = 12
    retriever_lambda_mult: float = 0.85
    history_message_limit: int = 6
    reasoning_effort: str = "low"
    max_answer_tokens: int = 700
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
        "Present established biographical facts first for identity questions. Preserve "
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


PRODUCTION = ProductionConfig()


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
    """Build Cells 3-6 once; only the Colab directory path is substituted."""
    validate_corpus(pdf_data_dir, expected_pdf_names)

    # Imports stay local so the health endpoint and wrapper tests can run without
    # loading model weights or initializing Chroma.
    from langchain_classic.chains import create_history_aware_retriever, create_retrieval_chain
    from langchain_classic.chains.combine_documents import create_stuff_documents_chain
    from langchain_community.document_loaders import DirectoryLoader, PyPDFLoader
    from langchain_community.vectorstores import Chroma
    from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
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
    retriever = vectorstore.as_retriever(
        search_type="mmr",
        search_kwargs={
            "k": PRODUCTION.retriever_k,
            "fetch_k": PRODUCTION.retriever_fetch_k,
            "lambda_mult": PRODUCTION.retriever_lambda_mult,
        },
    )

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
            ("system", PRODUCTION.contextualize_prompt),
            MessagesPlaceholder("chat_history", optional=True),
            ("human", "{input}"),
        ]
    )
    history_aware_retriever = create_history_aware_retriever(
        llm,
        retriever,
        contextualize_prompt,
    )
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", PRODUCTION.system_prompt),
            MessagesPlaceholder("chat_history", optional=True),
            ("human", "{input}"),
        ]
    )
    combine_docs_chain = create_stuff_documents_chain(llm, prompt)
    return create_retrieval_chain(history_aware_retriever, combine_docs_chain)
