#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
The detector that decides whether an output passes: the Pangram API.

The result is the share of a text that Pangram classifies as generated.

Pangram charges $0.05 per 100 words for its 4.1 text model. The base
class keeps the cost low: only an excerpt is sent, and each result is
stored. No text is sent once the total cost would pass the limit.

Only the text is sent, without a prompt, a task id or a source name.

The API is asynchronous. ``POST /task`` returns an id, and
``GET /task/{id}`` is polled until the task is complete. See
https://docs.pangram.com/api-reference/ai-detection.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import json
import time
import urllib.error
import urllib.request

from bench.api import OverBudgetError, Spend
from bench.common import Json
from bench.env import secret
from bench.score.detector import Detector

BASE = "https://text.external-api.pangram.com"
USD_PER_WORD = 0.05 / 100
DEADLINE_S = 120
POLL_S = 2
TIMEOUT_S = 30
RETRIES = 4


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


class Pangram(Detector):
  """The Pangram API."""

  name = "pangram"

  def classify(self, text: str, spend: Spend) -> Json:
    """Sends one excerpt to Pangram and waits for the result."""
    key = secret("PANGRAM_API_KEY")

    if not key:
      return {"status": "skipped", "reason": "PANGRAM_API_KEY is not set"}

    spend.check()

    try:
      task = _call(
        f"{BASE}/task",
        key,
        {"text": text, "public_dashboard_link": False},
      )
      spend.add(len(text.split()) * USD_PER_WORD)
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
          return {
            "status": "done",
            "fraction_ai": float(state.get("fraction_ai") or 0),
            "fraction_assisted": float(state.get("fraction_ai_assisted") or 0),
            "fraction_human": float(state.get("fraction_human") or 0),
            "verdict": str(state.get("prediction_short", "")),
            "version": str(state.get("version", "")),
          }

      return {
        "status": "failed",
        "reason": "The detector did not reply before the deadline.",
      }
    except OverBudgetError:
      raise
    except RuntimeError as error:
      return {"status": "failed", "reason": str(error)}
