#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""Tests for the bootstrap intervals."""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

from typing import Optional

import pytest

from bench.interval import OVERALL, Interval, Point, intervals


def half(count: int, track: str = "a") -> list[Point]:
  """Points of which one half is 0 and the other half is 1."""
  return [Point(track, f"{track}{n}", float(n % 2)) for n in range(count)]


def width(interval: Optional[Interval]) -> float:
  """The size of an interval."""
  assert interval is not None
  return interval[1] - interval[0]


def test_known_width() -> None:
  """The interval is near the normal approximation, 1.96 * 0.5 / 10."""
  interval = intervals(half(100))["a"]

  assert interval is not None
  assert interval == pytest.approx([0.402, 0.598], abs=0.025)


def test_repeatable() -> None:
  """The same points give the same interval, in any order."""
  points = half(30)
  assert intervals(points) == intervals(points[::-1])


def test_more_tasks_are_more_precise() -> None:
  """The interval gets smaller with more tasks."""
  few = intervals(half(10))["a"]
  many = intervals(half(200))["a"]
  assert width(many) < width(few) / 3


def test_authors_are_resampled_together() -> None:
  """Tasks that repeat an author's result do not add precision."""
  # The same values, by 80 authors and then by 8.
  apart = [Point("a", str(n), float(n % 2)) for n in range(80)]
  together = [Point("a", str(n % 8), float(n % 2)) for n in range(80)]
  assert width(intervals(together)["a"]) > 2 * width(intervals(apart)["a"])


def test_overall_is_the_mean_of_the_tracks() -> None:
  """A large track does not have more weight than a small one."""
  points = [Point("a", f"a{n}", 1.0) for n in range(100)]
  points += [Point("b", f"b{n}", 0.0) for n in range(5)]
  found = intervals(points)

  assert found["a"] == [1.0, 1.0]
  assert found["b"] == [0.0, 0.0]
  assert found[OVERALL] == [0.5, 0.5]


def test_author_in_two_tracks() -> None:
  """Each draw has tasks from every track."""
  points = half(6) + half(6, "b") + [Point("a", "x", 1.0), Point("b", "x", 0.0)]
  assert set(intervals(points)) == {"a", "b", OVERALL}


def test_too_few_tasks() -> None:
  """One cluster gives no interval, and nor does an empty result."""
  # Both tasks of track b are by one author.
  points = [*half(10), Point("b", "x", 1.0), Point("b", "x", 0.0)]
  found = intervals(points)

  assert found["a"] is not None
  assert found["b"] is None
  assert found[OVERALL] is None
  assert intervals([]) == {OVERALL: None}
