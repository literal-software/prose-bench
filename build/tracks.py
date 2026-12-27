#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Make the tasks of each track from documents and revisions.

Each function returns one task without its id. An id is given to each
task after the whole set is built.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import random
from typing import Optional

from bench.common import Json
from build.text import Doc, Edit, cut, digest, take_words, units, word_count

SAMPLES_PER_AUTHOR = 3
SAMPLE_WORDS = 500
REFERENCE_WORDS = 450
NOTES_SHARE = 0.5
PASSAGE_MIN_WORDS = 150
PASSAGE_MAX_WORDS = 300
PASSAGE_WORDS = 250
OPENING_WORDS = 200
CONTINUATION_WORDS = 250

LONGFORM_WORDS = 1800
LONGFORM_MIN_WORDS = 1200
LONGFORM_NOTES_SHARE = 0.2


def notes_from(
  reference: str,
  rng: random.Random,
  share: float = NOTES_SHARE,
) -> list[str]:
  """
  A share of the reference's sentences, in their original order.

  They stand in for the author's notes.
  """
  every = [sentence for _, sentence in units(reference)]
  keep = max(3, round(len(every) * share))

  # Draw positions and sort them, so that the order does not change.
  chosen = sorted(rng.sample(range(len(every)), min(keep, len(every))))
  return [every[index] for index in chosen]


def in_passage_range(text: str) -> bool:
  """Whether a text is the right length for a passage."""
  return PASSAGE_MIN_WORDS <= word_count(text) <= PASSAGE_MAX_WORDS


def record(
  track: str,
  doc: Doc | Edit,
  docs: list[Doc],
  task_input: Json,
  reference: str,
) -> Json:
  """
  A task without its id.

  ``credits`` is only present where a licence requires an attribution
  for each text.
  """
  # An Edit task has no list of documents, so its revision is used.
  task: Json = {
    "track": track,
    "source": doc.source,
    "genre": doc.genre,
    "author": doc.author,
    "licence": doc.licence,
    "shippable": doc.shippable,
    "documents": [item.doc_id for item in docs] or [doc.doc_id],
    "input": task_input,
    "reference": reference,
  }

  # Add the attribution of each text in the task.
  credits = [item.credit for item in docs or [doc] if item.credit]

  if credits:
    task["credits"] = credits

  return task


def samples_of(docs: list[Doc]) -> list[str]:
  """The opening of each sample piece."""
  return [take_words(doc.text, SAMPLE_WORDS) for doc in docs]


def authored_inputs(
  group: list[Doc],
  rng: random.Random,
) -> tuple[Doc, list[Doc]]:
  """One piece for the reference, and the sample pieces for the input."""
  chosen = rng.sample(group, SAMPLES_PER_AUTHOR + 1)
  return chosen[0], chosen[1:]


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

  # The brief is empty until ``build.briefs`` writes one.
  task_input = {
    "samples": samples_of(samples),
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
    "samples": samples_of(samples),
    "notes": notes_from(reference, rng),
    "target_words": word_count(reference),
  }
  return record(
    "develop", held_out, [held_out, *samples], task_input, reference
  )


def is_long(doc: Doc) -> bool:
  """Whether a piece is long enough for the reference of a Longform task."""
  return word_count(take_words(doc.text, LONGFORM_WORDS)) >= LONGFORM_MIN_WORDS


def longform_task(group: list[Doc], rng: random.Random) -> Json:
  """
  A Longform task, from a group whose first piece is the reference.

  The task is to write a long piece from one sentence in five. The input
  has less of the reference than a Develop task has, because half of a
  long piece would be a long text to copy.
  """
  held_out, samples = group[0], group[1:]
  reference = take_words(held_out.text, LONGFORM_WORDS)
  task_input = {
    "samples": samples_of(samples),
    "notes": notes_from(reference, rng, LONGFORM_NOTES_SHARE),
    "target_words": word_count(reference),
  }
  return record("longform", held_out, group, task_input, reference)


def edit_task(edit: Edit, operation: str) -> Json:
  """
  An Edit task.

  The task is to edit one passage. The reference is the author's own
  revision of the same passage.
  """
  task_input = {"passage": edit.before, "operation": operation}
  return record("edit", edit, [], task_input, edit.after)


def continue_task(doc: Doc) -> Optional[Json]:
  """
  A Continue task.

  The task is to continue a document from its opening. The text that
  followed is the reference.
  """
  # Cut the opening, then the reference from the sentence after it.
  pieces = units(doc.text)
  opening, after = cut(pieces, 0, OPENING_WORDS)
  reference, _ = cut(pieces, after, CONTINUATION_WORDS)

  # Refuse a document that is too short for the two parts.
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
