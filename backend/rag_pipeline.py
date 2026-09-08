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
    from langchain_classic.chains import create_retrieval_chain
    from langchain_classic.chains.combine_documents import create_stuff_documents_chain
    from langchain_community.document_loaders import DirectoryLoader, PyPDFLoader
    from langchain_community.vectorstores import Chroma
    from langchain_core.prompts import ChatPromptTemplate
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
        chunk_size=BASELINE.chunk_size,
        chunk_overlap=BASELINE.chunk_overlap,
    )
    documents = text_splitter.split_documents(raw_documents)

    embeddings = HuggingFaceEmbeddings(model_name=BASELINE.embedding_model)
    vectorstore = Chroma.from_documents(documents=documents, embedding=embeddings)
    retriever = vectorstore.as_retriever(search_kwargs={"k": BASELINE.retriever_k})

    llm = ChatGroq(
        model_name=BASELINE.groq_model,
        temperature=BASELINE.temperature,
        api_key=groq_api_key,
    )
    prompt = ChatPromptTemplate.from_messages(
        [("system", BASELINE.system_prompt), ("human", "{input}")]
    )
    combine_docs_chain = create_stuff_documents_chain(llm, prompt)
    return create_retrieval_chain(retriever, combine_docs_chain)
