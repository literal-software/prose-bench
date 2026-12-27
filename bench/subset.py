#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
The fixed subsets of a task set, selected by ``--subset``.

``core`` has ``CORE_SIZE`` tasks from each track, so that a short run
gives scores that can be compared between systems.

The tasks of a track are divided into groups by source, genre and Edit
operation. Each group gets a part of the subset in proportion to its
size, and at least one task if the subset has enough places. Within a
group, the tasks with the lowest hashes of their ids are selected.

The rule uses only the task set, so there is no list to update when
the set is built again. The same set always gives the same subset. A
new track or a new source is included automatically.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import hashlib
from collections import defaultdict
from typing import Optional

from bench.common import Json

CORE_SIZE = 30
SUBSETS = ("core",)

Group = tuple[str, str, str]


def rank(task: Json) -> str:
  """The hash of a task's id, which sets its order in its group."""
  return hashlib.sha256(task["id"].encode("utf-8")).hexdigest()


def group_of(task: Json) -> Group:
  """The source, the genre and the Edit operation of a task."""
  operation = task["input"].get("operation") or ""
  return task["source"], task["genre"], operation


def places(sizes: dict[Group, int], limit: int) -> dict[Group, int]:
  """
  The number of tasks to select from each group.

  Each group gets one place first, the largest groups before the
  others. Each remaining place goes to the group with the largest
  size for its number of places.
  """
  # Give one place to each group, the largest groups first.
  order = sorted(sizes, key=lambda group: (-sizes[group], group))
  given = {group: int(index < limit) for index, group in enumerate(order)}

  # Give out the other places one at a time.
  while sum(given.values()) < min(limit, sum(sizes.values())):
    open_groups = [group for group in order if given[group] < sizes[group]]
    chosen = max(
      open_groups,
      key=lambda group: sizes[group] / (given[group] + 0.5),
    )
    given[chosen] += 1

  return given


def grouped(tasks: list[Json]) -> dict[str, dict[Group, list[Json]]]:
  """The tasks of each track, divided into groups."""
  tracks: dict[str, dict[Group, list[Json]]] = defaultdict(
    lambda: defaultdict(list)
  )

  for task in tasks:
    tracks[task["track"]][group_of(task)].append(task)

  return tracks


def core(tasks: list[Json], size: int = CORE_SIZE) -> list[Json]:
  """The core subset of a task set, in the order of the set."""
  chosen: set[str] = set()

  for groups in grouped(tasks).values():
    # Divide the places of the track between its groups.
    given = places({key: len(group) for key, group in groups.items()}, size)

    # Take the tasks with the lowest hashes from each group.
    for key, group in groups.items():
      ranked = sorted(group, key=rank)
      chosen.update(task["id"] for task in ranked[: given[key]])

  return [task for task in tasks if task["id"] in chosen]


def select(tasks: list[Json], name: Optional[str]) -> list[Json]:
  """The tasks of a named subset, or every task without a name."""
  if name is None:
    return tasks

  if name == "core":
    return core(tasks)

  raise ValueError(f"{name!r} is not a known subset.")
