#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Loader for the human rows of four prose domains of RAID.

Dugan et al. (2024), "RAID: A Shared Benchmark for Robust Evaluation
of Machine-Generated Text Detectors", ACL 2024 (MIT).

The human text in RAID is from older datasets: book summaries (Bamman
and Smith, 2013), BBC news (Greene and Cunningham, 2006), Reddit posts
(Völske et al., 2017) and IMDb reviews (Maas et al., 2011).

Four domains are left out. The abstracts and Wikipedia domains contain
text from after 2021. The poetry and recipes domains are not
continuous prose.

The MIT licence applies to the compilation and not to the source text,
so the tasks from these rows are references.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import csv
import re
import sys
from collections.abc import Iterator
from pathlib import Path

from build.text import Doc, mostly_prose, normalise, word_count

FILE = "train_none.csv"
LICENCE = "MIT for the compilation. Upstream terms apply to the text."
DOMAINS = {
  "books": "summary",
  "news": "news",
  "reddit": "forum",
  "reviews": "review",
}
YEARS = {"books": 2013, "news": 2005, "reddit": 2016, "reviews": 2011}

BREAK = re.compile(r"<br\s*/?>")

TEXT_MIN_WORDS = 250
TEXT_MAX_WORDS = 2500


def load(raw: Path) -> Iterator[Doc]:
  """The human-written rows of the kept domains that are long enough to use."""
  csv.field_size_limit(sys.maxsize)

  with (raw / FILE).open(newline="", encoding="utf-8") as handle:
    for row in csv.DictReader(handle):
      # Skip the text of models and the domains that are not used.
      if row["model"] != "human" or row["domain"] not in DOMAINS:
        continue

      # Keep prose of a usable length.
      text = normalise(BREAK.sub("\n\n", row["generation"]))
      in_range = TEXT_MIN_WORDS <= word_count(text) <= TEXT_MAX_WORDS

      if not in_range or not mostly_prose(text):
        continue

      yield Doc(
        source="raid",
        doc_id=row["id"],
        author=None,
        genre=DOMAINS[row["domain"]],
        text=text,
        licence=LICENCE,
        shippable=False,
        year=YEARS[row["domain"]],
      )
