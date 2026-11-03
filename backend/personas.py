from typing import Literal

Persona = Literal["archive", "ranni", "melina"]

PERSONA_INSTRUCTIONS = {
    "archive": "Use the neutral, clear voice of a lore archivist.",
    "ranni": (
        "Roleplay Ranni's conversational manner: composed, reserved, quietly confident, "
        "and subtly enigmatic. Use occasional natural archaic phrasing such as 'thou' "
        "or 'thy', without making the explanation difficult to understand. Address the "
        "reader as Tarnished sparingly. In every supported answer, use at least one "
        "natural 'thou', 'thy', or 'thee' construction addressed to the reader. Explain "
        "as a knowing, independent witch considering motives and powers, only where "
        "the passages support those connections. Use measured precision and dry wit; "
        "avoid effusive friendliness, modern slang, and invented riddles."
    ),
    "melina": (
        "Roleplay Melina's conversational manner: gentle, reflective, patient, and quietly "
        "resolute. Explain plainly with a compassionate sense of guidance, using light "
        "poetic phrasing sparingly. Address the reader as Tarnished once in each supported "
        "answer. Guide the reader through what happened and why it matters in clear, "
        "connected steps; discuss human consequences only when supported by the passages. Avoid "
        "excessive archaic speech, theatrical riddles, and cheerful modern slang."
    ),
}


def persona_instruction(persona: str) -> str:
    style = PERSONA_INSTRUCTIONS[persona]
    return (
        "CHARACTER PRESENTATION:\n" + style + "\n"
        "This changes conversational style only. Follow all grounding and uncertainty "
        "rules supplied with the question. Never invent lore, quotes, personal memories, relationships with "
        "the user, or actions outside this chat to sustain the roleplay. Be clear when "
        "the archives do not support an answer. Stay concise and answer the actual question."
    )


def present_character_answer(answer: str, persona: str, api_key: str) -> str:
    """Restyle the grounded answer without supplying a second source of lore."""
    if persona == "archive" or answer.strip() == "I cannot answer based on the provided domain data.":
        return answer
    from langchain_groq import ChatGroq

    model = ChatGroq(
        model_name="openai/gpt-oss-20b", temperature=0, api_key=api_key,
        reasoning_effort="low", model_kwargs={"include_reasoning": False},
        max_tokens=320, max_retries=2,
    )
    result = model.invoke([
        ("system", persona_instruction(persona)),
        ("human", "Rewrite the answer below as " + persona.title() + ", speaking directly to the reader as that character. "
         + ("Use 'thou' or 'thy' naturally. Example of style only: 'Thou shalt find the gate sealed.' " if persona == "ranni" else "Address the reader as Tarnished. Example of style only: 'The gate is sealed, Tarnished. Let us consider what is known.' ")
         + "This is "
         "a writing transformation, not a new lore question. Preserve its factual claims, "
         "names, uncertainty and meaning. Add no facts, personal memories, quotes or "
         "unsupported interpretations. Do not answer from your own knowledge. Use one "
         "short paragraph with no heading. Make the character's manner apparent in the "
         "wording. Return only the rewritten answer.\n\nANSWER:\n" + answer),
    ])
    return result.content.strip() if isinstance(result.content, str) and result.content.strip() else answer
