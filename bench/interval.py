#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Bootstrap 95% intervals for the figures of a report.

An interval shows how much a figure can change when the tasks are
drawn again. The results are resampled with replacement ``DRAWS``
times, and the interval holds the middle 95% of the resampled figures.

Tasks by the same author are not independent, so they are resampled
together as one cluster. Clusters are resampled among those that have
tasks in the same tracks, so each track has tasks in each draw. A
result without an author is a cluster of its own.

The overall figure is the mean of the track figures. The random seed
is fixed, so the same results always give the same interval.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import random
from collections import defaultdict
from dataclasses import dataclass
from statistics import mean
from typing import Optional

DRAWS = 2000
TAIL = 0.025
SEED = 20261226
OVERALL = "overall"

Interval = list[float]


@dataclass(frozen=True)
class Point:
  """The value of one task, with its track and its cluster."""

  track: str
  cluster: str
  value: float


# The sum of the values and the number of tasks, for each track.
Totals = dict[str, tuple[float, int]]


def cluster_totals(points: list[Point]) -> dict[str, Totals]:
  """The totals of each cluster, for each of its tracks."""
  found: dict[str, Totals] = defaultdict(dict)

  for point in points:
    total, count = found[point.cluster].get(point.track, (0.0, 0))
    found[point.cluster][point.track] = (total + point.value, count + 1)

  return found


def strata_of(points: list[Point]) -> list[list[Totals]]:
  """The clusters, grouped by the tracks in which they have tasks."""
  strata: dict[tuple[str, ...], list[Totals]] = defaultdict(list)

  for _, totals in sorted(cluster_totals(points).items()):
    strata[tuple(sorted(totals))].append(totals)

  return [strata[key] for key in sorted(strata)]


def track_means(clusters: list[Totals]) -> dict[str, float]:
  """The mean of each track over some clusters."""
  sums: dict[str, float] = defaultdict(float)
  counts: dict[str, int] = defaultdict(int)

  # Add the totals of the clusters, track by track.
  for totals in clusters:
    for track, (total, count) in totals.items():
      sums[track] += total
      counts[track] += count

  return {track: sums[track] / counts[track] for track in sums}


def middle(values: list[float]) -> Interval:
  """The bounds of the middle 95% of some values."""
  ranked = sorted(values)

  # The number of values to leave out at each end.
  low = int(TAIL * len(ranked))

  return [round(ranked[low], 3), round(ranked[-1 - low], 3)]


def draw_means(strata: list[list[Totals]]) -> dict[str, list[float]]:
  """The mean of each track, and the overall mean, in each draw."""
  draws: dict[str, list[float]] = defaultdict(list)
  source = random.Random(SEED)

  for _ in range(DRAWS if strata else 0):
    # Draw as many clusters from each stratum as it has.
    drawn: list[Totals] = []

    for stratum in strata:
      drawn.extend(source.choices(stratum, k=len(stratum)))

    # Record the means of this draw.
    means = track_means(drawn)

    for track, value in means.items():
      draws[track].append(value)

    draws[OVERALL].append(mean(means.values()))

  return draws


def intervals(points: list[Point]) -> dict[str, Optional[Interval]]:
  """
  The interval of the mean for each track, and for the overall mean.

  The value is ``None`` for a track with fewer than two clusters. The
  overall value is ``None`` when any track has none.
  """
  # Find the clusters of each track.
  clusters: dict[str, set[str]] = defaultdict(set)

  for point in points:
    clusters[point.track].add(point.cluster)

  # Take the middle 95% of the draws. One cluster cannot show any spread.
  draws = draw_means(strata_of(points))
  found: dict[str, Optional[Interval]] = {
    track: middle(draws[track]) if len(members) > 1 else None
    for track, members in clusters.items()
  }

  # The overall interval needs an interval for every track.
  complete = bool(found) and all(found.values())
  found[OVERALL] = middle(draws[OVERALL]) if complete else None

  return found
