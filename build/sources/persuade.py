#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Loader for PERSUADE 2.0: argumentative essays by American students.

Crossley et al. (2024), "A large-scale corpus for assessing written
argumentation: PERSUADE 2.0", Assessing Writing 61 (CC BY 4.0). The
essays are by students in grades 6 to 12.

Only the rows of the ``train`` part are used. That part was first
published in December 2021, for the Feedback Prize competition, so
each essay in it is older than 2022. Only essays with a score of 4 or
more out of 6 are used, because many of the others cannot be divided
into sentences.

There is one essay for each student and no author id. The personal data
in the corpus, such as gender and ethnicity, is not read.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import csv
import sys
from collections.abc import Iterator
from pathlib import Path

from build.text import Doc, mostly_prose, normalise, word_count

FILE = "persuade_2.0_train.csv"
LICENCE = "CC BY 4.0"
PART = "train"
SCORE_MIN = 4
TEXT_MIN_WORDS = 350
TEXT_MAX_WORDS = 2500


def is_kept(row: dict[str, str]) -> bool:
  """Whether an essay is in the open part of the corpus with a good score."""
  score = int(row["holistic_essay_score"] or 0)
  return row["competition_set"] == PART and score >= SCORE_MIN


def load(raw: Path) -> Iterator[Doc]:
  """The essays with a good score that are long enough to use."""
  csv.field_size_limit(sys.maxsize)
  seen: set[str] = set()

  with (raw / FILE).open(newline="", encoding="utf-8") as handle:
    for row in csv.DictReader(handle):
      # The file has several rows for each essay. Use the first one.
      essay = row["essay_id_comp"]

      if essay in seen or not is_kept(row):
        continue

      seen.add(essay)

      # Keep prose of a usable length.
      text = normalise(row["full_text"])
      in_range = TEXT_MIN_WORDS <= word_count(text) <= TEXT_MAX_WORDS

      if not in_range or not mostly_prose(text):
        continue

      yield Doc(
        source="persuade",
        doc_id=essay,
        author=None,
        genre="student essay",
        text=text,
        licence=LICENCE,
        shippable=True,
      )
