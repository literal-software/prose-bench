#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Tests for the detectors, with the API and the models replaced by fakes.

No test sends a request or loads a model.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

from pathlib import Path
from typing import Optional

import pytest

from bench.api import OverBudgetError, Spend
from bench.common import Json
from bench.score import fakespot, pangram
from bench.score.detector import SENT_WORDS, Detector, clipped
from bench.score.fakespot import LIMIT, Fakespot, Scorer
from bench.score.pangram import Pangram

TEXT = "This sentence has exactly six words. " * 60


class FakeDetector(Detector):
  """A detector that records each text and returns a fixed result."""

  name = "fake"

  def __init__(self, cache: Path, found: Json) -> None:
    super().__init__(cache)
    self.found = found
    self.texts: list[str] = []

  def classify(self, text: str, spend: Spend) -> Json:
    """Records the text and a cost of one dollar."""
    spend.add(1)
    self.texts.append(text)
    return self.found


@pytest.fixture
def cache(tmp_path: Path) -> Path:
  """A cache file in a folder that does not exist."""
  return tmp_path / "cache" / "fake.jsonl"


def test_each_text_is_classified_once(cache: Path) -> None:
  """The second result is from the cache and has no cost."""
  spend = Spend(cap_usd=5)
  fake = FakeDetector(cache, {"status": "done", "fraction_ai": 0.25})
  first = fake.detect(TEXT, spend)
  second = fake.detect(TEXT, spend)

  assert (first["fraction_ai"], first["cached"]) == (0.25, False)
  assert (second["fraction_ai"], second["cached"]) == (0.25, True)
  assert fake.texts == [clipped(TEXT)]
  assert first["words"] <= SENT_WORDS
  assert spend.usd == 1


def test_failures_are_not_stored(cache: Path) -> None:
  """A failed result is returned and tried again the next time."""
  fake = FakeDetector(cache, {"status": "failed", "reason": "down"})
  spend = Spend(cap_usd=5)

  assert fake.detect(TEXT, spend)["status"] == "failed"
  assert fake.detect(TEXT, spend)["status"] == "failed"
  assert len(fake.texts) == 2
  assert not cache.exists()


def test_short_text(cache: Path) -> None:
  """A short text is not classified."""
  fake = FakeDetector(cache, {"status": "done", "fraction_ai": 0.0})
  assert fake.detect("Too short.", Spend(cap_usd=5))["status"] == "skipped"
  assert fake.texts == []


def test_pangram(cache: Path, monkeypatch: pytest.MonkeyPatch) -> None:
  """The text is sent, the task is polled and the cost is counted."""
  # A fake API that starts a task and then reports it as complete.
  calls: list[tuple[str, Optional[Json]]] = []

  def call(url: str, key: str, body: Optional[Json] = None) -> Json:
    assert key == "fake-key"
    calls.append((url, body))

    if body is not None:
      return {"task_id": "t1"}

    return {"stage": "STAGE_SUCCESS", "fraction_ai": 0.5, "version": "4.1"}

  # Use the fake API with no wait between polls.
  monkeypatch.setenv("PANGRAM_API_KEY", "fake-key")
  monkeypatch.setattr(pangram, "_call", call)
  monkeypatch.setattr(pangram, "POLL_S", 0)
  spend = Spend(cap_usd=5)
  found = Pangram(cache).detect(TEXT, spend)

  assert (found["status"], found["fraction_ai"]) == ("done", 0.5)

  # Only the excerpt is sent, and it is paid for by the word.
  assert calls[0][1] == {
    "text": clipped(TEXT),
    "public_dashboard_link": False,
  }
  assert calls[1] == (f"{pangram.BASE}/task/t1", None)
  assert spend.usd == pytest.approx(found["words"] * pangram.USD_PER_WORD)


def test_pangram_without_budget(
  cache: Path,
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  """Nothing is sent once the cost limit is reached."""
  monkeypatch.setenv("PANGRAM_API_KEY", "fake-key")

  with pytest.raises(OverBudgetError):
    Pangram(cache).detect(TEXT, Spend(cap_usd=0))


def test_pangram_without_key(
  cache: Path,
  tmp_path: Path,
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  """Without a key the text is skipped."""
  monkeypatch.delenv("PANGRAM_API_KEY", raising=False)
  monkeypatch.setenv("ENV_FILE", str(tmp_path / "none"))
  found = Pangram(cache).detect(TEXT, Spend(cap_usd=5))

  assert found == {"status": "skipped", "reason": "PANGRAM_API_KEY is not set"}


@pytest.mark.parametrize(
  ("score", "share"),
  [(LIMIT - 0.01, 0.0), (LIMIT, 1.0), (LIMIT + 0.01, 1.0)],
)
def test_fakespot(cache: Path, score: float, share: float) -> None:
  """A probability at the limit is classified as generated, at no cost."""
  spend = Spend(cap_usd=0)
  found = Fakespot(cache, lambda: lambda _: score).detect(TEXT, spend)

  assert found["fraction_ai"] == share
  assert found["version"] == fakespot.VERSION
  assert spend.usd == 0


def test_fakespot_loads_once(
  cache: Path,
  monkeypatch: pytest.MonkeyPatch,
) -> None:
  """The model is loaded once, and results of an old one are not used."""
  # A fake model that counts how often it is loaded.
  loads: list[int] = []

  def load() -> Scorer:
    loads.append(1)
    return lambda _: 0.1

  # Two texts load the model once.
  spend = Spend(cap_usd=0)
  local = Fakespot(cache, load)
  local.detect(TEXT, spend)
  local.detect(f"New. {TEXT}", spend)
  assert len(loads) == 1
  assert local.detect(TEXT, spend)["cached"]

  # A new version does not use the stored result.
  monkeypatch.setattr(fakespot, "VERSION", "a new model")
  assert not local.detect(TEXT, spend)["cached"]


def test_fakespot_without_packages(cache: Path) -> None:
  """A load error is returned as a failed result."""

  def load() -> Scorer:
    raise RuntimeError("Run make setup-local.")

  found = Fakespot(cache, load).detect(TEXT, Spend(cap_usd=0))
  assert found == {"status": "failed", "reason": "Run make setup-local."}
