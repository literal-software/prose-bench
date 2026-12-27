#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Loader for text that the owner of a private set supplies.

Each piece is a ``.txt`` or ``.md`` file in ``data/raw/own/<author>/``.
The folder is not in the repository. Use text that was never published:
it is the only text that a model cannot know. An author must have four
or more pieces of 300 words or more.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

from collections.abc import Iterator
from pathlib import Path

from build.markup import from_markdown
from build.text import (
  Doc,
  mostly_prose,
  normalise,
  without_headings,
  word_count,
)

LICENCE = "Not for distribution"
SUFFIXES = {".txt", ".md"}
TEXT_MIN_WORDS = 300


def load(raw: Path) -> Iterator[Doc]:
  """Each file in the folder of each author."""
  for path in sorted(raw.glob("*/*")):
    if path.suffix not in SUFFIXES:
      continue

    # Remove the markup and the headings, and keep long prose.
    text = without_headings(normalise(from_markdown(path.read_text("utf-8"))))

    if word_count(text) < TEXT_MIN_WORDS or not mostly_prose(text):
      continue

    # The name of the folder is the author.
    yield Doc(
      source="own",
      doc_id=f"{path.parent.name}/{path.name}",
      author=path.parent.name,
      genre="unpublished",
      text=text,
      licence=LICENCE,
      shippable=False,
    )
