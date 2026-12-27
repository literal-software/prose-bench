#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Loader for essays and opinion articles by one author in PLOS journals.

The text is from the search API at https://api.plos.org. PLOS articles
are published under CC BY 4.0 or an earlier version of it, and a few
are under CC0. The article types are the ones where one person writes
continuous prose: essays, perspectives, editorials, features and
primers. An article by an editorial team is not used.

Citation marks, headings and figure captions are removed.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Optional

from bench.common import Json
from build.markup import URL
from build.text import (
  Doc,
  mostly_prose,
  normalise,
  without_headings,
  word_count,
)

LICENCE = "CC BY 4.0"
OPEN = re.compile(
  r"creative commons (?:attribution|public domain|cc0)|public domain"
  r"|properly cited|original (?:author|work)[^.]*credited",
  re.IGNORECASE,
)
TEAM = re.compile(r"\b(?:editors?|staff|team|group|committee)\b", re.IGNORECASE)

NUMBERS = r"\[\s*\d+(?:\s*[,–-]\s*\d+)*\s*\]"
CITATION = re.compile(rf"\s*{NUMBERS}(?:\s*[,–-]\s*{NUMBERS})*")
POINTER = re.compile(
  r"\s*\(\s*(?:see )?(?:Figures?|Fig\.?|Tables?|Box(?:es)?)\s*[^()]*\)",
  re.IGNORECASE,
)
SPACE_BEFORE = re.compile(r" +([,.;:!?)])")
GAP = re.compile(r"\s{2,}")
CAPTION = re.compile(
  r"10\.1371/|\((?:left|right|top|bottom)\)"
  r"|\((?:Photo|Image|Illustration|Credit|Figure|Source)\w*:",
  re.IGNORECASE,
)
INITIAL = re.compile(r"\b([A-Z])\.(?=\s)")

TEXT_MIN_WORDS = 400
TEXT_MAX_WORDS = 6000


def dropped(part: str) -> bool:
  """Whether a paragraph is a caption or has a link."""
  return CAPTION.search(part) is not None or URL.search(part) is not None


def clean(body: str) -> str:
  """The paragraphs of an article, without citations and captions."""
  # Remove the citations and the space that each one leaves.
  text = SPACE_BEFORE.sub(r"\1", POINTER.sub("", CITATION.sub("", body)))

  parts = [part for part in GAP.split(text) if not dropped(part)]
  return without_headings(normalise("\n\n".join(parts)))


def key_of(name: str) -> str:
  """A name without its middle initials, which are not always given."""
  return " ".join(INITIAL.sub("", name).split())


def article(row: Json) -> Optional[Doc]:
  """One article, or ``None`` when it cannot be used."""
  # The article must have one person as its author and an open licence.
  authors: list[str] = row.get("author_display", [])
  allowed = OPEN.search(row.get("copyright", "")) is not None

  if len(authors) != 1 or TEAM.search(authors[0]) or not allowed:
    return None

  # Keep prose of a usable length.
  text = clean(row.get("body", ""))
  in_range = TEXT_MIN_WORDS <= word_count(text) <= TEXT_MAX_WORDS

  if not in_range or not mostly_prose(text):
    return None

  name = authors[0].strip()

  return Doc(
    source="plos",
    doc_id=row["id"],
    author=key_of(name),
    genre="academic",
    text=text,
    licence=LICENCE,
    shippable=True,
    year=int(row["publication_date"][:4]),
    credit=f"{name}, https://doi.org/{row['id']}, {LICENCE}",
  )


def load(raw: Path) -> Iterator[Doc]:
  """Each article that one person wrote."""
  for path in sorted(raw.glob("articles-*.json")):
    for row in json.loads(path.read_text("utf-8"))["response"]["docs"]:
      doc = article(row)

      if doc is not None:
        yield doc
