#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Functions that calculate the benchmark's figures from the results.

An output passes if 10% or less of it is classified as generated and
its fidelity mark is 4 or 5.

The score of a passing output is its new-text share, and the score of
a failing output is zero. The score of a group is the mean over its
tasks.

Also reported: the pass rate, the mean detector share, the mean
fidelity mark, the mean new-text share, and the rate at which the
discrimination judge was fooled. The best possible fooled rate is 0.5.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

from statistics import mean

from bench.common import Json

COLUMNS = (
  ("score", "score"),
  ("pass_rate", "pass"),
  ("detector_ai", "detector"),
  ("fooled_rate", "fooled"),
  ("fidelity", "fidelity"),
  ("new_share", "new text"),
)


def passed(result: Json, detector_pass: float) -> bool | None:
  """Whether one output passed, or ``None`` when the output was not scored."""
  found = result.get("detector", {})
  faith = result.get("fidelity")

  if found.get("status") != "done" or faith is None:
    return None

  return found["fraction_ai"] <= detector_pass and faith["passes"]


def average(values: list[float]) -> float | None:
  """
  The mean of the values, rounded to three places.

  ``None`` when there are no values.
  """
  return round(mean(values), 3) if values else None


def row(results: list[Json], detector_pass: float) -> Json:
  """The figures for one group of results."""
  scored = [
    (result, verdict)
    for result in results
    if (verdict := passed(result, detector_pass)) is not None
  ]

  return {
    "tasks": len(results),
    "scored": len(scored),
    "score": average([
      result["new_share"] * verdict for result, verdict in scored
    ]),
    "pass_rate": average([float(verdict) for _, verdict in scored]),
    "detector_ai": average([
      result["detector"]["fraction_ai"]
      for result in results
      if result.get("detector", {}).get("status") == "done"
    ]),
    "fooled_rate": average([
      float(result["discrimination"]["fooled"])
      for result in results
      if "discrimination" in result
    ]),
    "fidelity": average([
      float(result["fidelity"]["score"])
      for result in results
      if "fidelity" in result
    ]),
    "new_share": average([
      result["new_share"] for result in results if "new_share" in result
    ]),
  }


def summarise(results: list[Json], detector_pass: float) -> Json:
  """The figures for each track, and overall figures that average the tracks."""
  tracks = sorted({result["track"] for result in results})
  by_track = {
    track: row(
      [result for result in results if result["track"] == track],
      detector_pass,
    )
    for track in tracks
  }
  overall: Json = {
    "tasks": len(results),
    "scored": sum(item["scored"] for item in by_track.values()),
  }

  for key, _ in COLUMNS:
    values = [item[key] for item in by_track.values() if item[key] is not None]
    overall[key] = average(values)

  return {"tracks": by_track, "overall": overall}


def cell(value: float | None) -> str:
  """One figure, formatted as a table cell."""
  return "   -  " if value is None else f"{value:6.3f}"


def table(summary: Json) -> str:
  """The summary, formatted as a fixed-width table."""
  head = f"{'track':<10}{'tasks':>6}" + "".join(
    f"{name:>10}" for _, name in COLUMNS
  )
  lines = [head, "-" * len(head)]
  rows = [*summary["tracks"].items(), ("overall", summary["overall"])]

  for name, item in rows:
    lines.append(
      f"{name:<10}{item['tasks']:>6}"
      + "".join(f"    {cell(item[key])}" for key, _ in COLUMNS)
    )

  return "\n".join(lines)
