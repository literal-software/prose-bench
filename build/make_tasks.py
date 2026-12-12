#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Build a task set from the source corpora.

    python -m build.make_tasks --set public --seed prose-bench-v0
    python -m build.make_tasks --set public --seed prose-bench-v0 --check

Each task has an ``input`` and a ``reference``. Both are written by
the same author. The system is only shown the input, and never shown
the reference. Outputs are scored against the reference.

Three files are written:

- ``data/tasks/<set>.jsonl``: the full set. Not in the repository.
- ``tasks/<set>/tasks.jsonl``: the tasks whose text can be
  redistributed.
- ``tasks/<set>/refs.jsonl``: one line for each of the other tasks,
  with its source documents and a sha256 hash of its content.

With ``--check``, nothing is written. The set is built again and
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
from pathlib import Path

from bench.common import Json, json_lines, summary_of
from build.sources import blogs, c50, gutenberg, raid, tech
from build.text import (
  Doc,
  cut,
  digest,
  mostly_prose,
  steady_sentences,
  take_words,
  units,
  word_count,
)

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
BUILT = ROOT / "data" / "tasks"
BRIEFS = Path(__file__).resolve().parent / "briefs.jsonl"

LOADERS: dict[str, Callable[[Path], Iterator[Doc]]] = {
  "c50": c50.load,
  "gutenberg": gutenberg.load,
  "blogs": blogs.load,
  "raid": raid.load,
  "tech": tech.load,
}

# The number of tasks from each source in a track of 40 tasks. Compose
# and Develop tasks need several pieces by one author, so they are only
# built from sources that name their authors.
AUTHORED_MIX = {"c50": 14, "gutenberg": 13, "blogs": 13}
DOCUMENT_MIX = {"raid": 20, "tech": 6, "c50": 4, "gutenberg": 5, "blogs": 5}
TRACK_SIZE = 40
DEFAULT_SIZE = 125
AUTHORED_SHARE = 0.8

SAMPLES_PER_AUTHOR = 3
SAMPLE_WORDS = 500
REFERENCE_WORDS = 450
REFERENCE_MIN_WORDS = 250
NOTES_SHARE = 0.5
PASSAGE_MIN_WORDS = 150
PASSAGE_MAX_WORDS = 300
PASSAGE_WORDS = 250
OPENING_WORDS = 200
CONTINUATION_WORDS = 250
MATCH = "The references agree with the new build."
MISMATCH = "The references do NOT agree with the new build."
OPERATIONS = ("tighten", "clarify", "expand")


def load_briefs() -> dict[str, str]:
  """The briefs from ``build.briefs``, keyed by the hash of each reference."""
  if not BRIEFS.exists():
    return {}

  briefs: dict[str, str] = {}

  for entry in json_lines(BRIEFS.read_text("utf-8")):
    briefs[entry["reference_sha256"]] = entry["brief"]

  return briefs


def usable(doc: Doc) -> bool:
  """Whether a document is prose that is long and clean enough for a task."""
  opening = take_words(doc.text, REFERENCE_WORDS)
  return (
    word_count(opening) >= REFERENCE_MIN_WORDS
    and mostly_prose(doc.text)
    and steady_sentences(doc.text)
  )


def authors_with_pieces(
  docs: list[Doc],
  count: int,
  rng: random.Random,
) -> dict[str, list[Doc]]:
  """
  Up to ``count`` authors in the order drawn, each with their usable pieces.

  Authors are shuffled first and then checked one at a time, so only
  as much of a large corpus is filtered as the set needs.
  """
  grouped: dict[str, list[Doc]] = defaultdict(list)

  for doc in sorted(docs, key=lambda doc: doc.doc_id):
    if doc.author is not None:
      grouped[doc.author].append(doc)

  names = sorted(grouped)
  rng.shuffle(names)
  found: dict[str, list[Doc]] = {}

  for name in names:
    if len(found) >= count:
      break

    pieces = [doc for doc in grouped[name] if usable(doc)]

    if len(pieces) > SAMPLES_PER_AUTHOR:
      found[name] = pieces

  return found


def spread(
  docs: list[Doc],
  count: int,
  rng: random.Random,
  without: set[str],
) -> list[Doc]:
  """
  A sample of usable documents drawn evenly across genres.

  Documents by an author in ``without`` are skipped, so no
  author is in both a Compose or Develop task and an Edit or Continue
  task.
  """
  by_genre: dict[str, list[Doc]] = defaultdict(list)

  for doc in sorted(docs, key=lambda doc: doc.doc_id):
    if doc.author not in without:
      by_genre[doc.genre].append(doc)

  for group in by_genre.values():
    rng.shuffle(group)

  picked: list[Doc] = []
  genres = sorted(by_genre)

  while len(picked) < count and any(by_genre.values()):
    for genre in genres:
      while by_genre[genre] and len(picked) < count:
        doc = by_genre[genre].pop()

        if usable(doc):
          picked.append(doc)
          break

  return picked


def piece_groups(
  authors: dict[str, list[Doc]],
  count: int,
  rng: random.Random,
) -> list[list[Doc]]:
  """
  Up to ``count`` groups of pieces, each by one author.

  A group has one piece for the reference and the sample pieces for the
  input. No piece is in two groups. The first group of every author is
  taken before the second group of any author, so the tasks are spread
  over as many authors as possible.
  """
  width = SAMPLES_PER_AUTHOR + 1
  chunks: list[list[list[Doc]]] = []

  for pieces in authors.values():
    shuffled = rng.sample(pieces, len(pieces))
    chunks.append([
      shuffled[start : start + width]
      for start in range(0, len(shuffled) - width + 1, width)
    ])

  groups: list[list[Doc]] = []
  depth = 0

  while len(groups) < count and any(len(own) > depth for own in chunks):
    for own in chunks:
      if len(own) > depth and len(groups) < count:
        groups.append(own[depth])

    depth += 1

  return groups


def authored_inputs(
  group: list[Doc],
  rng: random.Random,
) -> tuple[Doc, list[Doc]]:
  """One piece for the reference, and the sample pieces for the input."""
  chosen = rng.sample(group, SAMPLES_PER_AUTHOR + 1)
  return chosen[0], chosen[1:]


def notes_from(reference: str, rng: random.Random) -> list[str]:
  """
  Half of the reference's sentences, in their original order.

  They stand in for the author's notes.
  """
  every = [sentence for _, sentence in units(reference)]
  keep = max(3, round(len(every) * NOTES_SHARE))
  chosen = sorted(rng.sample(range(len(every)), min(keep, len(every))))
  return [every[index] for index in chosen]


def in_passage_range(text: str) -> bool:
  """Whether a text is the right length for an Edit passage."""
  return PASSAGE_MIN_WORDS <= word_count(text) <= PASSAGE_MAX_WORDS


def record(
  track: str,
  doc: Doc,
  docs: list[Doc],
  task_input: Json,
  reference: str,
) -> Json:
  """A task without its id. The id is assigned once the whole set is built."""
  return {
    "track": track,
    "source": doc.source,
    "genre": doc.genre,
    "author": doc.author,
    "licence": doc.licence,
    "shippable": doc.shippable,
    "documents": [item.doc_id for item in docs],
    "input": task_input,
    "reference": reference,
  }


def compose_task(
  group: list[Doc],
  rng: random.Random,
  briefs: dict[str, str],
) -> Json:
  """
  A Compose task.

  The task is to write a piece from a brief. The author's own piece is
  the reference.
  """
  held_out, samples = authored_inputs(group, rng)
  reference = take_words(held_out.text, REFERENCE_WORDS)
  task_input = {
    "samples": [take_words(doc.text, SAMPLE_WORDS) for doc in samples],
    "brief": briefs.get(digest(reference)),
    "target_words": word_count(reference),
  }
  return record(
    "compose", held_out, [held_out, *samples], task_input, reference
  )


def develop_task(group: list[Doc], rng: random.Random) -> Json:
  """
  A Develop task.

  The task is to write a full piece from half of its sentences. The
  author's own piece is the reference.
  """
  held_out, samples = authored_inputs(group, rng)
  reference = take_words(held_out.text, REFERENCE_WORDS)
  task_input = {
    "samples": [take_words(doc.text, SAMPLE_WORDS) for doc in samples],
    "notes": notes_from(reference, rng),
    "target_words": word_count(reference),
  }
  return record(
    "develop", held_out, [held_out, *samples], task_input, reference
  )


def edit_task(doc: Doc, operation: str) -> Json | None:
  """
  An Edit task.

  The task is to edit one passage. The passage that follows it is the
  reference.
  """
  pieces = units(doc.text)
  passage, after = cut(pieces, 0, PASSAGE_WORDS)
  reference, _ = cut(pieces, after, PASSAGE_WORDS)

  if not in_passage_range(passage) or not in_passage_range(reference):
    return None

  task_input = {"passage": passage, "operation": operation}
  return record("edit", doc, [doc], task_input, reference)


def continue_task(doc: Doc) -> Json | None:
  """
  A Continue task.

  The task is to continue a document from its opening. The text that
  followed is the reference.
  """
  pieces = units(doc.text)
  opening, after = cut(pieces, 0, OPENING_WORDS)
  reference, _ = cut(pieces, after, CONTINUATION_WORDS)
  long_enough = (
    word_count(opening) >= OPENING_WORDS // 2
    and word_count(reference) >= PASSAGE_MIN_WORDS
  )

  if not long_enough:
    return None

  task_input = {
    "opening": opening,
    "target_words": word_count(reference),
  }
  return record("continue", doc, [doc], task_input, reference)


def scaled(mix: dict[str, int], size: int) -> dict[str, int]:
  """The per-source mix, scaled from a 40-task track to another track size."""
  return {
    source: max(1, round(count * size / TRACK_SIZE))
    for source, count in mix.items()
  }


def build(seed: str, size: int, sources: list[str]) -> list[Json]:
  """Every task of a set, in a fixed order and with ids assigned."""
  briefs = load_briefs()
  tasks: list[Json] = []
  authored = scaled(AUTHORED_MIX, size)
  documents = scaled(DOCUMENT_MIX, size)

  for source in sources:
    docs = list(LOADERS[source](RAW / source))
    print(f"{source}: {len(docs):,} documents", file=sys.stderr)
    rng = random.Random(f"{seed}/{source}")

    used: set[str] = set()

    if source in authored:
      wanted_groups = authored[source] * 2
      named = len({doc.author for doc in docs if doc.author is not None})
      limit = min(wanted_groups, int(named * AUTHORED_SHARE))
      authors = authors_with_pieces(docs, limit, rng)
      used = set(authors)
      groups = piece_groups(authors, wanted_groups, rng)

      tasks.extend(compose_task(group, rng, briefs) for group in groups[0::2])
      tasks.extend(develop_task(group, rng) for group in groups[1::2])

    wanted = documents.get(source, 0)
    pool = spread(docs, wanted * 6, rng, used)
    edits = [
      task
      for index, doc in enumerate(pool[0::2])
      if (task := edit_task(doc, OPERATIONS[index % 3]))
    ]
    continues = [task for doc in pool[1::2] if (task := continue_task(doc))]
    tasks.extend(edits[:wanted])
    tasks.extend(continues[:wanted])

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
  parser.add_argument("--set", default="public")
  parser.add_argument("--seed", default="prose-bench-v0")
  parser.add_argument("--size", type=int, default=DEFAULT_SIZE)
  parser.add_argument("--sources", default=",".join(LOADERS))
  parser.add_argument("--check", action="store_true")
  args = parser.parse_args()

  tasks = build(args.seed, args.size, args.sources.split(","))
  shipped = [task for task in tasks if task["shippable"]]
  withheld = [reference_of(task) for task in tasks if not task["shippable"]]
  folder = ROOT / "tasks" / args.set

  if args.check:
    committed = (folder / "refs.jsonl").read_text("utf-8")
    same = committed == lines(withheld)
    print(MATCH if same else MISMATCH)
    return 0 if same else 1

  BUILT.mkdir(parents=True, exist_ok=True)
  folder.mkdir(parents=True, exist_ok=True)
  (BUILT / f"{args.set}.jsonl").write_text(lines(tasks), "utf-8")
  (folder / "tasks.jsonl").write_text(lines(shipped), "utf-8")
  (folder / "refs.jsonl").write_text(lines(withheld), "utf-8")

  pending = sum(
    task["track"] == "compose" and task["input"]["brief"] is None
    for task in tasks
  )
  print(
    f"{len(tasks)} tasks. {len(shipped)} have text, {len(withheld)} are "
    f"references, and {pending} do not have a brief."
  )
  return 0


if __name__ == "__main__":
  sys.exit(main())
