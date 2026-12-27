#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""Choose the documents and the revisions for the tasks of a set."""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import random
from collections import defaultdict
from collections.abc import Iterable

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
  most: int | None = None,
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

  for pieces in authors.values():
    shuffled = rng.sample(pieces, len(pieces))
    chunks.append(
      [
        shuffled[start : start + width]
        for start in range(0, len(shuffled) - width + 1, width)
      ][:most]
    )

  groups: list[list[Doc]] = []
  depth = 0

  while len(groups) < count and any(len(own) > depth for own in chunks):
    for own in chunks:
      if len(own) > depth and len(groups) < count:
        groups.append(own[depth])

    depth += 1

  return groups


def one_per_author(docs: list[Doc], rng: random.Random) -> list[Doc]:
  """One document by each author, and each document that has no author."""
  shuffled = rng.sample(docs, len(docs))
  first: dict[str, Doc] = {}

  for doc in shuffled:
    first.setdefault(doc.author or doc.doc_id, doc)

  return list(first.values())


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
  grouped: dict[str, list[Doc]] = defaultdict(list)

  for doc in sorted(docs, key=lambda doc: doc.doc_id):
    if doc.author is not None:
      grouped[doc.author].append(doc)

  names = sorted(grouped)
  rng.shuffle(names)
  groups: list[list[Doc]] = []

  for name in names:
    if len(groups) >= count:
      break

    pieces = [doc for doc in grouped[name] if usable(doc)]
    long_pieces = [doc for doc in pieces if is_long(doc)]

    if not long_pieces or len(pieces) <= SAMPLES_PER_AUTHOR:
      continue

    held_out = rng.choice(long_pieces)
    others = [doc for doc in pieces if doc is not held_out]
    # Short samples are preferred, so that long pieces are left for
    # other tasks.
    others.sort(key=lambda doc: (is_long(doc), doc.doc_id))
    short = [doc for doc in others if not is_long(doc)]
    enough = len(short) >= SAMPLES_PER_AUTHOR
    pool = short if enough else others
    groups.append([held_out, *rng.sample(pool, SAMPLES_PER_AUTHOR)])

  return groups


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
  found: dict[str, list[Edit]] = {operation: [] for operation in counts}

  for edit in edits:
    if edit.author in without:
      continue

    operation = operation_of(edit)

    if operation in found:
      found[operation].append(edit)

  picked: list[tuple[str, Edit]] = []
  seen: set[str] = set()

  for operation in sorted(found, key=lambda name: (len(found[name]), name)):
    pool = sorted(found[operation], key=lambda edit: edit.doc_id)
    rng.shuffle(pool)
    wanted = counts[operation]

    for edit in pool:
      owner = edit.author or edit.doc_id.rsplit("/", 1)[0]

      if wanted == 0:
        break

      if owner not in seen:
        seen.add(owner)
        picked.append((operation, edit))
        wanted -= 1

  return picked
