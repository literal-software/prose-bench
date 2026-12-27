#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Tests for the adapters, with the model calls replaced by fakes.

Each test runs the same command that the runner runs: one task goes in
on stdin and one reply comes out on stdout. No test uses the network or
an API key.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import io
import json
import shlex
import sys

import pytest

from adapters.__main__ import load, main
from adapters.anthropic_adapter import AnthropicAdapter
from adapters.openai_adapter import OpenAIAdapter
from bench.api import Spend
from bench.common import Json
from bench.systems import bare_prompt, command
from tests.fakes import (
  ANTHROPIC_TEXT,
  OPENAI_TEXT,
  Echo,
  FakeAnthropic,
  FakeOpenAI,
)
from tests.tasks import LAST_LINES, TASKS

TRACKS = sorted(TASKS)


def cents(usd: float) -> int:
  """A dollar amount in thousandths of a cent, for exact comparison."""
  return round(usd * 100_000)


def run(
  argv: list[str],
  task: Json,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> Json:
  """The reply that the adapter command prints for one task."""
  # Give the task on stdin, and read the reply from stdout.
  monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(task)))
  assert main(argv) == 0
  return json.loads(capsys.readouterr().out)


@pytest.fixture(autouse=True)
def no_requests() -> None:
  """Empties the request records of the fake clients."""
  FakeAnthropic.requests.clear()
  FakeOpenAI.requests.clear()


@pytest.mark.parametrize("track", TRACKS)
def test_anthropic_adapter(
  track: str,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  """The text blocks are joined, and the cost uses the listed price."""
  argv = [
    "--adapter",
    "tests.fakes:FakeAnthropic",
    "--model",
    "claude-opus-5-5",
    "--system",
    "Write plainly.",
    "--max-tokens",
    "900",
  ]
  reply = run(argv, TASKS[track], monkeypatch, capsys)

  assert reply["text"] == ANTHROPIC_TEXT
  # 1000 input tokens at $4 and 500 output tokens at $20, per million.
  assert cents(reply["usd"]) == cents(0.014)

  # The API gets each option and the plain prompt.
  assert FakeAnthropic.requests == [
    {
      "model": "claude-opus-5-5",
      "max_tokens": 900,
      "system": "Write plainly.",
      "messages": [
        {"role": "user", "content": bare_prompt(TASKS[track])},
      ],
    },
  ]


@pytest.mark.parametrize("track", TRACKS)
def test_openai_adapter(
  track: str,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  """The system prompt is the first message, and the prices are used."""
  argv = [
    "--adapter",
    "tests.fakes:FakeOpenAI",
    "--model",
    "fake-model",
    "--system",
    "Write plainly.",
    "--price-in",
    "2",
    "--price-out",
    "10",
  ]
  reply = run(argv, TASKS[track], monkeypatch, capsys)

  assert reply["text"] == OPENAI_TEXT
  # 1000 input tokens at $2 and 500 output tokens at $10, per million.
  assert cents(reply["usd"]) == cents(0.007)

  # The API gets each option and the plain prompt.
  assert FakeOpenAI.requests == [
    {
      "model": "fake-model",
      "messages": [
        {"role": "system", "content": "Write plainly."},
        {"role": "user", "content": bare_prompt(TASKS[track])},
      ],
    },
  ]


def test_openai_adapter_without_prices(
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  """An unlisted model without prices costs zero, with no system turn."""
  argv = ["--adapter", "tests.fakes:FakeOpenAI", "--model", "fake-model"]
  reply = run(argv, TASKS["edit"], monkeypatch, capsys)

  assert reply == {"text": OPENAI_TEXT, "usd": 0.0}
  assert [turn["role"] for turn in FakeOpenAI.requests[0]["messages"]] == [
    "user",
  ]


@pytest.mark.parametrize("track", TRACKS)
def test_custom_adapter(
  track: str,
  monkeypatch: pytest.MonkeyPatch,
  capsys: pytest.CaptureFixture[str],
) -> None:
  """A custom adapter is given the plain prompt for each track."""
  argv = ["--adapter", "tests.fakes:Echo"]
  reply = run(argv, TASKS[track], monkeypatch, capsys)

  assert reply == {"text": LAST_LINES[track], "usd": 0.25}


def test_adapter_names() -> None:
  """The built-in names and a ``module:Class`` location are loaded."""
  assert load("anthropic") is AnthropicAdapter
  assert load("openai") is OpenAIAdapter
  assert load("tests.fakes:Echo") is Echo


@pytest.mark.parametrize("name", ["nope", "tests.fakes:NotAnAdapter"])
def test_adapter_refused(name: str) -> None:
  """An unknown name and a class that is not an adapter are refused."""
  with pytest.raises(SystemExit):
    load(name)


@pytest.mark.parametrize(
  ("adapter", "text", "usd"),
  [
    (
      "tests.fakes:FakeAnthropic --model claude-opus-5-5",
      ANTHROPIC_TEXT,
      0.014,
    ),
    ("tests.fakes:FakeOpenAI --model fake --price-in 2", OPENAI_TEXT, 0.002),
    ("tests.fakes:Echo", LAST_LINES["continue"], 0.25),
  ],
)
def test_runner_command(adapter: str, text: str, usd: float) -> None:
  """The runner reads the text and the cost from the adapter command."""
  spend = Spend(cap_usd=1.0)

  # Run the adapter as a real process.
  python = shlex.quote(sys.executable)
  system = command(f"{python} -m adapters --adapter {adapter}", spend)

  assert system(TASKS["continue"]) == text
  assert cents(spend.usd) == cents(usd)
  assert spend.calls == 1
