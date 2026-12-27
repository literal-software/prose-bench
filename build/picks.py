#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""Choose the documents and the revisions for the tasks of a set."""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import random
from collections import defaultdict
from collections.abc import Iterable
from typing import Optional

from build.revisions import operation_of
from build.text import (
  Doc,
  Edit,
  mostly_prose,
  steady_sentences,
  take_words,
  word_count,
)
from build.tracks import REFERENCE_WORDS, SAMPLES_PER_AUTHOR, is_long

REFERENCE_MIN_WORDS = 250


def usable(doc: Doc) -> bool:
  """Whether a document is prose that is long and clean enough for a task."""
  opening = take_words(doc.text, REFERENCE_WORDS)
  return (
    word_count(opening) >= REFERENCE_MIN_WORDS
    and mostly_prose(doc.text)
    and steady_sentences(doc.text)
  )


def shuffled_authors(
  docs: list[Doc],
  rng: random.Random,
) -> list[tuple[str, list[Doc]]]:
  """Each named author with their documents, in a random order."""
  # Group by author in the order of the ids, so that a seed always
  # gives the same result.
  grouped: dict[str, list[Doc]] = defaultdict(list)

  for doc in sorted(docs, key=lambda doc: doc.doc_id):
    if doc.author is not None:
      grouped[doc.author].append(doc)

  names = sorted(grouped)
  rng.shuffle(names)
  return [(name, grouped[name]) for name in names]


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
  found: dict[str, list[Doc]] = {}

  for name, written in shuffled_authors(docs, rng):
    if len(found) >= count:
      break

    # Keep an author who has a reference and enough samples.
    pieces = [doc for doc in written if usable(doc)]

    if len(pieces) > SAMPLES_PER_AUTHOR:
      found[name] = pieces

  return found


def genre_pools(
  docs: list[Doc],
  rng: random.Random,
  without: set[str],
) -> dict[str, list[Doc]]:
  """The documents of each genre in a random order, without some authors."""
  pools: dict[str, list[Doc]] = defaultdict(list)

  for doc in sorted(docs, key=lambda doc: doc.doc_id):
    if doc.author not in without:
      pools[doc.genre].append(doc)

  for pool in pools.values():
    rng.shuffle(pool)

  return pools


def next_usable(pool: list[Doc]) -> Optional[Doc]:
  """Removes documents from a pool until one of them is usable."""
  while pool:
    doc = pool.pop()

    if usable(doc):
      return doc

  return None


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
  pools = genre_pools(docs, rng, without)
  genres = sorted(pools)
  picked: list[Doc] = []

  # Take one document from each genre in turn, until the sample is full
  # or the pools are empty.
  while len(picked) < count and any(pools.values()):
    for genre in genres:
      if len(picked) >= count:
        break

      doc = next_usable(pools[genre])

      if doc is not None:
        picked.append(doc)

  return picked


def groups_in_rounds(
  chunks: list[list[list[Doc]]],
  count: int,
) -> list[list[Doc]]:
  """Up to ``count`` groups: the first of every author, then the second."""
  groups: list[list[Doc]] = []
  depth = 0

  while len(groups) < count and any(len(own) > depth for own in chunks):
    for own in chunks:
      if len(own) > depth and len(groups) < count:
        groups.append(own[depth])

    depth += 1

  return groups


def piece_groups(
  authors: dict[str, list[Doc]],
  count: int,
  rng: random.Random,
  most: Optional[int] = None,
) -> list[list[Doc]]:
  """
  Up to ``count`` groups of pieces, each by one author.

  A group has one piece for the reference and the sample pieces for the
  input. No piece is in two groups. The first group of every author is
  taken before the second group of any author, so the tasks are spread
  over as many authors as possible. An author has at most ``most``
  groups.
  """
  width = SAMPLES_PER_AUTHOR + 1
  chunks: list[list[list[Doc]]] = []

  # Cut the shuffled pieces of each author into full groups.
  for pieces in authors.values():
    shuffled = rng.sample(pieces, len(pieces))
    starts = range(0, len(shuffled) - width + 1, width)
    own = [shuffled[start : start + width] for start in starts]
    chunks.append(own[:most])

  return groups_in_rounds(chunks, count)


def one_per_author(docs: list[Doc], rng: random.Random) -> list[Doc]:
  """One document by each author, and each document that has no author."""
  shuffled = rng.sample(docs, len(docs))
  first: dict[str, Doc] = {}

  # A document with no author is keyed by its own id, so it is kept.
  for doc in shuffled:
    first.setdefault(doc.author or doc.doc_id, doc)

  return list(first.values())


def samples_beside(
  held_out: Doc,
  pieces: list[Doc],
  rng: random.Random,
) -> list[Doc]:
  """
  The sample pieces for a Longform task.

  Short samples are preferred, so that long pieces are left for other
  tasks.
  """
  others = [doc for doc in pieces if doc is not held_out]
  others.sort(key=lambda doc: (is_long(doc), doc.doc_id))

  # Use long pieces only when there are too few short ones.
  short = [doc for doc in others if not is_long(doc)]
  pool = short if len(short) >= SAMPLES_PER_AUTHOR else others
  return rng.sample(pool, SAMPLES_PER_AUTHOR)


def longform_groups(
  docs: list[Doc],
  count: int,
  rng: random.Random,
) -> list[list[Doc]]:
  """
  Up to ``count`` groups of pieces, each by a different author.

  The first piece of a group is long enough for the reference of a
  Longform task. The others are the sample pieces for the input.
  """
  groups: list[list[Doc]] = []

  for _, written in shuffled_authors(docs, rng):
    if len(groups) >= count:
      break

    # Skip an author with no long piece or with too few samples.
    pieces = [doc for doc in written if usable(doc)]
    long_pieces = [doc for doc in pieces if is_long(doc)]

    if not long_pieces or len(pieces) <= SAMPLES_PER_AUTHOR:
      continue

    held_out = rng.choice(long_pieces)
    groups.append([held_out, *samples_beside(held_out, pieces, rng)])

  return groups


def edits_by_operation(
  edits: Iterable[Edit],
  operations: Iterable[str],
  without: set[str],
) -> dict[str, list[Edit]]:
  """The revisions that do each operation, without some authors."""
  found: dict[str, list[Edit]] = {operation: [] for operation in operations}

  for edit in edits:
    if edit.author in without:
      continue

    operation = operation_of(edit)

    if operation in found:
      found[operation].append(edit)

  return found


def take_edits(pool: list[Edit], wanted: int, seen: set[str]) -> list[Edit]:
  """
  The first revisions of a pool that have different owners.

  An owner is an author, or a paper when the source has no author data.
  The owners are added to ``seen``.
  """
  taken: list[Edit] = []

  for edit in pool:
    if len(taken) == wanted:
      break

    owner = edit.author or edit.doc_id.rsplit("/", 1)[0]

    if owner not in seen:
      seen.add(owner)
      taken.append(edit)

  return taken


def pick_edits(
  edits: Iterable[Edit],
  counts: dict[str, int],
  rng: random.Random,
  without: set[str],
) -> list[tuple[str, Edit]]:
  """
  Revisions for the Edit tasks, with the operation that each one does.

  An author has at most one of them, and so does a paper from a source
  with no author data. The operation with the fewest revisions is
  filled first.
  """
  found = edits_by_operation(edits, counts, without)
  scarce_first = sorted(found, key=lambda name: (len(found[name]), name))
  picked: list[tuple[str, Edit]] = []
  seen: set[str] = set()

  # Shuffle the revisions of each operation, and take one from each owner.
  for operation in scarce_first:
    pool = sorted(found[operation], key=lambda edit: edit.doc_id)
    rng.shuffle(pool)
    taken = take_edits(pool, counts[operation], seen)
    picked.extend((operation, edit) for edit in taken)

  return picked
