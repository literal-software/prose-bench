#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
An example adapter that connects a model or an agent to the benchmark.

  python -m bench.run --system "cmd:python -m examples.adapter" --label mine

One task is read as JSON from stdin, and the text for that task is
printed to stdout. Replace the body of ``generate`` with a call to the
model or the agent under test.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import json
import sys
from typing import Any

from bench.systems import bare_prompt


def generate(prompt: str) -> str:
  """The text written by the model or the agent under test."""
  raise NotImplementedError("Call the model or the agent here.")


def main() -> int:
  """Runs the command."""
  task: dict[str, Any] = json.load(sys.stdin)
  prompt = bare_prompt(task)
  print(generate(prompt))
  return 0


if __name__ == "__main__":
  sys.exit(main())
