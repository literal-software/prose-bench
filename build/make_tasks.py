#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Build a task set from the source corpora.

    python -m build.make_tasks --set public --seed prose-bench-v0
    python -m build.make_tasks --set public --seed prose-bench-v0 --check
    python -m build.make_tasks --set private --seed "$(cat data/private.seed)"

Each task has an ``input`` and a ``reference``. Both are written by
the same author. The system is only shown the input, and never shown
the reference. Outputs are scored against the reference.

Three files are written for the public set:

- ``data/tasks/public.jsonl``: the full set. Not in the repository.
- ``tasks/public/tasks.jsonl``: the tasks whose text can be
  redistributed.
- ``tasks/public/refs.jsonl``: one line for each of the other tasks,
  with its source documents and a sha256 hash of its content.

For any other set, only ``data/tasks/<set>.jsonl`` is written. That
directory is not in the repository.

With ``--check``, nothing is written. The public set is built again and
compared with ``refs.jsonl``.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import argparse
import json
import random
import sys
from collections import defaultdict
from collections.abc import Callable, Iterator
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from pathlib import Path

from bench.common import Json, json_lines, summary_of
from build.picks import (
  authors_with_pieces,
  longform_groups,
  one_per_author,
  pick_edits,
  piece_groups,
  spread,
)
from build.sources import (
  blogs,
  c50,
  globalvoices,
  gutenberg,
  iterater,
  loc,
  own,
  peps,
  persuade,
  plos,
  raid,
  stackexchange,
  tech,
)
from build.text import Doc, Edit, digest
from build.tracks import (
  compose_task,
  continue_task,
  develop_task,
  edit_task,
  longform_task,
)

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
BUILT = ROOT / "data" / "tasks"
BRIEFS = Path(__file__).resolve().parent / "briefs.jsonl"
PUBLIC = "public"

LOADERS: dict[str, Callable[[Path], Iterator[Doc]]] = {
  "c50": c50.load,
  "gutenberg": gutenberg.load,
  "blogs": blogs.load,
  "raid": raid.load,
  "tech": tech.load,
  "globalvoices": globalvoices.load,
  "stackexchange": stackexchange.load,
  "plos": plos.load,
  "peps": peps.load,
  "persuade": persuade.load,
  "loc": loc.load,
  "own": own.load,
}
EDIT_LOADERS: dict[str, Callable[[Path], Iterator[Edit]]] = {
  "iterater": iterater.load_edits,
  "stackexchange": stackexchange.load_edits,
}
PRIVATE_SOURCES = ("loc", "own")
PUBLIC_SOURCES = tuple(
  source
  for source in dict.fromkeys([*LOADERS, *EDIT_LOADERS])
  if source not in PRIVATE_SOURCES
)

# The sources of the first public set. Their documents are drawn in the
# same order as before, so that their tasks and ids do not change when a
# source or a track is added.
FIRST_SOURCES = {"c50", "gutenberg", "blogs", "raid", "tech"}

# The number of tasks from each source for a track size of 40. Compose,
# Develop and Longform tasks need several pieces by one author, so they
# are only built from sources that name their authors.
AUTHORED_MIX = {
  "c50": 14,
  "gutenberg": 13,
  "blogs": 13,
  "globalvoices": 13,
  "stackexchange": 13,
  "plos": 2,
  "peps": 2,
  "loc": 6,
  "own": 6,
}
DOCUMENT_MIX = {
  "raid": 20,
  "tech": 6,
  "c50": 4,
  "gutenberg": 5,
  "blogs": 5,
  "persuade": 10,
  "globalvoices": 4,
  "stackexchange": 4,
  "plos": 5,
  "peps": 2,
  "loc": 3,
  "own": 3,
}
LONGFORM_MIX = {
  "globalvoices": 4,
  "stackexchange": 5,
  "plos": 2,
  "peps": 2,
  "loc": 1,
  "own": 1,
}
# The number of tasks for each operation.
EDIT_MIX = {"stackexchange": 9, "iterater": 4}
OPERATIONS = ("tighten", "clarify", "expand")

TRACK_SIZE = 40
DEFAULT_SIZE = 125
AUTHORED_SHARE = 0.8
# The most Compose and Develop tasks for one author of a new public source.
AUTHOR_TASKS_MAX = 3
MATCH = "The references agree with the new build."
MISMATCH = "The references do NOT agree with the new build."


def briefs_path(name: str) -> Path:
  """
  The file with the briefs of a set.

  A brief describes its reference, so the briefs of a set that is not
  public are not in the repository.
  """
  return BRIEFS if name == PUBLIC else BUILT / f"{name}-briefs.jsonl"


def load_briefs(name: str) -> dict[str, str]:
  """The briefs from ``build.briefs``, keyed by the hash of each reference."""
  path = briefs_path(name)

  if not path.exists():
    return {}

  briefs: dict[str, str] = {}

  for entry in json_lines(path.read_text("utf-8")):
    briefs[entry["reference_sha256"]] = entry["brief"]

  return briefs


def scaled(mix: dict[str, int], source: str, size: int) -> int:
  """The number of tasks from a source, scaled from a track size of 40."""
  if source not in mix:
    return 0

  return max(1, round(mix[source] * size / TRACK_SIZE))


def documents_of(tasks: list[Json]) -> set[str]:
  """The ids of the documents that the tasks use."""
  return {doc_id for task in tasks for doc_id in task["documents"]}


def longform_tasks(
  source: str,
  docs: list[Doc],
  count: int,
  seed: str,
) -> list[Json]:
  """The Longform tasks from a source, with a random generator of their own."""
  rng = random.Random(f"{seed}/{source}/longform")
  groups = longform_groups(docs, count, rng)
  return [longform_task(group, rng) for group in groups]


def first_tasks(
  source: str,
  docs: list[Doc],
  size: int,
  seed: str,
  briefs: dict[str, str],
) -> list[Json]:
  """
  The tasks from a source of the first public set.

  Half of ``pool`` was used for the Edit tasks of that set. The half is
  still drawn and left out, so that the Continue tasks do not change.
  """
  tasks: list[Json] = []
  rng = random.Random(f"{seed}/{source}")
  used: set[str] = set()
  wanted = scaled(AUTHORED_MIX, source, size) * 2

  if wanted:
    named = len({doc.author for doc in docs if doc.author is not None})
    limit = min(wanted, int(named * AUTHORED_SHARE))
    authors = authors_with_pieces(docs, limit, rng)
    used = set(authors)
    groups = piece_groups(authors, wanted, rng)

    tasks.extend(compose_task(group, rng, briefs) for group in groups[0::2])
    tasks.extend(develop_task(group, rng) for group in groups[1::2])

  count = scaled(DOCUMENT_MIX, source, size)
  pool = spread(docs, count * 6, rng, used)
  continues = [task for doc in pool[1::2] if (task := continue_task(doc))]
  tasks.extend(continues[:count])

  return tasks


def later_tasks(
  source: str,
  docs: list[Doc],
  edits: Iterator[Edit],
  size: int,
  seed: str,
  briefs: dict[str, str],
) -> list[Json]:
  """
  The tasks from a source that was added after the first public set.

  Long pieces are rare, so the Longform tasks are made first.
  """
  rng = random.Random(f"{seed}/{source}")
  count = scaled(LONGFORM_MIX, source, size)
  tasks = longform_tasks(source, docs, count, seed)
  used = {task["author"] for task in tasks}
  taken = documents_of(tasks)

  wanted = scaled(AUTHORED_MIX, source, size) * 2

  if wanted:
    left = [doc for doc in docs if doc.doc_id not in taken]
    named = len({doc.author for doc in docs if doc.author is not None})
    limit = min(wanted, int(named * AUTHORED_SHARE))
    # The authors of the Longform tasks are used again before new ones,
    # so that authors are left for the Edit and Continue tasks.
    known = [doc for doc in left if doc.author in used]
    others = [doc for doc in left if doc.author not in used]
    authors = authors_with_pieces(known, limit, rng)
    authors |= authors_with_pieces(others, limit - len(used), rng)
    used |= set(authors)
    most = None if source in PRIVATE_SOURCES else AUTHOR_TASKS_MAX
    groups = piece_groups(authors, wanted, rng, most)
    rng.shuffle(groups)

    tasks.extend(compose_task(group, rng, briefs) for group in groups[0::2])
    tasks.extend(develop_task(group, rng) for group in groups[1::2])

  each = scaled(EDIT_MIX, source, size)
  counts: dict[str, int] = dict.fromkeys(OPERATIONS, each)
  picked = pick_edits(edits, counts, rng, used) if each else []
  tasks.extend(edit_task(edit, operation) for operation, edit in picked)
  used |= {edit.author for _, edit in picked if edit.author is not None}

  count = scaled(DOCUMENT_MIX, source, size)
  # The private set has too few authors for one document from each.
  private = source in PRIVATE_SOURCES
  spare = docs if private else one_per_author(docs, rng)
  pool = spread(spare, count * 3, rng, used)
  continues = [task for doc in pool if (task := continue_task(doc))]
  return tasks + continues[:count]


def tasks_from(
  source: str,
  size: int,
  seed: str,
  briefs: dict[str, str],
) -> list[Json]:
  """The tasks from one source."""
  folder = RAW / source
  docs = list(LOADERS[source](folder)) if source in LOADERS else []
  print(f"{source}: {len(docs):,} documents", file=sys.stderr)

  if source in FIRST_SOURCES:
    return first_tasks(source, docs, size, seed, briefs)

  edits = EDIT_LOADERS[source](folder) if source in EDIT_LOADERS else iter(())
  return later_tasks(source, docs, edits, size, seed, briefs)


def build(name: str, seed: str, size: int, sources: list[str]) -> list[Json]:
  """Every task of a set, in a fixed order and with ids assigned."""
  briefs = load_briefs(name)

  with ProcessPoolExecutor() as pool:
    groups = list(
      pool.map(
        tasks_from,
        sources,
        repeat(size),
        repeat(seed),
        repeat(briefs),
      )
    )

  tasks = [task for group in groups for task in group]
  counters: dict[tuple[str, str], int] = defaultdict(int)

  for task in tasks:
    key = (task["track"], task["source"])
    counters[key] += 1
    task["id"] = f"{task['track']}-{task['source']}-{counters[key]:03d}"

  return sorted(tasks, key=lambda task: task["id"])


def content_hash(task: Json) -> str:
  """The sha256 of a task's input and reference together."""
  content = {"input": task["input"], "reference": task["reference"]}
  return digest(json.dumps(content, sort_keys=True, ensure_ascii=False))


def reference_of(task: Json) -> Json:
  """
  The record committed in place of a task.

  It is used when the task's text cannot be redistributed.
  """
  return {
    "id": task["id"],
    "track": task["track"],
    "source": task["source"],
    "genre": task["genre"],
    "licence": task["licence"],
    "documents": task["documents"],
    "sha256": content_hash(task),
  }


def lines(records: list[Json]) -> str:
  """The records as JSON lines, with sorted keys."""
  return "".join(
    json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n"
    for item in records
  )


def main() -> int:
  """Runs the command."""
  parser = argparse.ArgumentParser(description=summary_of(__doc__))
  parser.add_argument("--set", default=PUBLIC)
  parser.add_argument("--seed", default="prose-bench-v0")
  parser.add_argument("--size", type=int, default=DEFAULT_SIZE)
  parser.add_argument("--sources")
  parser.add_argument("--check", action="store_true")
  args = parser.parse_args()

  public = args.set == PUBLIC
  default = PUBLIC_SOURCES if public else PRIVATE_SOURCES
  sources = args.sources.split(",") if args.sources else list(default)

  if public and set(sources) & set(PRIVATE_SOURCES):
    parser.error("The public set cannot use a source of the private set.")

  if args.check and not public:
    parser.error("--check is only for the public set.")

  tasks = build(args.set, args.seed, args.size, sources)
  shipped = [task for task in tasks if task["shippable"]]
  withheld = [reference_of(task) for task in tasks if not task["shippable"]]
  folder = ROOT / "tasks" / PUBLIC

  if args.check:
    committed = (folder / "refs.jsonl").read_text("utf-8")
    same = committed == lines(withheld)
    print(MATCH if same else MISMATCH)
    return 0 if same else 1

  BUILT.mkdir(parents=True, exist_ok=True)
  (BUILT / f"{args.set}.jsonl").write_text(lines(tasks), "utf-8")

  if public:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "tasks.jsonl").write_text(lines(shipped), "utf-8")
    (folder / "refs.jsonl").write_text(lines(withheld), "utf-8")

  pending = sum(
    task["track"] == "compose" and task["input"]["brief"] is None
    for task in tasks
  )
  print(
    f"{len(tasks)} tasks. {len(shipped)} have text that can be "
    f"redistributed, and {pending} do not have a brief."
  )
  return 0


if __name__ == "__main__":
  sys.exit(main())
