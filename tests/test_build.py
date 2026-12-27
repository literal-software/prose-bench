#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""Tests for the build: the text rules and the committed public set."""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import random
import sys
from collections import defaultdict
from pathlib import Path

import pytest

from bench.common import Json, json_lines
from build import make_tasks
from build.markup import from_html, from_markdown, has_structure
from build.picks import longform_groups, pick_edits
from build.revisions import changes_of, operation_of
from build.text import Doc, Edit, units, word_count
from build.tracks import (
  LONGFORM_MIN_WORDS,
  LONGFORM_WORDS,
  longform_task,
)

FOLDER = Path(__file__).resolve().parent.parent / "tasks" / "public"
AUTHORED_TRACKS = {"compose", "develop", "longform"}

BEFORE = (
  "The pot must be very hot before the oil goes in, and you must really "
  "wait for it. Most people do not wait, and the food then sticks to the "
  "pot. I put my hand above the metal and I count slowly to five. If the "
  "heat makes me move my hand before I reach the number five, the pot is "
  "ready. Then I add the oil and I turn the pot so that the oil covers "
  "all of the base. The food goes in after that, one piece at a time, "
  "with some space around each of the pieces. Do not move the food for "
  "two full minutes. It will come away from the metal without any help "
  "when it is brown. A thin pot loses its heat quickly, so I always use "
  "the heavy one that was my mother's."
)
TIGHTENED = (
  "The pot must be hot before the oil goes in. Most people do not wait, "
  "and the food sticks. I put my hand above the metal and count to five. "
  "If the heat makes me move my hand before five, the pot is ready. Then "
  "I add the oil and turn the pot so that it covers the base. The food "
  "goes in after that, one piece at a time, with space around each. Do "
  "not move the food for two minutes. It will come away without help "
  "when it is brown. A thin pot loses its heat, so I use the heavy one "
  "that was my mother's."
)


def edit(
  before: str,
  after: str,
  note: str = "",
  author: str = "site/1",
) -> Edit:
  """A revision with the given texts."""
  return Edit(
    source="stackexchange",
    doc_id=f"{author}/{word_count(after)}",
    author=author,
    genre="how-to",
    before=before,
    after=after,
    note=note,
    labels=(),
    licence="CC BY-SA 4.0",
    shippable=True,
  )


def doc(author: str, index: int, sentences: int) -> Doc:
  """A document of 12-word sentences."""
  text = " ".join(
    f"The {author} wrote line {line} of the text and it is good."
    for line in range(sentences)
  )
  return Doc(
    source="test",
    doc_id=f"{author}/{index}",
    author=author,
    genre="essay",
    text=text,
    licence="CC BY 4.0",
    shippable=True,
  )


def committed(name: str) -> list[Json]:
  """The records of one file of the public set."""
  return json_lines((FOLDER / name).read_text("utf-8"))


def test_html_is_reduced_to_its_paragraphs() -> None:
  """Quotations and captions are removed with their nested tags."""
  markup = (
    "<p>One &amp; <a href='x'>two</a>.</p><blockquote><p>Quoted.</p>"
    "</blockquote><figure><figcaption>A photo.</figcaption></figure>"
    "<p>Three.</p>"
  )
  assert from_html(markup).split() == ["One", "&", "two.", "Three."]


def test_markdown_marks_are_removed() -> None:
  """Links and emphasis become plain text."""
  text = "Use **the [heavy pot](https://example.com)** and _wait_."
  assert from_markdown(text) == "Use the heavy pot and wait."


@pytest.mark.parametrize(
  "text",
  ["- a list item", "    code", "> a quotation", "# A heading", "Use `ls`."],
)
def test_structure_is_found(text: str) -> None:
  """A post with code, quotations or lists is not a plain passage."""
  assert has_structure(text)


def test_shorter_revision_is_tighten() -> None:
  """A revision that removes words in many places tightens the passage."""
  assert operation_of(edit(BEFORE, TIGHTENED)) == "tighten"


def test_longer_revision_is_expand() -> None:
  """The opposite revision expands the passage."""
  end = " I learned this from her, and it works with every pan that I own."
  assert operation_of(edit(TIGHTENED + end, BEFORE + end)) == "expand"


def test_correction_is_not_an_edit() -> None:
  """One changed word is not a task, even if the note says clarify."""
  corrected = BEFORE.replace("quickly", "fast")
  assert operation_of(edit(BEFORE, corrected, "clarified")) is None


def test_added_block_is_not_an_edit() -> None:
  """A revision that only adds text at the end does not edit the passage."""
  assert operation_of(edit(TIGHTENED, f"{TIGHTENED} {BEFORE[:260]}.")) is None


def test_remark_is_not_an_edit() -> None:
  """A revision that answers a reader is not used."""
  remark = TIGHTENED.replace("Do not", "Edit: as Ana said, do not")
  assert operation_of(edit(BEFORE, remark)) is None


def test_one_edit_for_each_author() -> None:
  """An author has one Edit task at most, and none if already used."""
  # The first author has two revisions, and the last one is already used.
  edits = [
    edit(BEFORE, TIGHTENED, author="site/1"),
    edit(BEFORE, TIGHTENED.replace("Then ", ""), author="site/1"),
    edit(BEFORE, TIGHTENED, author="site/2"),
    edit(BEFORE, TIGHTENED, author="site/3"),
  ]
  picked = pick_edits(edits, {"tighten": 5}, random.Random(1), {"site/3"})
  assert sorted(str(item.author) for _, item in picked) == ["site/1", "site/2"]


def test_longform_needs_a_long_piece() -> None:
  """An author with only short pieces has no Longform task."""
  # One author has only short pieces. The other has one long piece.
  docs = [doc("short", index, 40) for index in range(6)]
  docs += [doc("long", index, 40) for index in range(3)]
  docs.append(doc("long", 9, 200))
  groups = longform_groups(docs, 5, random.Random(1))
  assert [group[0].doc_id for group in groups] == ["long/9"]

  # The reference is in the length range, and the notes are a fifth of it.
  task = longform_task(groups[0], random.Random(1))
  size = word_count(task["reference"])
  assert LONGFORM_MIN_WORDS <= size <= LONGFORM_WORDS
  every = [sentence for _, sentence in units(task["reference"])]
  assert len(task["input"]["notes"]) == round(len(every) * 0.2)


def test_private_set_is_not_written_to_the_repository(
  monkeypatch: pytest.MonkeyPatch,
  tmp_path: Path,
) -> None:
  """A set with another name is only written below ``data/``."""
  task: Json = {"id": "x", "track": "develop", "shippable": True}

  # Replace the build with one task, and the folders with a temporary one.
  def built(*_: object) -> list[Json]:
    return [task]

  monkeypatch.setattr(make_tasks, "ROOT", tmp_path)
  monkeypatch.setattr(make_tasks, "BUILT", tmp_path / "data" / "tasks")
  monkeypatch.setattr(make_tasks, "build", built)
  monkeypatch.setattr(sys, "argv", ["make_tasks", "--set", "private"])

  # The command writes one file, and it is not below ``tasks/``.
  assert make_tasks.main() == 0
  files = [path for path in tmp_path.rglob("*") if path.is_file()]
  assert files == [tmp_path / "data" / "tasks" / "private.jsonl"]


def test_private_source_is_refused_in_the_public_set(
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  """The command stops before it reads a private source."""
  monkeypatch.setattr(sys, "argv", ["make_tasks", "--sources", "own"])

  with pytest.raises(SystemExit):
    make_tasks.main()


def test_no_document_is_in_two_tasks() -> None:
  """Each document of the public set is used one time."""
  tasks = committed("tasks.jsonl") + committed("refs.jsonl")
  used = [
    (task["source"], doc_id) for task in tasks for doc_id in task["documents"]
  ]
  assert len(used) == len(set(used))
  assert len({task["id"] for task in tasks}) == len(tasks)


def test_authors_are_in_one_group_of_tracks() -> None:
  """No author has a task with samples and also an Edit or Continue task."""
  groups: dict[tuple[str, str], set[bool]] = defaultdict(set)

  # Record which of the two kinds of track each author is in.
  for task in committed("tasks.jsonl"):
    if task["author"] is not None:
      authored = task["track"] in AUTHORED_TRACKS
      groups[task["source"], task["author"]].add(authored)

  assert all(len(kinds) == 1 for kinds in groups.values())


def test_committed_text_can_be_redistributed() -> None:
  """The text in the repository is only from sources that permit it."""
  # Every licence must be open, with no non-commercial terms.
  tasks = committed("tasks.jsonl")
  open_licence = ("CC BY", "CC0", "Public domain")
  assert all(task["licence"].startswith(open_licence) for task in tasks)
  assert not any(task["licence"].startswith("CC BY-N") for task in tasks)

  # A share-alike text must have an attribution for each document.
  assert all(
    len(task["credits"]) == len(task["documents"])
    for task in tasks
    if task["licence"].startswith("CC BY-SA")
  )


def test_edit_references_are_edits_of_their_passages() -> None:
  """Each Edit reference keeps most of the words of its passage."""
  edits = [task for task in committed("tasks.jsonl") if task["track"] == "edit"]
  assert edits

  for task in edits:
    passage, reference = task["input"]["passage"], task["reference"]
    kept, sizes = changes_of(passage, reference)
    assert passage != reference
    assert kept >= 0.5
    assert len(sizes) >= 3
