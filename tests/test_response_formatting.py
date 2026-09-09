from backend.response_formatting import format_chat_answer


def test_unsolicited_heading_and_bullets_become_concise_prose() -> None:
    answer = """**Queen Marika**

- Marika is the ruler of the Lands Between.
- She shattered the Elden Ring.
- She is the mother of several demigods.
- She became doubtful of the Golden Order.
- This fifth detail should be omitted.

These facts are taken directly from the provided context.
"""

    formatted = format_chat_answer(answer, "Who is Queen Marika?")

    assert formatted == (
        "Marika is the ruler of the Lands Between. She shattered the Elden Ring. "
        "She is the mother of several demigods. She became doubtful of the Golden Order."
    )
    assert "**" not in formatted
    assert "- " not in formatted
    assert "provided context" not in formatted


def test_explicit_list_request_preserves_bullets() -> None:
    answer = """**Children**
- Godwyn
- Morgott
- Mohg
"""

    formatted = format_chat_answer(answer, "List Marika's children.")

    assert formatted == "- Godwyn\n- Morgott\n- Mohg"


def test_encoded_spaces_are_removed() -> None:
    assert format_chat_answer("Radagon&#x20;was Marika's consort.", "Who was Radagon?") == (
        "Radagon was Marika's consort."
    )
