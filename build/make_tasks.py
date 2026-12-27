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

# The sources of the first public set. Their documents are always drawn
# in the same order, so that their tasks and ids do not change.
FIRST_SOURCES = {"c50", "gutenberg", "blogs", "raid", "tech"}

# The number of tasks from each source for a track size of 40. Only a
# source that names its authors has Compose, Develop or Longform tasks.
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

  # A new set has no file until its briefs are written.
  if not path.exists():
    return {}

  # When a reference has two briefs, the last one is used.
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


def author_limit(docs: list[Doc], wanted: int) -> int:
  """The most authors of a source that Compose and Develop tasks can use."""
  named = len({doc.author for doc in docs if doc.author is not None})
  return min(wanted, int(named * AUTHORED_SHARE))


def authored_tasks(
  groups: list[list[Doc]],
  rng: random.Random,
  briefs: dict[str, str],
) -> list[Json]:
  """Compose tasks from the even groups, and Develop tasks from the odd."""
  composes = [compose_task(group, rng, briefs) for group in groups[0::2]]
  develops = [develop_task(group, rng) for group in groups[1::2]]
  return composes + develops


def continue_tasks(pool: list[Doc], count: int) -> list[Json]:
  """Up to ``count`` Continue tasks, from the first documents that fit."""
  tasks = [task for doc in pool if (task := continue_task(doc))]
  return tasks[:count]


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
  rng = random.Random(f"{seed}/{source}")
  tasks: list[Json] = []
  used: set[str] = set()

  # Make the Compose and Develop tasks, if the source names its authors.
  wanted = scaled(AUTHORED_MIX, source, size) * 2

  if wanted:
    limit = author_limit(docs, wanted)
    authors = authors_with_pieces(docs, limit, rng)
    used = set(authors)
    groups = piece_groups(authors, wanted, rng)
    tasks.extend(authored_tasks(groups, rng, briefs))

  # Make the Continue tasks from authors that have no other task.
  count = scaled(DOCUMENT_MIX, source, size)
  pool = spread(docs, count * 6, rng, used)
  return tasks + continue_tasks(pool[1::2], count)


def later_authored_tasks(
  source: str,
  docs: list[Doc],
  longform: list[Json],
  wanted: int,
  rng: random.Random,
  briefs: dict[str, str],
) -> tuple[list[Json], set[str]]:
  """
  The Compose and Develop tasks from a later source, and their authors.

  The authors of the Longform tasks are used again before new ones, so
  that authors are left for the Edit and Continue tasks.
  """
  # Leave out the documents that a Longform task has.
  used = {task["author"] for task in longform}
  taken = documents_of(longform)
  left = [doc for doc in docs if doc.doc_id not in taken]

  # Draw the authors of the Longform tasks first, then new authors.
  limit = author_limit(docs, wanted)
  known = [doc for doc in left if doc.author in used]
  others = [doc for doc in left if doc.author not in used]
  authors = authors_with_pieces(known, limit, rng)
  authors |= authors_with_pieces(others, limit - len(used), rng)

  # Shuffle the groups, so that both tracks get a mix of authors.
  most = None if source in PRIVATE_SOURCES else AUTHOR_TASKS_MAX
  groups = piece_groups(authors, wanted, rng, most)
  rng.shuffle(groups)
  return authored_tasks(groups, rng, briefs), set(authors)


def edit_tasks(
  edits: Iterator[Edit],
  each: int,
  rng: random.Random,
  used: set[str],
) -> tuple[list[Json], set[str]]:
  """The Edit tasks, ``each`` for every operation, and their authors."""
  # Do not read the revisions of a source that has no Edit tasks.
  if not each:
    return [], set()

  # Pick revisions by authors that have no other task.
  counts: dict[str, int] = dict.fromkeys(OPERATIONS, each)
  picked = pick_edits(edits, counts, rng, used)

  tasks = [edit_task(edit, operation) for operation, edit in picked]
  authors = {edit.author for _, edit in picked if edit.author is not None}
  return tasks, authors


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
  used: set[str] = {task["author"] for task in tasks}

  # Make the Compose and Develop tasks, if the source names its authors.
  wanted = scaled(AUTHORED_MIX, source, size) * 2

  if wanted:
    authored, authors = later_authored_tasks(
      source, docs, tasks, wanted, rng, briefs
    )
    tasks.extend(authored)
    used |= authors

  # Make the Edit tasks from the revisions of other authors.
  each = scaled(EDIT_MIX, source, size)
  edited, authors = edit_tasks(edits, each, rng, used)
  tasks.extend(edited)
  used |= authors

  # Make the Continue tasks, with one document from each author. The
  # private set has too few authors for this limit.
  count = scaled(DOCUMENT_MIX, source, size)
  private = source in PRIVATE_SOURCES
  spare = docs if private else one_per_author(docs, rng)
  pool = spread(spare, count * 3, rng, used)
  return tasks + continue_tasks(pool, count)


def tasks_from(
  source: str,
  size: int,
  seed: str,
  briefs: dict[str, str],
) -> list[Json]:
  """The tasks from one source."""
  # Read the documents. A source can also have only revisions.
  folder = RAW / source
  docs = list(LOADERS[source](folder)) if source in LOADERS else []
  print(f"{source}: {len(docs):,} documents", file=sys.stderr)

  # The first sources keep the steps that made their tasks.
  if source in FIRST_SOURCES:
    return first_tasks(source, docs, size, seed, briefs)

  edits = EDIT_LOADERS[source](folder) if source in EDIT_LOADERS else iter(())
  return later_tasks(source, docs, edits, size, seed, briefs)


def assign_ids(tasks: list[Json]) -> None:
  """Numbers the tasks of each track and source, in their order."""
  counters: dict[tuple[str, str], int] = defaultdict(int)

  for task in tasks:
    key = (task["track"], task["source"])
    counters[key] += 1
    task["id"] = f"{task['track']}-{task['source']}-{counters[key]:03d}"


def build(name: str, seed: str, size: int, sources: list[str]) -> list[Json]:
  """Every task of a set, in a fixed order and with ids assigned."""
  briefs = load_briefs(name)

  # Build each source in its own process. The order of the results is
  # the order of ``sources``.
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
  assign_ids(tasks)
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


def parser_of() -> argparse.ArgumentParser:
  """The options of the command."""
  parser = argparse.ArgumentParser(description=summary_of(__doc__))
  parser.add_argument("--set", default=PUBLIC)
  parser.add_argument("--seed", default="prose-bench-v0")
  parser.add_argument("--size", type=int, default=DEFAULT_SIZE)
  parser.add_argument("--sources")
  parser.add_argument("--check", action="store_true")
  return parser


def check(withheld: list[Json], folder: Path) -> int:
  """Compares the committed references with a new build."""
  committed = (folder / "refs.jsonl").read_text("utf-8")
  same = committed == lines(withheld)
  print(MATCH if same else MISMATCH)
  return 0 if same else 1


def print_summary(tasks: list[Json], shipped: list[Json]) -> None:
  """Prints the size of a set and the number of briefs that it needs."""
  pending = sum(
    task["track"] == "compose" and task["input"]["brief"] is None
    for task in tasks
  )
  print(
    f"{len(tasks)} tasks. {len(shipped)} have text that can be "
    f"redistributed, and {pending} do not have a brief."
  )


def main() -> int:
  """Runs the command."""
  parser = parser_of()
  args = parser.parse_args()

  # Use the sources of the set, unless the command names others.
  public = args.set == PUBLIC
  default = PUBLIC_SOURCES if public else PRIVATE_SOURCES
  sources = args.sources.split(",") if args.sources else list(default)

  # Refuse options that would mix the private and the public set.
  if public and set(sources) & set(PRIVATE_SOURCES):
    parser.error("The public set cannot use a source of the private set.")

  if args.check and not public:
    parser.error("--check is only for the public set.")

  # Build the set, and separate the text that cannot be redistributed.
  tasks = build(args.set, args.seed, args.size, sources)
  shipped = [task for task in tasks if task["shippable"]]
  withheld = [reference_of(task) for task in tasks if not task["shippable"]]
  folder = ROOT / "tasks" / PUBLIC

  if args.check:
    return check(withheld, folder)

  # Write the full set below ``data/``, which git ignores.
  BUILT.mkdir(parents=True, exist_ok=True)
  (BUILT / f"{args.set}.jsonl").write_text(lines(tasks), "utf-8")

  # Write only the public set to the repository.
  if public:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "tasks.jsonl").write_text(lines(shipped), "utf-8")
    (folder / "refs.jsonl").write_text(lines(withheld), "utf-8")

  print_summary(tasks, shipped)
  return 0


if __name__ == "__main__":
  sys.exit(main())
