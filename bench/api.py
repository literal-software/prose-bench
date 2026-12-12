#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
A small client for the Anthropic Messages API, with a running cost.

Only the standard library is used. The cost of each reply is
calculated from its token counts and added to a ``Spend``. Once the
total reaches the limit, further calls raise an error and nothing is
sent. Error messages give the status and the API error type, and the
request headers are left out.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import json
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from bench.common import Json
from bench.env import redact, secret

URL = "https://api.anthropic.com/v1/messages"
VERSION = "2023-06-01"
TIMEOUT_S = 180
RETRIES = 4
RETRY_STATUSES = {429, 500, 502, 503, 529}

# The price in dollars of one million input tokens and output tokens.
PRICES = {
  "claude-fable-5-2": (8.0, 40.0),
  "claude-opus-5-5": (4.0, 20.0),
  "claude-sonnet-5-5": (2.0, 10.0),
  "claude-haiku-5-5": (0.10, 0.50),
}
UNKNOWN_PRICE = (8.0, 40.0)


class OverBudgetError(RuntimeError):
  """Raised when a call would start after the spending cap is reached."""


@dataclass
class Spend:
  """The dollars spent so far and the cap on them. Threads can share it."""

  cap_usd: float
  usd: float = 0.0
  calls: int = 0
  lock: threading.Lock = field(default_factory=threading.Lock)

  def check(self) -> None:
    """Raises when the cap has already been reached."""
    with self.lock:
      if self.usd >= self.cap_usd:
        raise OverBudgetError(f"spent ${self.usd:.2f} of ${self.cap_usd:.2f}")

  def add(self, usd: float) -> None:
    """Counts one call and adds its cost."""
    with self.lock:
      self.usd += usd
      self.calls += 1


def cost(model: str, usage: Json) -> float:
  """The dollar cost of one reply, priced from its usage block."""
  price_in, price_out = PRICES.get(model, UNKNOWN_PRICE)
  tokens_in = (
    usage.get("input_tokens", 0)
    + usage.get("cache_creation_input_tokens", 0)
    + usage.get("cache_read_input_tokens", 0)
  )
  tokens_out = usage.get("output_tokens", 0)
  return (tokens_in * price_in + tokens_out * price_out) / 1_000_000


# A model can use output tokens to reason before it writes its answer.
# If the limit is too small, the reply contains no text. So callers
# use the default limit unless they need a larger one.
def message(
  model: str,
  user: str,
  spend: Spend,
  system: str | None = None,
  max_tokens: int = 4000,
) -> str:
  """Sends one user turn to a model and returns the text of its reply."""
  key = secret("ANTHROPIC_API_KEY")

  if not key:
    raise RuntimeError("ANTHROPIC_API_KEY is not set")

  spend.check()
  body: Json = {
    "model": model,
    "max_tokens": max_tokens,
    "messages": [{"role": "user", "content": user}],
  }

  if system:
    body["system"] = system

  request = urllib.request.Request(
    URL,
    data=json.dumps(body).encode("utf-8"),
    headers={
      "x-api-key": key,
      "anthropic-version": VERSION,
      "content-type": "application/json",
    },
  )
  reply = _send(request)
  spend.add(cost(model, reply.get("usage", {})))

  text = "".join(
    block.get("text", "")
    for block in reply.get("content", [])
    if block.get("type") == "text"
  ).strip()

  if not text:
    reason = reply.get("stop_reason", "unknown")
    raise RuntimeError(f"The model returned no text. Stop reason: {reason}.")

  return text


def _send(request: urllib.request.Request) -> Json:
  """
  Sends a request and retries when the API is overloaded.

  Any other failure is raised without the request headers.
  """
  for attempt in range(RETRIES + 1):
    try:
      with urllib.request.urlopen(request, timeout=TIMEOUT_S) as reply:
        return json.load(reply)
    except urllib.error.HTTPError as error:
      status = error.code
      detail = _error_type(error)

      if status in RETRY_STATUSES and attempt < RETRIES:
        time.sleep(2**attempt * 2)
        continue

      raise RuntimeError(
        f"The model API returned status {status} ({detail})."
      ) from None
    except (urllib.error.URLError, TimeoutError) as error:
      if attempt < RETRIES:
        time.sleep(2**attempt * 2)
        continue

      raise RuntimeError(
        f"The client cannot connect to the model API: {redact(str(error))}"
      ) from None

  raise RuntimeError("The model API failed on each attempt.")


def _error_type(error: urllib.error.HTTPError) -> str:
  try:
    payload = json.load(error)
    return redact(str(payload.get("error", {}).get("type", "unknown")))
  except (ValueError, OSError):
    return "unknown"


def parse_json(text: str) -> Json:
  """The first JSON object found in a model's reply."""
  start = text.find("{")
  end = text.rfind("}")

  if start < 0 or end <= start:
    raise ValueError("The reply does not contain a JSON object.")

  return json.loads(text[start : end + 1])
