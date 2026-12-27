#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""Tests for the paired comparison of two result files."""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import json
from pathlib import Path

import pytest

from bench.common import Json
from bench.compare import compare, main, shared
from bench.report import score_of
from tests.results import result


def write(path: Path, results: list[Json], judge: str = "judge/1") -> str:
  """Writes a result file and returns its path."""
  report = {
    "label": path.stem,
    "system": "fake",
    "judge": judge,
    "results": results,
  }
  path.write_text(json.dumps(report), "utf-8")
  return str(path)


def test_paired_difference() -> None:
  """A constant difference has an interval of no width."""
  first = [result(n, new=0.1 * (n % 5)) for n in range(20)]
  second = [result(n, new=0.1 * (n % 5) + 0.2) for n in range(20)]
  found = compare(shared(first, second), score_of)

  assert found["compose"]["difference"] == pytest.approx(0.2)
  assert found["compose"]["interval"] == [0.2, 0.2]
  assert found["overall"]["difference"] == pytest.approx(0.2)


def test_overall_averages_the_tracks() -> None:
  """Each track has the same weight, and a new track is included."""
  # Compose does not change, and every longform task goes from 1 to 0.
  first = [result(n) for n in range(9)]
  first += [result(n, "longform") for n in range(3)]
  second = [result(n) for n in range(9)]
  second += [result(n, "longform", share=1.0) for n in range(3)]
  found = compare(shared(first, second), score_of)

  assert found["longform"]["difference"] == -1
  assert found["overall"]["difference"] == -0.5
  assert found["overall"]["tasks"] == 12


def test_shared_tasks() -> None:
  """Only tasks with the same content and two scores are compared."""
  # Task 2 has new content, and task 4 is from before the hash.
  changed = {**result(2), "sha256": "different"}
  old = result(4)
  del old["sha256"]

  # Task 3 has one score, and tasks 5 and 6 are in one file each.
  first = [result(1), result(2), result(3), result(4), result(5)]
  second = [result(1), changed, result(3, share=None), old, result(6)]
  pairs = shared(first, second)

  assert [one["id"] for one, _ in pairs] == ["compose-001", "compose-004"]


def test_command(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
  """The command prints both figures and a warning for different judges."""
  results = [result(n) for n in range(5)]
  first = write(tmp_path / "a.json", results)
  second = write(tmp_path / "b.json", results, "judge/2")

  assert main([first, second]) == 0
  printed = capsys.readouterr().out
  assert "5 shared tasks" in printed
  assert "score" in printed
  assert "pass rate" in printed
  assert "different judges" in printed


def test_command_without_shared_tasks(tmp_path: Path) -> None:
  """Two files with no task in common are an error."""
  first = write(tmp_path / "a.json", [result(1)])
  second = write(tmp_path / "b.json", [result(2)])
  assert main([first, second]) == 1
