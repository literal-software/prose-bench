#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
The detector score, from the Pangram API.

The score is the share of a text that Pangram classifies as generated.

Pangram charges $0.05 per 100 words for its 4.1 text model. To keep
the cost low:

- Only the first ``SENT_WORDS`` words of a text are sent, cut at the
  end of a sentence.
- Each result is cached, keyed by the hash of the text.
- No text is sent once the total cost would pass the limit.

Only the text is sent, without a prompt, a task id or a source name.

The API is asynchronous. ``POST /task`` returns an id, and
``GET /task/{id}`` is polled until the task is complete. See
https://docs.pangram.com/api-reference/ai-detection.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import hashlib
import json
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from bench.api import OverBudgetError, Spend
from bench.common import Json
from bench.env import secret

BASE = "https://text.external-api.pangram.com"
ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "cache" / "pangram.jsonl"

USD_PER_WORD = 0.05 / 100
SENT_WORDS = 250
MIN_WORDS = 75
DEADLINE_S = 120
POLL_S = 2
TIMEOUT_S = 30
RETRIES = 4

SENTENCE_END = re.compile(r"(?<=[.!?])[\"'”’)]*\s+")
_lock = threading.Lock()


def clipped(text: str) -> str:
  """The opening of a text, cut at a sentence end within the word limit."""
  kept: list[str] = []
  total = 0

  for sentence in SENTENCE_END.split(text.strip()):
    size = len(sentence.split())

    if kept and total + size > SENT_WORDS:
      break

    kept.append(sentence.strip())
    total += size

  return " ".join(kept)


def _cached() -> dict[str, Json]:
  if not CACHE.exists():
    return {}

  found: dict[str, Json] = {}

  for line in CACHE.read_text("utf-8").splitlines():
    entry = json.loads(line)
    found[entry["sha256"]] = entry

  return found


def _remember(entry: Json) -> None:
  with _lock:
    CACHE.parent.mkdir(parents=True, exist_ok=True)

    with CACHE.open("a", encoding="utf-8") as handle:
      handle.write(json.dumps(entry) + "\n")


def _call(url: str, key: str, body: Json | None = None) -> Json:
  data = json.dumps(body).encode("utf-8") if body is not None else None
  request = urllib.request.Request(
    url,
    data=data,
    headers={"x-api-key": key, "content-type": "application/json"},
  )

  for attempt in range(RETRIES + 1):
    try:
      with urllib.request.urlopen(request, timeout=TIMEOUT_S) as reply:
        return json.load(reply)
    except urllib.error.HTTPError as error:
      if error.code in (429, 500, 502, 503) and attempt < RETRIES:
        time.sleep(2**attempt * 2)
        continue

      raise RuntimeError(
        f"The detector returned status {error.code}."
      ) from None
    except (urllib.error.URLError, TimeoutError):
      if attempt < RETRIES:
        time.sleep(2**attempt * 2)
        continue

      raise RuntimeError("The client cannot connect to the detector.") from None

  raise RuntimeError("The detector failed on each attempt.")


def detect(text: str, spend: Spend) -> Json:
  """
  The detector's verdict on one text, or the reason there is no verdict.

  Returns ``{"status": "done", "fraction_ai": ..., ...}``, or a
  ``skipped`` or ``failed`` status with a reason. A detector fault is
  returned and never raised. ``OverBudgetError`` is raised when the
  cap is reached.
  """
  sent = clipped(text)
  size = len(sent.split())

  if size < MIN_WORDS:
    return {
      "status": "skipped",
      "reason": f"The text has fewer than {MIN_WORDS} words.",
    }

  sha = hashlib.sha256(sent.encode("utf-8")).hexdigest()
  hit = _cached().get(sha)

  if hit:
    return {**hit, "status": "done", "cached": True}

  key = secret("PANGRAM_API_KEY")

  if not key:
    return {"status": "skipped", "reason": "PANGRAM_API_KEY is not set"}

  spend.check()

  try:
    task = _call(
      f"{BASE}/task",
      key,
      {"text": sent, "public_dashboard_link": False},
    )
    spend.add(size * USD_PER_WORD)
    task_id = str(task.get("task_id") or task.get("id") or "")

    if not task_id:
      return {
        "status": "failed",
        "reason": "The detector did not return a task id.",
      }

    deadline = time.monotonic() + DEADLINE_S

    while time.monotonic() < deadline:
      time.sleep(POLL_S)
      state = _call(f"{BASE}/task/{task_id}", key)
      stage = str(state.get("stage", ""))

      if stage == "STAGE_FAILED":
        return {"status": "failed", "reason": "The detector task failed."}

      if stage == "STAGE_SUCCESS":
        entry = {
          "sha256": sha,
          "words": size,
          "fraction_ai": float(state.get("fraction_ai") or 0),
          "fraction_assisted": float(state.get("fraction_ai_assisted") or 0),
          "fraction_human": float(state.get("fraction_human") or 0),
          "verdict": str(state.get("prediction_short", "")),
          "version": str(state.get("version", "")),
        }
        _remember(entry)
        return {**entry, "status": "done", "cached": False}

    return {
      "status": "failed",
      "reason": "The detector did not reply before the deadline.",
    }
  except OverBudgetError:
    raise
  except RuntimeError as error:
    return {"status": "failed", "reason": str(error)}
