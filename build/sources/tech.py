#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Loader for technology articles older than 2022.

The source is siavava/ai-tech-articles on Hugging Face (MIT, doi
10.57967/hf/1324). Only the first shard is read. It contains the
corpus collected in 2023, and the other shards contain articles from
2023 and after. A row is only kept if its ``year`` is 2021 or before,
when chat models were not yet in general use.

The articles are owned by their publishers, so the tasks from them are
references, keyed by URL.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

from collections.abc import Iterator
from pathlib import Path

from bench.common import Json
from build.text import (
  SENTENCE_ENDS,
  Doc,
  function_share,
  mostly_prose,
  normalise,
  word_count,
)

FILE = "train-00000.parquet"
LICENCE = "MIT for the dataset. The articles belong to their publishers."

YEAR_FIRST = 2000
YEAR_LAST = 2021
TEXT_MIN_WORDS = 400
TEXT_MAX_WORDS = 3000
BATCH_ROWS = 2000
LINE_MIN_WORDS = 12
FUNCTION_SHARE_MIN = 0.25
PROMOTION = (
  "sponsorship",
  "newsletter",
  "subscribe",
  "sign up",
  "register now",
  "cookies",
  "all rights reserved",
)


def body_lines(text: str) -> list[str]:
  """
  The lines of a scraped page that belong to the article's body.

  A scraped page holds menus, bylines and link lists, one per line.
  A body paragraph is long, ends in sentence punctuation and uses
  many function words, and a menu uses almost none. Lines that
  advertise the site are dropped by their wording.
  """
  kept: list[str] = []

  for line in text.split("\n"):
    line = line.strip()
    is_body = (
      word_count(line) >= LINE_MIN_WORDS
      and line.endswith(SENTENCE_ENDS)
      and function_share(line) >= FUNCTION_SHARE_MIN
      and not any(mark in line.lower() for mark in PROMOTION)
    )

    if is_body:
      kept.append(line)

  return kept


def rows_of(path: Path) -> Iterator[Json]:
  """The rows of the parquet file, read in batches."""
  import pyarrow.parquet as parquet

  table = parquet.ParquetFile(path)
  batches = table.iter_batches(  # pyright: ignore[reportUnknownMemberType]
    batch_size=BATCH_ROWS,
    columns=["year", "url", "text"],
  )

  for batch in batches:
    rows: list[Json] = batch.to_pylist()
    yield from rows


def load(raw: Path) -> Iterator[Doc]:
  """The articles in the year range that read as running prose."""
  for row in rows_of(raw / FILE):
    # Skip an article with no year, or from outside the year range.
    year = row["year"]

    if year is None or not YEAR_FIRST <= year <= YEAR_LAST:
      continue

    # Keep the body, if it is prose of a usable length.
    text = normalise("\n\n".join(body_lines(row["text"] or "")))
    in_range = TEXT_MIN_WORDS <= word_count(text) <= TEXT_MAX_WORDS

    if not in_range or not mostly_prose(text):
      continue

    yield Doc(
      source="tech",
      doc_id=row["url"],
      author=None,
      genre="article",
      text=text,
      licence=LICENCE,
      shippable=False,
      year=year,
    )
