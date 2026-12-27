#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""Tests for the runner, with fake detectors and a fake judge."""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import json
from pathlib import Path

import pytest

from bench import control, run
from bench.api import Spend
from bench.common import Json, content_hash
from bench.score import judge
from bench.score.detector import Detector
from bench.systems import bare_prompt
from tests.results import task

FIRST_CALLS: list[str] = []
JUDGE_CALLS: list[str] = []


class FakeFirst(Detector):
  """A detector in place of Pangram. Each output is human."""

  name = "first"

  def detect(self, text: str, spend: Spend) -> Json:
    """Records the text and a cost."""
    spend.add(0.1)
    FIRST_CALLS.append(text)
    return {"status": "done", "fraction_ai": 0.0, "version": "fake"}


class FakeSecond(Detector):
  """A second detector. Each output is generated."""

  name = "second"

  def detect(self, text: str, spend: Spend) -> Json:  # noqa: ARG002
    """The same result for each text."""
    return {"status": "done", "fraction_ai": 1.0, "version": "fake"}


def fake_message(
  model: str,  # noqa: ARG001
  user: str,
  spend: Spend,
) -> str:
  """A judge that gives the mark 5 and picks passage A."""
  spend.add(0.01)
  JUDGE_CALLS.append(user)
  return '{"score": 5, "ai": "A", "confidence": 0.5, "why": "fake"}'


@pytest.fixture(autouse=True)
def folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
  """A repository with three tasks in each of two tracks."""
  FIRST_CALLS.clear()
  JUDGE_CALLS.clear()

  # Write the task set where the runner looks for it.
  tasks = [task(n) for n in range(3)]
  tasks += [task(n, "longform") for n in range(3)]
  built = tmp_path / "data" / "tasks"
  built.mkdir(parents=True)
  (tmp_path / "results").mkdir()
  (built / "public.jsonl").write_text(
    "".join(json.dumps(item) + "\n" for item in tasks),
    "utf-8",
  )

  # Use the temporary folders, the fake detectors and the fake judge.
  monkeypatch.setattr(run, "ROOT", tmp_path)
  monkeypatch.setattr(run, "DATA", tmp_path / "data")
  monkeypatch.setattr(run, "Pangram", FakeFirst)
  monkeypatch.setattr(run, "SECOND", {"fakespot": FakeSecond})
  monkeypatch.setattr(control, "FOLDER", tmp_path / "control")
  monkeypatch.setattr(judge, "message", fake_message)
  return tmp_path


def report(folder: Path, label: str) -> Json:
  """The result file of a run."""
  return json.loads((folder / "results" / f"{label}.json").read_text("utf-8"))


def test_control_is_paid_for_once(folder: Path) -> None:
  """A second control run reads the stored values and costs nothing."""
  # The first run pays for 6 texts and 12 judge calls.
  argv = ["--system", "human", "--subset", "core", "--label"]
  assert run.main([*argv, "one"]) == 0
  assert (len(FIRST_CALLS), len(JUDGE_CALLS)) == (6, 12)

  # The second run adds no calls.
  assert run.main([*argv, "two"]) == 0
  assert (len(FIRST_CALLS), len(JUDGE_CALLS)) == (6, 12)

  found = report(folder, "two")
  assert found["spend"]["model_usd"] == 0
  assert found["spend"]["detector_usd"] == 0
  assert found["summary"]["overall"]["normalized"] == 1


def test_system_beside_the_control(
  folder: Path,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  """A system run has the control, the intervals and both detectors."""
  # Store the control values.
  run.main(["--system", "human", "--label", "control"])

  # Run a fake system on the same tasks.
  def resolve(name: str, spend: Spend) -> run.System:  # noqa: ARG001
    return lambda _: "Some new text."

  monkeypatch.setattr(run, "resolve", resolve)
  capsys.readouterr()
  argv = ["--system", "fake", "--label", "mine"]
  run.main([*argv, "--second-detector", "fakespot"])
  found = report(folder, "mine")
  printed = capsys.readouterr().out

  # The result file has all of the figures.
  assert set(found["summary"]["tracks"]) == {"compose", "longform"}
  assert found["summary"]["overall"]["control"] == 1
  assert found["summary"]["overall"]["score_interval"] == [1.0, 1.0]
  assert found["summary"]["overall"]["agreement"] == 0
  assert found["results"][0]["sha256"] == content_hash(task(0))
  assert len(FIRST_CALLS) == 12

  # The printed tables have all of the columns.
  for title in ("95% interval", "control", "normalized", "second", "agree"):
    assert title in printed


def test_sample_has_every_track() -> None:
  """A sample includes a track that the runner does not know."""
  tasks = [*(task(n) for n in range(5)), *(task(n, "new") for n in range(5))]
  assert [item["track"] for item in run.pick(tasks, 2)] == [
    "compose",
    "compose",
    "new",
    "new",
  ]


def test_unknown_track_option() -> None:
  """A track that is not in the set is refused."""
  with pytest.raises(SystemExit, match="no track named nope"):
    run.main(["--system", "human", "--label", "x", "--tracks", "nope"])


def test_instruction_for_a_new_track() -> None:
  """A new track with a brief gets the Compose instruction."""
  compose = task(1)
  new = {**compose, "track": "longform"}
  assert bare_prompt(new) == bare_prompt(compose)

  with pytest.raises(ValueError, match="no known input field"):
    bare_prompt({**new, "input": {}})
