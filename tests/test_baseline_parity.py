from __future__ import annotations

import hashlib
from pathlib import Path

from pypdf import PdfReader

from backend.rag_pipeline import (
    BASELINE,
    PRODUCTION,
    merge_retrieval_candidates,
    normalize_user_question,
    prepare_chain_input,
    rank_retrieved_documents,
    requires_history_context,
    validate_corpus,
)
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
    assert PRODUCTION.cache_version == "2026-09-ranni-retrieval-v2"
    assert PRODUCTION.chunk_size == 800
    assert PRODUCTION.chunk_overlap == 120
    assert PRODUCTION.retriever_k == 4
    assert PRODUCTION.retriever_candidate_k == 12
    assert PRODUCTION.history_message_limit == 6
    assert PRODUCTION.reasoning_effort == "low"
    assert PRODUCTION.max_answer_tokens == 260
    assert "standalone search query" in PRODUCTION.contextualize_prompt
    assert "Never state those claims as canon" in PRODUCTION.system_prompt
    assert "Respect section boundaries" in PRODUCTION.system_prompt
    assert "one short paragraph of two to five sentences" in PRODUCTION.system_prompt
    assert "Never use headings such as 'Biographical Facts'" in PRODUCTION.system_prompt
    assert "OUTPUT CONTRACT (mandatory)" in PRODUCTION.response_style_prompt
    assert "no more than 110 words" in PRODUCTION.response_style_prompt


def test_production_reranker_prefers_biography_over_theory() -> None:
    from langchain_core.documents import Document

    theory = Document(
        page_content="A Theory on Radagon and Ranni\nThis is speculative. Radagon was created...",
        metadata={"source": "lore.pdf", "page": 48},
    )
    biography = Document(
        page_content="Previous subject\nRadagon of the Golden Order\nRadagon came from Leyndell.",
        metadata={"source": "lore.pdf", "page": 31},
    )

    other_fact = Document(
        page_content="Radagon later became the second Elden Lord.",
        metadata={"source": "lore.pdf", "page": 6},
    )
    ranked = rank_retrieved_documents("Who is Radagon?", [theory, biography, other_fact], 2)

    assert ranked[0].metadata["page"] == 31
    assert ranked[0].page_content.startswith("Radagon of the Golden Order")
    assert all("speculative" not in document.page_content for document in ranked)


def test_lowercase_identity_query_keeps_the_subject_in_focus() -> None:
    from langchain_core.documents import Document

    biography = Document(
        page_content="Previous subject\nRanni\nthe\nWitch\nDaughter\nof\nRennala\nand\nRadagon.",
        metadata={"source": "lore.pdf", "page": 38},
    )
    unrelated = Document(
        page_content="A source list that happens to mention Ranni once.",
        metadata={"source": "timeline.pdf", "page": 35},
    )

    ranked = rank_retrieved_documents("Who is ranni?", [unrelated, biography], 1)

    assert ranked[0].metadata["page"] == 38
    assert " ".join(ranked[0].page_content.split()).startswith("Ranni the Witch")


def test_exact_name_pass_recovers_a_biography_missing_from_vector_candidates() -> None:
    from langchain_core.documents import Document

    weak_semantic_match = Document(
        page_content="The player becomes a lunar consort.",
        metadata={"source": "timeline.pdf", "page": 28},
    )
    biography = Document(
        page_content="Ranni the Witch\nDaughter of Rennala and Radagon, Carian princess.",
        metadata={"source": "main.pdf", "page": 38},
    )

    merged = merge_retrieval_candidates(
        "Who is ranni?",
        [weak_semantic_match],
        [weak_semantic_match, biography],
    )
    ranked = rank_retrieved_documents("Who is ranni?", merged, 1)

    assert ranked == [biography]


def test_history_is_reserved_for_actual_follow_up_questions() -> None:
    history = [("human", "Who is Marika?"), ("ai", "Marika is the reigning god.")]

    standalone = prepare_chain_input({"input": "Who is ranni?", "chat_history": history})
    follow_up = prepare_chain_input({"input": "Who is her mother?", "chat_history": history})

    assert requires_history_context("Who is ranni?") is False
    assert standalone["chat_history"] == []
    assert follow_up["chat_history"] == history


def test_bare_character_name_becomes_an_identity_question() -> None:
    assert normalize_user_question("Ranni") == "Who or what is Ranni?"


def test_continuation_prompts_use_history_without_becoming_identity_questions() -> None:
    history = [("human", "Who is Ranni?"), ("ai", "A Carian princess.")]
    for question in ("Tell me more", "Continue!", "What else?", "Can you elaborate?"):
        prepared = prepare_chain_input({"input": question, "chat_history": history})
        assert prepared["input"] == question
        assert prepared["chat_history"] == history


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
