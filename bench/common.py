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

import hashlib
import json
from collections.abc import Callable
from typing import Any, Optional

Json = dict[str, Any]
System = Callable[[Json], str]


def json_lines(text: str) -> list[Json]:
  """
  The records of a JSON Lines text.

  Records are split at line feeds only. ``str.splitlines`` also splits
  at characters such as U+2028, which can occur inside a text value.
  """
  return [json.loads(line) for line in text.split("\n") if line]


def content_hash(task: Json) -> str:
  """
  The sha256 of a task's input and reference together.

  The value is the same as ``sha256`` in ``refs.jsonl``. Results are
  matched by this hash because an id can get new content when the set
  is built again.
  """
  # Sort the keys, so the same content always gives the same text.
  content = {"input": task["input"], "reference": task["reference"]}
  text = json.dumps(content, sort_keys=True, ensure_ascii=False)
  return hashlib.sha256(text.encode("utf-8")).hexdigest()


def summary_of(doc: Optional[str]) -> str:
  """The first line of a module's docstring, used as a command's help text."""
  return (doc or "").strip().split("\n")[0]
