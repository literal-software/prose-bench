#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Write the brief for each Compose task that does not have one.

    python -m build.briefs --set public --max-usd 1

A Compose task asks for a piece on the same subject as its reference.
The brief must describe the content of the reference without using its
words. Each brief is written once, by a small model, from the
reference. The briefs of the public set are saved in
``build/briefs.jsonl``, and the briefs of any other set in
``data/tasks/<set>-briefs.jsonl``. They are keyed by the hash of the
reference, and are read by ``build.make_tasks`` on the next build.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import argparse
import json
import sys
from collections.abc import Iterator
from pathlib import Path

from bench.api import Spend, message
from bench.common import Json, json_lines, summary_of
from build.make_tasks import BUILT, briefs_path, load_briefs
from build.text import digest

MODEL = "claude-haiku-5-5"

ASK = (
  "Below is a piece of {genre} writing. Write the assignment an editor "
  "could have given its author before it existed: one sentence naming "
  "the subject and the angle, then three to six short plain notes of "
  "the facts or points the piece has to cover, one per line, each "
  "starting with a hyphen. Use your own flat wording: never more than "
  "three words in a row from the piece, no praise, nothing about its "
  "style. Return only the assignment.\n\n<piece>\n{text}\n</piece>"
)


def tasks_without_brief(name: str) -> Iterator[Json]:
  """The Compose tasks of a set that need a brief, one for each reference."""
  known = set(load_briefs(name))
  built = Path(BUILT / f"{name}.jsonl").read_text("utf-8")

  for task in json_lines(built):
    sha = digest(task["reference"])

    if task["track"] == "compose" and sha not in known:
      known.add(sha)
      yield task


def write_brief(task: Json, spend: Spend) -> Json:
  """Asks the model for the brief of a task, keyed by its reference."""
  brief = message(
    MODEL,
    ASK.format(genre=task["genre"], text=task["reference"]),
    spend,
  )
  return {"reference_sha256": digest(task["reference"]), "brief": brief}


def main() -> int:
  """Runs the command."""
  parser = argparse.ArgumentParser(description=summary_of(__doc__))
  parser.add_argument("--set", default="public")
  parser.add_argument("--max-usd", type=float, default=1.0)
  args = parser.parse_args()

  pending = list(tasks_without_brief(args.set))
  spend = Spend(cap_usd=args.max_usd)
  written = 0

  # Save each brief when it arrives, so that a stopped run keeps the
  # briefs that it paid for.
  with briefs_path(args.set).open("a", encoding="utf-8") as out:
    for task in pending:
      entry = write_brief(task, spend)
      out.write(json.dumps(entry, ensure_ascii=False) + "\n")
      out.flush()
      written += 1

  print(f"Wrote {written} briefs. The cost was ${spend.usd:.3f}.")
  return 0


if __name__ == "__main__":
  sys.exit(main())
