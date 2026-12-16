"""Short questions with numbered choices, so a reply can be just a number."""

from __future__ import annotations

import re

MAX_CHOICES = 5
NUMBER_WORDS = {"one": 1, "first": 1, "two": 2, "second": 2, "three": 3, "third": 3, "four": 4, "fourth": 4, "five": 5, "fifth": 5}


def numbered(question: str, choices: list[str]) -> str:
    if not choices or len(choices) > MAX_CHOICES:
        return question
    return question + "\n" + "\n".join(f"{i}. {c}" for i, c in enumerate(choices, 1))


def expand_answer(text: str, choices: list[str]) -> str:
    """'2', 'number two' or 'the second one' becomes the second choice. Anything else is left as said."""
    m = re.fullmatch(r"(?:the |number |option )?(\d+|[a-z]+)(?: one)?[.!]?", text.lower())
    if not m:
        return text
    word = m.group(1)
    n = int(word) if word.isdigit() else NUMBER_WORDS.get(word, 0)
    return choices[n - 1] if 0 < n <= len(choices) else text
