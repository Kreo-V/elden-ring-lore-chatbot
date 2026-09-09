from __future__ import annotations

import re


_LIST_REQUEST = re.compile(
    r"\b(list|enumerate|name all|which are|what are|who are|how many)\b",
    re.IGNORECASE,
)
_BULLET_PREFIX = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)")
_MARKDOWN_HEADING = re.compile(r"^\s*#{1,6}\s+")
_SOURCE_DISCLAIMER = re.compile(
    r"^(?:these|those|the above) (?:facts|points|details).*"
    r"(?:provided|retrieved|context|source)",
    re.IGNORECASE,
)


def _plain_markdown(text: str) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
    text = re.sub(r"__(.+?)__", r"\1", text)
    text = re.sub(r"(?<!\*)\*([^*]+?)\*(?!\*)", r"\1", text)
    return text.strip()


def format_chat_answer(answer: str, question: str) -> str:
    """Normalize model prose for the web UI without changing its factual content."""

    normalized = answer.replace("&#x20;", " ").replace("&#32;", " ").strip()
    if not normalized:
        return normalized

    raw_lines = [line.strip() for line in normalized.splitlines() if line.strip()]
    cleaned_lines: list[tuple[bool, str]] = []
    for index, line in enumerate(raw_lines):
        is_bullet = bool(_BULLET_PREFIX.match(line))
        content = _BULLET_PREFIX.sub("", _MARKDOWN_HEADING.sub("", line)).strip()
        plain = _plain_markdown(content)
        plain_lower = plain.lower().rstrip(":")
        looks_like_title = (
            not is_bullet
            and not plain.endswith((".", "?", "!"))
            and len(plain.split()) <= 8
            and (
                index == 0
                or "biographical fact" in plain_lower
                or plain_lower in {"established facts", "key facts", "lore summary"}
            )
        )
        if looks_like_title or _SOURCE_DISCLAIMER.match(plain):
            continue
        if plain:
            cleaned_lines.append((is_bullet, plain))

    if not cleaned_lines:
        return _plain_markdown(normalized)

    if _LIST_REQUEST.search(question):
        return "\n".join(f"- {text}" if is_bullet else text for is_bullet, text in cleaned_lines)

    prose = " ".join(text for _, text in cleaned_lines)
    sentences = re.split(r"(?<=[.!?])\s+", prose)
    selected: list[str] = []
    word_count = 0
    for sentence in sentences:
        sentence_words = sentence.split()
        if selected and (len(selected) >= 4 or word_count + len(sentence_words) > 110):
            break
        selected.append(sentence)
        word_count += len(sentence_words)
    return " ".join(selected).strip()
