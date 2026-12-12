#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Functions for reading API keys without printing them.

A key is read from the process environment. If it is not set there, it
is read from the dotenv file named by ``ENV_FILE``, which defaults to
``.env``. Keys are not printed anywhere in this module. ``redact``
removes key-like strings from log lines and error messages.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import os
import re
from pathlib import Path

KEY_SHAPED = re.compile(r"sk-[A-Za-z0-9_\-]{8,}|[A-Za-z0-9_\-]{32,}")


def secret(name: str) -> str | None:
  """The value of one key, or ``None`` when the key is not set."""
  value = os.environ.get(name)

  if value:
    return value

  path = Path(os.environ.get("ENV_FILE", ".env"))

  if not path.is_file():
    return None

  for line in path.read_text("utf-8").splitlines():
    key, _, rest = line.partition("=")

    if key.strip() == name and rest.strip():
      return rest.strip().strip("\"'")

  return None


def redact(text: str) -> str:
  """A message with every key-shaped string replaced."""
  return KEY_SHAPED.sub("[redacted]", text)
