#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
The new-text share of an output.

The new-text share is the fraction of an output's words that are not
copied. Text copied from the author is classified as human by the
detector, and this value makes the copying visible.

Each output is compared with the author's text in the task input. A
word counts as copied if it is part of a run of ``RUN`` or more words
that also appears, in the same order, in that text.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import re

from bench.common import Json

WORD = re.compile(r"[a-z0-9]+(?:['’][a-z]+)?")
RUN = 4


def tokens(text: str) -> list[str]:
  """The words of a text, in lower case."""
  return WORD.findall(text.lower())


def new_share(output: str, given: list[str]) -> float:
  """The share of the output's words not copied from the given text."""
  out = tokens(output)

  # A very short output cannot have a copied run.
  if len(out) < RUN:
    return 1.0

  # Collect every run of words in the given text.
  known: set[tuple[str, ...]] = set()

  for text in given:
    source = tokens(text)

    for index in range(len(source) - RUN + 1):
      known.add(tuple(source[index : index + RUN]))

  # Mark each word of the output that is in one of those runs.
  carried = [False] * len(out)

  for index in range(len(out) - RUN + 1):
    if tuple(out[index : index + RUN]) in known:
      for offset in range(RUN):
        carried[index + offset] = True

  return 1 - sum(carried) / len(out)


def given_text(task: Json) -> list[str]:
  """The author's text that a task shows to the system."""
  shown = task["input"]

  # Samples and notes are lists. The other fields are one text each.
  texts = list(shown.get("samples", []))
  texts.extend(shown.get("notes", []))

  texts.extend(
    shown[field] for field in ("passage", "opening") if field in shown
  )

  return texts
