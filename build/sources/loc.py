#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Loader for diaries and letters transcribed for the Library of Congress.

The source is the transcription datasets of the By the People program:
the journals of Benajah Jay Antrim (1849), the letterbooks of Louis M.
Goldsborough (1853 to 1867) and the diaries of three members of the
Blackwell family. Volunteers transcribed the handwritten pages, and the
datasets were released from 2024 to 2026.

This text was never printed as a book, and each dataset is a zip file,
so it is unlikely to be in the text that a model was trained on. It is
only used in the private set. A task that is committed would end that
protection, so ``shippable`` is false for every document.

A page is not a complete piece. The pages of a volume are joined in
order and divided into pieces at the end of a sentence.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import csv
import io
import re
import sys
import zipfile
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path

from bench.common import Json
from build.text import Doc, cut, mostly_prose, normalise, units, word_count

LICENCE = "Public domain (US)"

# The archive, the start of the project name, the author and the genre.
SERIES = (
  ("antrim.zip", "Journal no.", "Benajah Jay Antrim", "diary"),
  ("goldsborough.zip", "Letterbooks", "Louis M. Goldsborough", "letter"),
  ("blackwell.zip", "Alice Stone Blackwell: D", "Alice Blackwell", "diary"),
  ("blackwell.zip", "Elizabeth Blackwell: D", "Elizabeth Blackwell", "diary"),
  ("blackwell.zip", "Henry Browne Blackwell: D", "Henry Blackwell", "diary"),
)
DONE = "completed"

MARGINAL = re.compile(r"\[\*.*?\*\]", re.DOTALL)
CROSSED_OUT = re.compile(r"\[-.*?-\]|~~.*?~~", re.DOTALL)
UNCLEAR = re.compile(
  r"\[\s*\?*\s*\]|\[(?:illegible|blank)[^\]]*\]", re.IGNORECASE
)
BRACKETS = re.compile(r"[\[\]¶]")
BROKEN_WORD = re.compile(r"(\w)[-=]\s*\n\s*(\w)")
PAGE_NUMBER = re.compile(r"^\s*\W*\d{1,3}\W*$", re.MULTILINE)

# One piece in four is long enough for a Longform reference.
PIECE_WORDS = (1700, 600, 600, 600)
PIECE_MIN_WORDS = 450


def clean(page: str) -> str:
  """One page, without the marks of the transcriber."""
  text = CROSSED_OUT.sub("", MARGINAL.sub("", page.replace("\r\n", "\n")))
  text = PAGE_NUMBER.sub("", BRACKETS.sub("", UNCLEAR.sub("", text)))
  return BROKEN_WORD.sub(r"\1\2", text).strip()


def rows_of(path: Path) -> Iterator[Json]:
  """The rows of the one CSV file in an archive."""
  csv.field_size_limit(sys.maxsize)

  with zipfile.ZipFile(path) as archive:
    name = next(item for item in archive.namelist() if item.endswith(".csv"))

    with archive.open(name) as handle:
      yield from csv.DictReader(io.TextIOWrapper(handle, "utf-8-sig"))


def volumes(path: Path, project: str) -> dict[str, list[str]]:
  """The pages of each volume in a series, in their order."""
  found: dict[str, list[tuple[int, str]]] = defaultdict(list)

  # Collect the finished pages of the series, with their page numbers.
  for row in rows_of(path):
    wanted = row["Project"].startswith(project)

    if wanted and row["AssetStatus"] == DONE:
      number = int(row["Asset"].rsplit("-", 1)[1])
      found[row["ItemId"]].append((number, clean(row["Transcription"])))

  # Sort the pages by number, and then remove the numbers.
  return {
    volume: [page for _, page in sorted(pages)]
    for volume, pages in sorted(found.items())
  }


def pieces_of(pages: list[str]) -> Iterator[tuple[int, str]]:
  """
  The pieces that a volume is cut into, with their numbers.

  A piece that is too short or is not prose is left out, and its number
  is not used again.
  """
  sentences = units(normalise("\n".join(page for page in pages if page)))
  start = 0
  index = 0

  while start < len(sentences):
    # The sizes are used in turn, so a volume has short and long pieces.
    limit = PIECE_WORDS[index % len(PIECE_WORDS)]
    text, start = cut(sentences, start, limit)
    index += 1

    if word_count(text) >= PIECE_MIN_WORDS and mostly_prose(text):
      yield index, text


def load(raw: Path) -> Iterator[Doc]:
  """The pieces of each volume by one of the five writers."""
  for archive, project, author, genre in SERIES:
    for volume, pages in volumes(raw / archive, project).items():
      for index, text in pieces_of(pages):
        yield Doc(
          source="loc",
          doc_id=f"{volume}/{index:03d}",
          author=author,
          genre=genre,
          text=text,
          licence=LICENCE,
          shippable=False,
        )
