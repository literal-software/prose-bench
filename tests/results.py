#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""Results and tasks for the tests of the reports."""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

from bench.common import Json


def result(
  number: int,
  track: str = "compose",
  *,
  share: float | None = 0.0,
  second: float | None = None,
  new: float = 1.0,
  mark: int = 5,
  author: str | None = None,
) -> Json:
  """One result. A share of ``None`` gives a result without a score."""
  found: Json = {
    "id": f"{track}-{number:03d}",
    "sha256": f"hash-{track}-{number}",
    "track": track,
    "source": "fake",
    "genre": "essay",
    "author": author,
    "new_share": new,
    "detector": {"status": "skipped", "reason": "no key"},
    "fidelity": {"score": mark, "passes": mark >= 4},
    "discrimination": {"fooled": False},
  }

  if share is not None:
    found["detector"] = {"status": "done", "fraction_ai": share}

  if second is not None:
    found["second_detector"] = {"status": "done", "fraction_ai": second}

  return found


def task(
  number: int,
  track: str = "compose",
  *,
  source: str = "one",
  genre: str = "essay",
  operation: str | None = None,
) -> Json:
  """One task with a short input."""
  shown: Json = {"operation": operation} if operation else {}

  return {
    "id": f"{track}-{source}-{number:03d}",
    "track": track,
    "source": source,
    "genre": genre,
    "author": None,
    "input": {"brief": "Write.", "samples": [], "target_words": 9, **shown},
    "reference": f"Reference {number}.",
  }
