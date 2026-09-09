from __future__ import annotations

import hashlib
from pathlib import Path

from pypdf import PdfReader

from backend.rag_pipeline import BASELINE, PRODUCTION, validate_corpus
from backend.settings import PROJECT_ROOT


EXPECTED_PDFS = {
    "elden_ring_lore_main.pdf": (
        "86DA2E50F410219CDA06FD59EF2FFFBB2CCE90244F0943E14FA80764835C7C62",
        99,
    ),
    "elden_ring_lore_timeline.pdf": (
        "CF60C7210F07E66E7B41778301AB74FDC86384D5F541E080BBEC2259DCB8B2B9",
        37,
    ),
}


def test_baseline_configuration_is_exact() -> None:
    assert BASELINE.pdf_glob == "**/*.pdf"
    assert BASELINE.loader_show_progress is True
    assert BASELINE.chunk_size == 500
    assert BASELINE.chunk_overlap == 50
    assert BASELINE.embedding_model == "all-MiniLM-L6-v2"
    assert BASELINE.retriever_k == 3
    assert BASELINE.groq_model == "openai/gpt-oss-20b"
    assert BASELINE.temperature == 0
    assert BASELINE.system_prompt == (
        "You are a specialized AI assistant for the user's uploaded domain.\n"
        "Answer questions strictly using ONLY the provided context below.\n"
        "If the answer cannot be found in the context, reply: "
        "'I cannot answer based on the provided domain data.'\n\n"
        "Context:\n{context}"
    )


def test_production_configuration_is_conversation_aware() -> None:
    assert PRODUCTION.chunk_size == 800
    assert PRODUCTION.chunk_overlap == 120
    assert PRODUCTION.retriever_k == 4
    assert PRODUCTION.retriever_fetch_k == 12
    assert PRODUCTION.retriever_lambda_mult == 0.85
    assert PRODUCTION.history_message_limit == 6
    assert PRODUCTION.reasoning_effort == "low"
    assert PRODUCTION.max_answer_tokens == 700
    assert "standalone search query" in PRODUCTION.contextualize_prompt
    assert "Never state those claims as canon" in PRODUCTION.system_prompt
    assert "Respect section boundaries" in PRODUCTION.system_prompt


def test_exact_two_pdf_bytes_and_page_counts() -> None:
    pdf_dir = PROJECT_ROOT / "data" / "pdfs"
    validate_corpus(pdf_dir, tuple(EXPECTED_PDFS))

    total_pages = 0
    for filename, (expected_hash, expected_pages) in EXPECTED_PDFS.items():
        path = pdf_dir / filename
        assert hashlib.sha256(path.read_bytes()).hexdigest().upper() == expected_hash
        pages = len(PdfReader(path).pages)
        assert pages == expected_pages
        total_pages += pages
    assert total_pages == 136


def test_reference_notebooks_are_unchanged_copies() -> None:
    expected_hashes = {
        "PT_M1_Notebook_Gadin.ipynb": "65ADDE6DCD34D92D3322D2E3E654153998CC85C94E7242F5470DF692EEB235EA",
        "1st.ipynb": "79AE886B67BE71E9647FD89814D5B5DC2B47E202DC41E16707129BAD4239A297",
    }
    for filename, expected_hash in expected_hashes.items():
        path = PROJECT_ROOT / "baseline" / filename
        assert hashlib.sha256(path.read_bytes()).hexdigest().upper() == expected_hash
