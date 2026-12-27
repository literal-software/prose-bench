#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""Tests for the figures of a report and for the control values."""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

from pathlib import Path

import pytest

from bench import control
from bench.common import Json
from bench.report import summarise, table
from bench.score import judge
from tests.results import result


def by_hash(results: list[Json]) -> dict[str, Json]:
  """Results in the form of the stored control values."""
  return {item["sha256"]: item for item in results}


def test_scores_and_intervals() -> None:
  """Each track has a mean and an interval, and so has the overall row."""
  results = [result(n, share=float(n % 2), new=0.8) for n in range(20)]
  results += [result(n, "edit", new=0.4) for n in range(20)]
  summary = summarise(results)
  compose = summary["tracks"]["compose"]

  assert compose["score"] == 0.4
  assert compose["pass_rate"] == 0.5
  assert compose["score_interval"][0] < 0.4 < compose["score_interval"][1]
  assert compose["pass_interval"][0] < 0.5 < compose["pass_interval"][1]
  assert summary["overall"]["score"] == 0.4
  assert summary["overall"]["pass_rate"] == 0.75
  assert summary["overall"]["score_interval"] is not None


def test_unknown_track() -> None:
  """A new track has its own row and is part of the overall figures."""
  results = [result(1), result(1, "longform", new=0.5)]
  summary = summarise(results)

  assert summary["tracks"]["longform"]["score"] == 0.5
  assert summary["overall"]["score"] == 0.75
  assert "longform" in table(summary)


def test_normalized_score() -> None:
  """The score is divided by the control's score on the same tasks."""
  results = [result(n, "develop", new=0.4) for n in range(4)]
  known = [result(n, "develop", new=0.5) for n in range(2)]
  develop = summarise(results, by_hash(known))["tracks"]["develop"]

  assert develop["control"] == 0.5
  assert develop["control_tasks"] == 2
  assert develop["normalized"] == 0.8


def test_normalized_score_uses_shared_tasks() -> None:
  """A task without a control value does not change the normalized score."""
  results = [result(1, new=0.4), result(2, share=1.0)]
  compose = summarise(results, by_hash([result(1, new=0.8)]))["tracks"]

  assert compose["compose"]["score"] == 0.2
  assert compose["compose"]["normalized"] == 0.5


def test_control_of_zero() -> None:
  """A track where the control scores zero has no normalized score."""
  results = [result(1, new=0.5), result(1, "develop", new=0.3)]
  known = [result(1), result(1, "develop", mark=2)]
  summary = summarise(results, by_hash(known))

  assert summary["tracks"]["develop"]["control"] == 0
  assert summary["tracks"]["develop"]["normalized"] is None
  assert summary["overall"]["normalized"] == 0.5
  assert "The control scores zero on: develop." in table(summary)


def test_edit_has_no_control() -> None:
  """An Edit reference is not an answer, so its values are not used."""
  # A small control score for Edit would give a very large ratio.
  results = [result(1, new=0.5), result(1, "edit", new=0.3)]
  known = [result(1), result(1, "edit", new=0.01)]
  summary = summarise(results, by_hash(known))
  printed = table(summary)

  # Edit keeps its score, and the overall control uses Compose only.
  assert summary["tracks"]["edit"]["score"] == 0.3
  assert summary["tracks"]["edit"]["control"] is None
  assert summary["tracks"]["edit"]["normalized"] is None
  assert summary["overall"]["control"] == 1
  assert summary["overall"]["normalized"] == 0.5
  assert "There is no control for: edit." in printed
  assert "have no control value" not in printed


def test_missing_control() -> None:
  """The report says how many tasks have no control value."""
  assert "2 scored tasks have no control" in table(
    summarise([result(1), result(2)])
  )


def test_detector_agreement() -> None:
  """Agreement is counted only where both detectors have a result."""
  results = [
    result(1, share=0.0, second=0.0),
    result(2, share=0.9, second=1.0),
    result(3, share=0.0, second=1.0),
    result(4, share=0.05, second=0.0),
    result(5, share=0.0),
    result(6, share=None, second=1.0),
  ]
  compose = summarise(results)["tracks"]["compose"]

  assert compose["agreement"] == 0.75
  assert compose["second_ai"] == 0.6
  # The second detector does not change the pass rule.
  assert compose["pass_rate"] == 0.8


def test_no_results() -> None:
  """A report without scores is printed with empty cells."""
  summary = summarise([result(1, share=None)])

  assert summary["overall"]["score"] is None
  assert "0/1" in table(summary)
  assert "overall" in table(summarise([]))


def test_control_is_stored_once(
  tmp_path: Path,
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  """Scored results are stored one time, without the text."""
  monkeypatch.setattr(control, "FOLDER", tmp_path)

  # One result with a score and one without.
  scored = {**result(1), "output": "The text."}
  results = [scored, result(2, share=None)]

  assert control.save("public", results) == 1
  assert control.save("public", results) == 0
  assert "The text." not in control.path_of("public").read_text("utf-8")
  assert set(control.load("public")) == {"hash-compose-1"}

  # The stored value is used for a different system.
  normal = summarise([result(1, new=0.5)], control.load("public"))
  assert normal["overall"]["normalized"] == 0.5


def test_control_of_an_earlier_judge(
  tmp_path: Path,
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  """The values are not used after the judge changes."""
  monkeypatch.setattr(control, "FOLDER", tmp_path)
  control.save("public", [result(1)])
  monkeypatch.setattr(judge, "JUDGE_MODEL", "a-new-judge")

  assert control.load("public") == {}
  assert control.save("public", [result(1)]) == 1
