#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Loader for revised arXiv abstracts from IteraTeR.

Du et al. (2022), "Understanding Iterative Revision from Human-Written
Text", ACL 2022 (Apache 2.0). arXiv releases its metadata, which
includes the abstracts, under CC0 1.0.

A record has one version of an abstract and the version that replaced
it. In the ``human_doc`` part, each edit has an intent given by an
annotator, such as ``clarity`` or ``fluency``. The records of the
``full_doc`` part have no intents. The Wikipedia and Wikinews records
are not used, because an article there has many authors.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import json
import re
from collections.abc import Iterator
from itertools import pairwise
from pathlib import Path

from bench.common import Json, json_lines
from build.text import Edit, normalise, words

LICENCE = "CC0 1.0"
PARTS = ("human_doc", "full_doc")
SPLITS = ("train", "dev", "test")

ARXIV_ID = re.compile(r"\d{4}\.\d{4,5}")
SPACE_BEFORE = re.compile(r"\s+([,.;:!?)])")
MATH = re.compile(r"[$\\]|\^\{|URL")


def records(path: Path) -> list[Json]:
  """The records of a file, which is a JSON array or JSON lines."""
  text = path.read_text("utf-8")
  return json.loads(text) if text.startswith("[") else json_lines(text)


def clean(text: str) -> str:
  """An abstract without the spaces that the dataset has before a comma."""
  return normalise(SPACE_BEFORE.sub(r"\1", text))


def has_joined_words(before: str, after: str) -> bool:
  """
  Whether two words are joined where the dataset removed a space.

  They are found by a word in one version that is two adjacent words in
  the two versions.
  """
  both = [words(before), words(after)]
  pairs = {
    first + second
    for tokens in both
    for first, second in pairwise(tokens)
    if min(len(first), len(second)) > 1
  }
  return any(token in pairs for tokens in both for token in tokens)


def load_edits(raw: Path) -> Iterator[Edit]:
  """Each revision of an arXiv abstract that has no formulas."""
  seen: set[str] = set()

  for part in PARTS:
    for split in SPLITS:
      for row in records(raw / f"{part}_{split}.json"):
        paper = str(row["doc_id"])
        doc_id = f"arxiv/{paper}/v{row['revision_depth']}"
        before, after = row["before_revision"], row["after_revision"]
        plain = not MATH.search(before) and not MATH.search(after)

        if not ARXIV_ID.fullmatch(paper) or doc_id in seen or not plain:
          continue

        if has_joined_words(before, after):
          continue

        seen.add(doc_id)
        intents = [edit.get("major_intent") for edit in row["edit_actions"]]

        yield Edit(
          source="iterater",
          doc_id=doc_id,
          author=None,
          genre="abstract",
          before=clean(before),
          after=clean(after),
          note="",
          labels=tuple(intent for intent in intents if intent),
          licence=LICENCE,
          shippable=True,
          credit=f"https://arxiv.org/abs/{paper}",
        )
