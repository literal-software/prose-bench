#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""Text functions, and the document record returned by every loader."""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import hashlib
import re
from dataclasses import dataclass
from typing import Optional

WORD = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’\-]*")
SENTENCE_END = re.compile(r"(?<=[.!?])[\"'”’)]*\s+(?=[\"'“‘(]*[A-Z0-9])")
ABBREVIATION = re.compile(
  r"(?:^|[\s(\"“])(?:[A-Z]|Mr|Mrs|Ms|Dr|St|Mt|Prof|Gen|Col|Lt|Sen|Rep"
  r"|Gov|Rev|Hon|Jr|Sr|vs|No|Inc|Co|Corp|Ltd|etc)\.$"
)
SPACES = re.compile(r"[ \t]+")
BLANK_LINES = re.compile(r"\n\s*\n+")

SENTENCE_ENDS = (".", "!", "?", '"', "”", "’", ")")
HEADING_WORDS = 10
SENTENCES_MIN = 10
SENTENCE_MEDIAN = (8, 40)
SENTENCE_LONGEST = 130
FUNCTION_WORDS = frozenset({
  "the", "a", "an", "of", "to", "and", "in", "that", "is", "was", "it",
  "for", "on", "with", "as", "by", "at", "be", "this", "from", "or",
  "are", "but", "not", "have", "had", "his", "her", "their", "they",
  "we", "you", "he", "she", "i",
})  # fmt: skip


@dataclass(frozen=True)
class Doc:
  """
  One human-written document.

  ``author`` is a stable id within its source, or ``None`` where the
  source does not attribute its texts. ``shippable`` says whether the
  licence lets the text itself be committed to this repository.
  ``credit`` is the attribution, where the licence requires one for each
  text.
  """

  source: str
  doc_id: str
  author: Optional[str]
  genre: str
  text: str
  licence: str
  shippable: bool
  year: Optional[int] = None
  credit: Optional[str] = None


@dataclass(frozen=True)
class Edit:
  """
  A text before and after a revision by its own author.

  ``note`` is the author's description of the revision, and ``labels``
  are the types of the edits in it. Each one is empty where the source
  does not have it.
  """

  source: str
  doc_id: str
  author: Optional[str]
  genre: str
  before: str
  after: str
  note: str
  labels: tuple[str, ...]
  licence: str
  shippable: bool
  credit: Optional[str] = None


def words(text: str) -> list[str]:
  """The words of a text, in order."""
  return WORD.findall(text)


def word_count(text: str) -> int:
  """The number of words in a text."""
  return len(words(text))


def paragraphs(text: str) -> list[str]:
  """The paragraphs of a text, each on one line."""
  parts: list[str] = []

  for block in BLANK_LINES.split(text.strip()):
    # Join the lines of the block and reduce each run of spaces.
    line = SPACES.sub(" ", block.replace("\n", " ")).strip()

    if line:
      parts.append(line)

  return parts


def sentences(paragraph: str) -> list[str]:
  """
  The sentences of one paragraph, split at end punctuation.

  A full stop after an initial or a title ("M. France", "Mr. Ghosn")
  does not end a sentence.
  """
  found: list[str] = []

  for part in SENTENCE_END.split(paragraph):
    part = part.strip()

    if not part:
      continue

    # Join the part to the one before it if that ends in an abbreviation.
    if found and ABBREVIATION.search(found[-1]):
      found[-1] = f"{found[-1]} {part}"
    else:
      found.append(part)

  return found


def normalise(text: str) -> str:
  """A text rewritten as paragraphs with one blank line between them."""
  return "\n\n".join(paragraphs(text))


def digest(text: str) -> str:
  """
  The sha256 of a text.

  A rebuild is checked against this hash when the text itself is not committed.
  """
  return hashlib.sha256(text.encode("utf-8")).hexdigest()


def mostly_prose(text: str) -> bool:
  """Whether a text is running prose, as opposed to a table, a list or code."""
  parts = paragraphs(text)

  if not parts:
    return False

  # Prose is mostly letters, and most of its paragraphs are long.
  letters = sum(char.isalpha() or char.isspace() for char in text)
  long_parts = sum(word_count(part) >= 25 for part in parts)
  return letters / len(text) > 0.9 and long_parts / len(parts) >= 0.6


def without_headings(text: str) -> str:
  """
  A text without its section titles.

  A title is a short line with no end punctuation.
  """
  kept: list[str] = []

  for part in paragraphs(text):
    titled = word_count(part) <= HEADING_WORDS and not part.endswith(
      SENTENCE_ENDS
    )

    if not titled:
      kept.append(part)

  return "\n\n".join(kept)


def function_share(text: str) -> float:
  """The share of a text's words that are common function words."""
  tokens = [word.lower() for word in words(text)]

  if not tokens:
    return 0.0

  return sum(token in FUNCTION_WORDS for token in tokens) / len(tokens)


def steady_sentences(text: str) -> bool:
  """
  Whether a text splits into sentences of ordinary length.

  Lists, quizzes and prose with no full stops do not, and they
  cannot be cut into notes, passages or openings.
  """
  sizes = sorted(word_count(sentence) for _, sentence in units(text))

  if len(sizes) < SENTENCES_MIN:
    return False

  # Check the middle length and the longest sentence.
  median = sizes[len(sizes) // 2]
  return SENTENCE_MEDIAN[0] <= median <= SENTENCE_MEDIAN[1] and (
    sizes[-1] <= SENTENCE_LONGEST
  )


def units(text: str) -> list[tuple[bool, str]]:
  """
  The sentences of a text. Each is marked when it opens a paragraph.

  Sources differ in whether they kept paragraph breaks, so every cut
  is made at a sentence end and breaks are carried where they exist.
  """
  found: list[tuple[bool, str]] = []

  for part in paragraphs(text):
    for index, sentence in enumerate(sentences(part)):
      found.append((index == 0, sentence))

  return found


def join(pieces: list[tuple[bool, str]]) -> str:
  """Joins sentences back into text and restores their paragraph breaks."""
  text = ""

  for opens, sentence in pieces:
    # The first sentence has nothing before it, so it gets no break.
    if not text:
      text = sentence
    elif opens:
      text += "\n\n" + sentence
    else:
      text += " " + sentence

  return text


def cut(
  pieces: list[tuple[bool, str]],
  start: int,
  limit: int,
) -> tuple[str, int]:
  """
  Takes whole sentences from ``start`` until the word limit is reached.

  Returns the text and the index of the first sentence that was left.
  The first sentence is always taken, however long it is.
  """
  index = start
  total = 0

  while index < len(pieces):
    size = word_count(pieces[index][1])

    # Stop before a sentence that would go over the limit.
    if index > start and total + size > limit:
      break

    total += size
    index += 1

  return join(pieces[start:index]), index


def take_words(text: str, limit: int) -> str:
  """The opening of a text, cut at a sentence end within a word limit."""
  return cut(units(text), 0, limit)[0]
