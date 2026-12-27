#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Compare two result files on the tasks that they share.

    python -m bench.compare results/a.json results/b.json

For each task, the first score is subtracted from the second. The mean
difference is reported with its bootstrap 95% interval, for the score
and for the pass rate. A difference above zero is in favor of the
second file. If the interval includes zero, the shared tasks do not
show which system is better.

A task is shared if both files have a score for the same id and the
same content. Files from before the content hash was recorded are
matched by id alone.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path

from bench.common import Json, summary_of
from bench.interval import OVERALL, intervals
from bench.report import (
  average,
  is_scored,
  passed,
  points,
  score_of,
  span,
)

Pair = tuple[Json, Json]

FIGURES: tuple[tuple[str, Callable[[Json], float]], ...] = (
  ("score", score_of),
  ("pass rate", lambda result: float(bool(passed(result)))),
)


def same_content(first: Json, second: Json) -> bool:
  """Whether two results with the same id are for the same task."""
  hashes = {first.get("sha256"), second.get("sha256")} - {None}
  return len(hashes) < 2


def shared(first: list[Json], second: list[Json]) -> list[Pair]:
  """The results of both files for each task that both scored."""
  others = {result["id"]: result for result in second if is_scored(result)}

  return [
    (result, others[result["id"]])
    for result in first
    if is_scored(result)
    and result["id"] in others
    and same_content(result, others[result["id"]])
  ]


def compare(pairs: list[Pair], value: Callable[[Json], float]) -> Json:
  """Both means, the mean difference and its interval, for each track."""
  merged = [
    {**one, "difference": value(two) - value(one)} for one, two in pairs
  ]
  spans = intervals(points(merged, lambda result: result["difference"]))
  found: Json = {}

  for track in sorted({one["track"] for one, _ in pairs}):
    group = [pair for pair in pairs if pair[0]["track"] == track]
    found[track] = {
      "tasks": len(group),
      "first": average([value(one) for one, _ in group]),
      "second": average([value(two) for _, two in group]),
    }

  found[OVERALL] = {
    "tasks": len(pairs),
    "first": average([item["first"] for item in found.values()]),
    "second": average([item["second"] for item in found.values()]),
  }

  for name, item in found.items():
    item["difference"] = item["second"] - item["first"]
    item["interval"] = spans[name]

  return found


def table(title: str, found: Json) -> str:
  """One comparison, formatted as a fixed-width table."""
  width = max(len(title), *(len(name) for name in found)) + 1
  head = (
    f"{title:<{width}}{'tasks':>6}{'first':>8}{'second':>8}"
    f"{'difference':>12}{'95% interval':>18}"
  )
  lines = [head, "-" * len(head)]

  for name, item in found.items():
    lines.append(
      f"{name:<{width}}{item['tasks']:>6}{item['first']:>8.3f}"
      f"{item['second']:>8.3f}{item['difference']:>+12.3f}"
      f"{span(item['interval']):>18}"
    )

  return "\n".join(lines)


def warnings(first: Json, second: Json, pairs: list[Pair]) -> list[str]:
  """The reasons for which a difference can come from the scoring."""
  found: list[str] = []

  if first.get("judge") != second.get("judge"):
    found.append("Warning: the two files were scored with different judges.")

  versions = {
    result["detector"].get("version", "") for pair in pairs for result in pair
  }

  if len(versions) > 1:
    found.append(
      "Warning: the outputs were scored with different versions of the "
      f"detector: {', '.join(sorted(versions))}."
    )

  if any("sha256" not in result for pair in pairs for result in pair):
    found.append(
      "Warning: some results have no content hash and were matched by id."
    )

  return found


def main(argv: list[str]) -> int:
  """Runs the command."""
  parser = argparse.ArgumentParser(
    prog="python -m bench.compare",
    description=summary_of(__doc__),
  )
  parser.add_argument("first", type=Path)
  parser.add_argument("second", type=Path)
  args = parser.parse_args(argv)

  first = json.loads(args.first.read_text("utf-8"))
  second = json.loads(args.second.read_text("utf-8"))
  pairs = shared(first["results"], second["results"])

  if not pairs:
    print("The two files have no scored tasks in common.", file=sys.stderr)
    return 1

  print(f"first:  {first['label']} ({first['system']})")
  print(f"second: {second['label']} ({second['system']})")
  print(
    f"{len(pairs)} shared tasks, from {len(first['results'])} and "
    f"{len(second['results'])}"
  )

  for title, value in FIGURES:
    print("\n" + table(title, compare(pairs, value)))

  for line in warnings(first, second, pairs):
    print("\n" + line)

  return 0


if __name__ == "__main__":
  sys.exit(main(sys.argv[1:]))
