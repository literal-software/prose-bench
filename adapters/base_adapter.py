#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
The base classes for adapters.

An adapter is run by ``python -m adapters``. One task is read as JSON
from stdin, and the reply is printed to stdout as
``{"text": "...", "usd": 0.01}``.

``Adapter`` is the base for any system. A subclass writes ``generate``.
``ModelAdapter`` is the base for a model API. It adds the options that
every model takes and calculates the cost of a call.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import argparse
import json
import sys
from dataclasses import dataclass
from typing import Optional

from bench.api import PRICES
from bench.common import Json, summary_of
from bench.env import secret
from bench.systems import bare_prompt


@dataclass
class Reply:
  """The text for one task and the cost of the call in dollars."""

  text: str
  usd: float = 0.0


class Adapter:
  """A system under test, run as a command for one task."""

  def __init__(self, argv: list[str], prog: Optional[str] = None) -> None:
    parser = argparse.ArgumentParser(
      prog=prog,
      description=summary_of(type(self).__doc__),
    )
    self.options(parser)
    self.args = parser.parse_args(argv)

  def options(self, parser: argparse.ArgumentParser) -> None:
    """Adds the command-line options of the adapter."""

  def prompt(self, task: Json) -> str:
    """
    The instruction for a task.

    The default is the plain instruction that a bare model receives.
    """
    return bare_prompt(task)

  def generate(self, prompt: str) -> Reply:
    """The text written by the system for one prompt."""
    raise NotImplementedError("Call the model or the agent here.")

  def run(self) -> int:
    """Reads the task on stdin and prints the reply."""
    task: Json = json.load(sys.stdin)
    reply = self.generate(self.prompt(task))
    print(json.dumps({"text": reply.text.strip(), "usd": reply.usd}))
    return 0


class ModelAdapter(Adapter):
  """
  A model API under test.

  A subclass sets ``key_name`` and writes ``generate``.
  """

  key_name = ""

  def options(self, parser: argparse.ArgumentParser) -> None:
    """Adds the options that every model API takes."""
    parser.add_argument("--model", required=True)
    parser.add_argument("--system", default="", help="a system prompt")
    parser.add_argument("--base-url", help="a different server for the API")

    # The prices, for a model that is not in the price table.
    parser.add_argument(
      "--price-in",
      type=float,
      help="dollars for a million input tokens",
    )
    parser.add_argument(
      "--price-out",
      type=float,
      help="dollars for a million output tokens",
    )

  @property
  def key(self) -> Optional[str]:
    """The API key, from the environment or the dotenv file."""
    return secret(self.key_name)

  def usd(self, tokens_in: int, tokens_out: int) -> float:
    """
    The dollar cost of one reply.

    The prices are taken from ``--price-in`` and ``--price-out``. For
    a model in the price table of the runner, they are optional. For
    any other model without them, the cost is zero.
    """
    # The options are used before the price table.
    listed = PRICES.get(self.args.model, (0.0, 0.0))
    price_in: float = self.args.price_in or listed[0]
    price_out: float = self.args.price_out or listed[1]
    return (tokens_in * price_in + tokens_out * price_out) / 1_000_000
