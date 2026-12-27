#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
The control scores, kept so that no run pays for them again.

The control is the human reference, scored in the same way as the
output of a system. Its score is the reference point for each system,
because a perfect score is not possible on every track. For example,
half of a Develop reference is given to the system as notes.

A run with ``--system human`` scores the references that have no
stored values and writes them to ``bench/control/<set>.jsonl``. Other
runs only read this file. It has no text from the tasks, so it can be
committed and the values shared.

Each entry is keyed by the hash of the task's content and by the
version of the judge. After a change to a task or to the judge, the
old entry is not used.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import json
from pathlib import Path

from bench.common import Json, json_lines
from bench.paths import ROOT
from bench.report import is_scored
from bench.score import judge

FOLDER = ROOT / "bench" / "control"

Control = dict[str, Json]


def path_of(name: str) -> Path:
  """The file with the control values of a task set."""
  return FOLDER / f"{name}.jsonl"


def entries(path: Path) -> list[Json]:
  """Every stored entry, including those of an earlier judge."""
  return json_lines(path.read_text("utf-8")) if path.exists() else []


def load(name: str) -> Control:
  """The entries of the current judge, by the content hash of the task."""
  version = judge.version()

  return {
    entry["sha256"]: entry
    for entry in entries(path_of(name))
    if entry["judge"] == version
  }


def entry_of(result: Json) -> Json:
  """The values of one control result, without the text."""
  found = result["detector"]
  faith = result["fidelity"]
  entry: Json = {
    "id": result["id"],
    "sha256": result["sha256"],
    "judge": judge.version(),
    "new_share": round(result["new_share"], 6),
    "detector": {
      "status": found["status"],
      "fraction_ai": round(found["fraction_ai"], 6),
      "version": found.get("version", ""),
    },
    "fidelity": {"score": faith["score"], "passes": faith["passes"]},
  }

  if "discrimination" in result:
    entry["discrimination"] = {"fooled": result["discrimination"]["fooled"]}

  return entry


def save(name: str, results: list[Json]) -> int:
  """
  Adds the completely scored results to the stored values.

  Returns the number of entries that were added.
  """
  kept = {
    (entry["sha256"], entry["judge"]): entry for entry in entries(path_of(name))
  }
  before = len(kept)

  for result in results:
    if is_scored(result):
      entry = entry_of(result)
      kept.setdefault((entry["sha256"], entry["judge"]), entry)

  if len(kept) == before:
    return 0

  ordered = sorted(
    kept.values(),
    key=lambda entry: (entry["id"], entry["judge"], entry["sha256"]),
  )
  path = path_of(name)
  path.parent.mkdir(parents=True, exist_ok=True)
  path.write_text(
    "".join(json.dumps(entry, sort_keys=True) + "\n" for entry in ordered),
    "utf-8",
  )

  return len(kept) - before
