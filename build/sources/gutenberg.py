#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Loader for Project Gutenberg collections, split into pieces.

A piece is one essay or one story. The book ids are listed in
``build/gutenberg_books.toml``. Each book is from before 1929 and is in
the public domain in the United States. The Gutenberg licence text at
the start and the end of each book is removed, so only the author's
text is left.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import re
import tomllib
from collections.abc import Iterator
from pathlib import Path

from build.text import Doc, normalise, without_headings, word_count

BOOKS = Path(__file__).resolve().parent.parent / "gutenberg_books.toml"
LICENCE = "Public domain (US)"

START = re.compile(r"\*\*\* ?START OF TH(?:E|IS) PROJECT GUTENBERG.*")
END = re.compile(r"\*\*\* ?END OF TH(?:E|IS) PROJECT GUTENBERG.*")
GAP = re.compile(r"\n[ \t]*\n[ \t]*\n+")
NUMBERING = re.compile(
  r"^(?:chapter|essay|book|part|no\.?)?\s*[ivxlc\d]+[.:)]?\s*",
  re.IGNORECASE,
)

PIECE_MIN_WORDS = 500
PIECE_MAX_WORDS = 7000
HEADING_MAX_WORDS = 12


def body_of(raw_text: str) -> str:
  """The text of a book between Gutenberg's start and end markers."""
  text = raw_text.replace("\r\n", "\n")
  start = START.search(text)
  end = END.search(text)

  # Use the whole file on a side that has no marker.
  begin = start.end() if start else 0
  finish = end.start() if end else len(text)
  return text[begin:finish]


def is_heading(block: str) -> bool:
  """Whether a block between blank lines is the title of a piece."""
  # A title has three lines at most.
  lines = [line.strip() for line in block.strip().split("\n")]
  lines = [line for line in lines if line]

  if not lines or len(lines) > 3:
    return False

  # A title is short and is not cut in the middle of a phrase.
  title = " ".join(lines)

  if word_count(title) > HEADING_MAX_WORDS or title.endswith(","):
    return False

  # A title is in upper case, or is only a number.
  letters = [char for char in title if char.isalpha()]

  if not letters:
    return bool(NUMBERING.fullmatch(title))

  return all(char.isupper() for char in letters)


def pieces_of(text: str) -> list[tuple[str, str]]:
  """
  The title and body of each piece in a collection.

  A piece opens at an upper-case heading that follows two or more
  blank lines. Its body is the text up to the next heading.
  """
  blocks = [block for block in GAP.split(text) if block.strip()]
  found: list[tuple[str, list[str]]] = []

  for block in blocks:
    head, _, rest = block.strip().partition("\n\n")

    # Open a piece at a heading, or add the block to the open piece. The
    # text before the first heading is left out.
    if is_heading(head):
      title = NUMBERING.sub("", " ".join(head.split())) or head
      found.append((title.strip(), [rest] if rest else []))
    elif found:
      found[-1][1].append(block)

  return [(title, "\n\n".join(body)) for title, body in found]


def load(raw: Path) -> Iterator[Doc]:
  """Every piece of every pinned book that falls within the size bounds."""
  books = tomllib.loads(BOOKS.read_text("utf-8"))["book"]

  for book in books:
    path = raw / f"pg{book['id']}.txt"

    if not path.exists():
      continue

    text = body_of(path.read_text("utf-8", "replace"))

    for index, (title, body) in enumerate(pieces_of(text)):
      # Remove the underscores that mark italic text.
      piece = without_headings(normalise(body.replace("_", "")))

      if not PIECE_MIN_WORDS <= word_count(piece) <= PIECE_MAX_WORDS:
        continue

      yield Doc(
        source="gutenberg",
        doc_id=f"pg{book['id']}/{index:03d}/{title[:60]}",
        author=book["author"],
        genre=book["genre"],
        text=piece,
        licence=LICENCE,
        shippable=True,
        year=None,
      )
