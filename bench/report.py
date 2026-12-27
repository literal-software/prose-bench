#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Functions that calculate the benchmark's figures from the results.

An output passes if 10% or less of it is classified as generated and
its fidelity mark is 4 or 5.

The score of a passing output is its new-text share, and the score of
a failing output is zero. The score of a track is the mean over its
tasks, and the overall score is the mean over the tracks. The score
and the pass rate have bootstrap 95% intervals.

The control figures come from the human references of the same tasks.
The normalized score is the system's score divided by the control's
score. Both are taken over the tasks that have a control value. The
Edit track has no control figures: its reference is the passage that
follows the input, not an edit of the input.

Also reported: the mean detector share, the mean share from the second
detector, the rate at which the two detectors agree, the rate at which
the discrimination judge was fooled, the mean fidelity mark and the
mean new-text share. The best possible fooled rate is 0.5.

The tracks are read from the results, so a new track gets its own row.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

from collections.abc import Callable, Mapping
from statistics import mean
from typing import Optional

from bench.common import Json
from bench.interval import OVERALL, Interval, Point, intervals

DETECTOR_PASS = 0.1

# The tracks where the reference is not an answer to the task.
NO_CONTROL = ("edit",)

Column = tuple[str, str, int]

SCORE_COLUMNS: tuple[Column, ...] = (
  ("score", "score", 7),
  ("score_interval", "95% interval", 16),
  ("pass_rate", "pass", 7),
  ("pass_interval", "95% interval", 16),
  ("control", "control", 9),
  ("normalized", "normalized", 12),
)
DETAIL_COLUMNS: tuple[Column, ...] = (
  ("detector_ai", "detector", 10),
  ("second_ai", "second", 8),
  ("agreement", "agree", 8),
  ("fooled_rate", "fooled", 8),
  ("fidelity", "fidelity", 10),
  ("new_share", "new text", 10),
)
FIGURES = (
  "score",
  "pass_rate",
  "control",
  "normalized",
  "detector_ai",
  "second_ai",
  "agreement",
  "fooled_rate",
  "fidelity",
  "new_share",
)


def share_of(result: Json, field: str) -> Optional[float]:
  """The share that a detector gave, or ``None`` without a result."""
  found = result.get(field, {})
  return found["fraction_ai"] if found.get("status") == "done" else None


def passed(result: Json) -> Optional[bool]:
  """Whether one output passed, or ``None`` when the output was not scored."""
  share = share_of(result, "detector")
  faith = result.get("fidelity")

  # Both values are required for a decision.
  if share is None or faith is None:
    return None

  return share <= DETECTOR_PASS and faith["passes"]


def is_scored(result: Json) -> bool:
  """Whether an output has the values that a score is made from."""
  return passed(result) is not None


def score_of(result: Json) -> float:
  """The score of one scored output."""
  return result["new_share"] if passed(result) else 0.0


def agrees(result: Json) -> Optional[bool]:
  """
  Whether both detectors put an output on the same side of the limit.

  ``None`` when one of the detectors has no result.
  """
  first = share_of(result, "detector")
  second = share_of(result, "second_detector")

  if first is None or second is None:
    return None

  # Compare the decisions, not the shares.
  return (first <= DETECTOR_PASS) == (second <= DETECTOR_PASS)


def average(values: list[float]) -> Optional[float]:
  """The mean of the values, or ``None`` when there are no values."""
  return mean(values) if values else None


def points(results: list[Json], value: Callable[[Json], float]) -> list[Point]:
  """The value of each result, with the author as its cluster."""
  return [
    Point(
      result["track"],
      f"{result['source']}/{result.get('author') or 'task/' + result['id']}",
      value(result),
    )
    for result in results
  ]


def control_figures(scored: list[Json], control: Mapping[str, Json]) -> Json:
  """The control's score on the same tasks, and the normalized score."""
  # Match each result with the control for the same task content.
  pairs = [
    (result, control[result["sha256"]])
    for result in scored
    if result.get("sha256") in control
  ]

  # Take both means over the same tasks.
  reached = average([score_of(entry) for _, entry in pairs])
  own = average([score_of(result) for result, _ in pairs])

  return {
    "control_tasks": len(pairs),
    "control": reached,
    "normalized": own / reached if own is not None and reached else None,
  }


def detector_figures(results: list[Json]) -> Json:
  """The mean share of each detector, and how often they agree."""
  first = [share_of(result, "detector") for result in results]
  second = [share_of(result, "second_detector") for result in results]
  agreed = [agrees(result) for result in results]

  # A result without a value is left out of the mean.
  return {
    "detector_ai": average([share for share in first if share is not None]),
    "second_ai": average([share for share in second if share is not None]),
    "agreement": average([float(same) for same in agreed if same is not None]),
  }


def judge_figures(results: list[Json]) -> Json:
  """The fooled rate and the mean fidelity mark."""
  return {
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
  }


def row(results: list[Json], control: Mapping[str, Json]) -> Json:
  """The figures for one group of results, without the intervals."""
  scored = [result for result in results if is_scored(result)]

  # The score uses scored results only. The other figures use every
  # result that has the value.
  return {
    "tasks": len(results),
    "scored": len(scored),
    "score": average([score_of(result) for result in scored]),
    "pass_rate": average([float(bool(passed(result))) for result in scored]),
    **control_figures(scored, control),
    **detector_figures(results),
    **judge_figures(results),
    "new_share": average([
      result["new_share"] for result in results if "new_share" in result
    ]),
  }


def rounded(item: Json) -> Json:
  """The same figures, rounded to three places."""
  return {
    key: round(value, 3) if isinstance(value, float) else value
    for key, value in item.items()
  }


def overall_of(by_track: dict[str, Json]) -> Json:
  """The overall row: total counts, and figures that average the tracks."""
  overall: Json = {
    key: sum(item[key] for item in by_track.values())
    for key in ("tasks", "scored", "control_tasks")
  }

  # A track without a value is left out of that figure.
  for key in FIGURES:
    overall[key] = average([
      item[key] for item in by_track.values() if item[key] is not None
    ])

  return overall


def add_intervals(results: list[Json], rows: dict[str, Json]) -> None:
  """Adds the intervals of the score and the pass rate to each row."""
  scored = [result for result in results if is_scored(result)]
  score = intervals(points(scored, score_of))
  passing = intervals(
    points(scored, lambda result: float(bool(passed(result))))
  )

  for name, item in rows.items():
    item["score_interval"] = score.get(name)
    item["pass_interval"] = passing.get(name)


def summarise(
  results: list[Json],
  control: Optional[Mapping[str, Json]] = None,
) -> Json:
  """The figures for each track, and overall figures that average the tracks."""
  # One row for each track in the results.
  tracks = sorted({result["track"] for result in results})
  by_track = {
    track: row(
      [result for result in results if result["track"] == track],
      {} if track in NO_CONTROL else control or {},
    )
    for track in tracks
  }

  overall = overall_of(by_track)
  add_intervals(results, {**by_track, OVERALL: overall})

  return {
    "tracks": {track: rounded(item) for track, item in by_track.items()},
    "overall": rounded(overall),
  }


def span(interval: Optional[Interval]) -> str:
  """An interval, formatted for a table."""
  return "-" if interval is None else f"{interval[0]:.3f} to {interval[1]:.3f}"


def cell(value: Optional[float | Interval]) -> str:
  """One figure or interval, formatted for a table."""
  if value is None:
    return "-"

  return span(value) if isinstance(value, list) else f"{value:.3f}"


def grid(summary: Json, columns: tuple[Column, ...]) -> str:
  """Some columns of the summary, formatted as a fixed-width table."""
  rows = [*summary["tracks"].items(), (OVERALL, summary["overall"])]

  # The header, with a first column that fits the longest name.
  width = max(len(name) for name, _ in rows) + 1
  head = f"{'track':<{width}}{'scored':>9}" + "".join(
    f"{title:>{size}}" for _, title, size in columns
  )
  lines = [head, "-" * len(head)]

  # One line for each track, and the overall line.
  for name, item in rows:
    count = f"{item['scored']}/{item['tasks']}"
    lines.append(
      f"{name:<{width}}{count:>9}"
      + "".join(f"{cell(item[key]):>{size}}" for key, _, size in columns)
    )

  return "\n".join(lines)


def without_control(summary: Json) -> int:
  """The number of scored tasks that should have a control value."""
  return sum(
    item["scored"] - item["control_tasks"]
    for track, item in summary["tracks"].items()
    if track not in NO_CONTROL
  )


def notes(summary: Json) -> list[str]:
  """The facts that a reader needs to use the control figures correctly."""
  found: list[str] = []

  # Tasks that the control was not run on.
  missing = without_control(summary)

  if missing:
    found.append(
      f"{missing} scored tasks have no control value. To add the values, "
      "run --system human on the same tasks."
    )

  # Tracks that cannot have a control.
  excluded = [track for track in summary["tracks"] if track in NO_CONTROL]

  if excluded:
    found.append(
      f"There is no control for: {', '.join(excluded)}. The overall "
      "control and normalized scores do not include these tracks."
    )

  # Tracks where a score cannot be divided by the control.
  zero = [
    track
    for track, item in summary["tracks"].items()
    if item["control"] is not None and not item["control"]
  ]

  if zero:
    found.append(
      f"The control scores zero on: {', '.join(zero)}. The overall "
      "normalized score does not include these tracks."
    )

  return found


def table(summary: Json) -> str:
  """The summary, formatted as two tables with notes."""
  parts = [
    grid(summary, SCORE_COLUMNS),
    grid(summary, DETAIL_COLUMNS),
    *notes(summary),
  ]
  return "\n\n".join(parts)
