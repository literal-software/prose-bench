#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Types and small functions shared by the build and the runner.

Tasks, results and API payloads are JSON objects read from files or
from the network. Their values are typed ``Any`` and checked at the
point of use.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import json
from collections.abc import Callable
from typing import Any

Json = dict[str, Any]
System = Callable[[Json], str]


def json_lines(text: str) -> list[Json]:
  """
  The records of a JSON Lines text.

  Records are split at line feeds only. ``str.splitlines`` also splits
  at characters such as U+2028, which can occur inside a text value.
  """
  return [json.loads(line) for line in text.split("\n") if line]


def summary_of(doc: str | None) -> str:
  """The first line of a module's docstring, used as a command's help text."""
  return (doc or "").strip().split("\n")[0]
