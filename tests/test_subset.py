#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""Tests for the rule that selects the core subset."""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

from collections import Counter

import pytest

from bench.common import Json
from bench.subset import CORE_SIZE, core, group_of, select
from tests.results import task

OPERATIONS = ("tighten", "clarify", "expand")


def task_set() -> list[Json]:
  """A set with a large source, a small source and an Edit track."""
  tasks = [task(n) for n in range(90)]
  tasks += [task(n, source="two", genre="news") for n in range(9)]
  tasks += [task(n, source="three", genre="blog") for n in range(1)]
  tasks += [
    task(n, "edit", operation=OPERATIONS[n % 3], genre="news")
    for n in range(60)
  ]
  return tasks


def ids(tasks: list[Json]) -> set[str]:
  """The ids of some tasks."""
  return {item["id"] for item in tasks}


def test_size_and_spread() -> None:
  """Each track has the full size, with every group in proportion."""
  chosen = core(task_set())
  groups = Counter((item["track"], *group_of(item)) for item in chosen)

  assert Counter(item["track"] for item in chosen) == {
    "compose": CORE_SIZE,
    "edit": CORE_SIZE,
  }

  # The 100 Compose tasks are in groups of 90, 9 and 1.
  assert groups["compose", "one", "essay", ""] == 26
  assert groups["compose", "two", "news", ""] == 3
  assert groups["compose", "three", "blog", ""] == 1
  assert {groups["edit", "one", "news", name] for name in OPERATIONS} == {10}


def test_order_does_not_matter() -> None:
  """The same tasks in a different order give the same subset."""
  tasks = task_set()
  assert ids(core(tasks)) == ids(core(tasks[::-1]))


def test_new_track_does_not_change_the_others() -> None:
  """A new track is added, and the other tracks keep their tasks."""
  tasks = task_set()
  added = [task(n, "longform") for n in range(12)]
  chosen = ids(core(tasks + added))

  assert chosen == ids(core(tasks)) | ids(added)


def test_small_change_keeps_most_tasks() -> None:
  """When the set is built again with more tasks, few places change."""
  before = ids(core(task_set()))
  after = ids(core(task_set() + [task(n) for n in range(90, 99)]))
  assert len(before & after) >= len(before) - 6


def test_more_groups_than_places() -> None:
  """The size is a limit when there are more groups than places."""
  tasks = [task(1, source=f"s{n}") for n in range(CORE_SIZE + 5)]
  assert len(core(tasks)) == CORE_SIZE


def test_names() -> None:
  """No name selects every task, and an unknown name is refused."""
  tasks = task_set()
  assert select(tasks, None) == tasks
  assert select(tasks, "core") == core(tasks)

  with pytest.raises(ValueError, match="not a known subset"):
    select(tasks, "nope")
