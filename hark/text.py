"""Transcript logic with no I/O: agreement between passes and edits to typed text."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

_NON_WORD = re.compile(r"[^\w&']+")
# Whisper's non-speech markers ("[BLANK_AUDIO]", "[Music]", "*sigh*").
_ANNOTATION = re.compile(r"\[[^\]]*\]|\*[^*]*\*")
_SPACES = re.compile(r"\s+")


def clean(text: str) -> str:
    """Whisper output as it should be typed: annotations dropped, spacing collapsed."""
    return _SPACES.sub(" ", _ANNOTATION.sub(" ", text)).strip()


def norm(word: str) -> str:
    """A word for comparison: case and attached punctuation do not count."""
    return _NON_WORD.sub("", word.lower())


def agreed_prefix(a: list[str], b: list[str]) -> int:
    n = 0
    while n < len(a) and n < len(b) and norm(a[n]) == norm(b[n]):
        n += 1
    return n


@dataclass
class Agreement:
    """LocalAgreement-2 over successive passes on a growing recording.

    A word is committed once two consecutive passes agree on it and on the word
    after it: Whisper attaches punctuation to a word only after hearing what
    follows. Committed words are never rewritten, so typed text grows
    append-only; only the tentative tail of at most `tail_words` words changes.
    """

    tail_words: int = 3
    committed: list[str] = field(default_factory=list)
    previous: list[str] = field(default_factory=list)

    def update(self, words: list[str]) -> str:
        upto = agreed_prefix(self.previous, words) - 1
        if upto > len(self.committed):
            self.committed.extend(words[len(self.committed) : upto])
        self.previous = words
        tail = words[len(self.committed) :][: self.tail_words]
        return " ".join(self.committed + tail)


def edit(shown: str, target: str) -> tuple[int, str]:
    """Backspaces and text that turn `shown` into `target` at the cursor."""
    n = 0
    limit = min(len(shown), len(target))
    while n < limit and shown[n] == target[n]:
        n += 1
    return len(shown) - n, target[n:]
