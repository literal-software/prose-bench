#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Run one adapter for one task.

  python -m adapters --adapter anthropic --model claude-opus-5-5
  python -m adapters --adapter openai --model <model>
  python -m adapters --adapter my_package.my_module:MyAdapter

``--adapter`` takes a name from ``ADAPTERS`` or the location of a
custom adapter, written as ``module:Class``. The other options are
those of the selected adapter. Add ``--help`` to list them.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import argparse
import importlib
import sys

from adapters.base_adapter import Adapter

ADAPTERS = {
  "anthropic": "adapters.anthropic_adapter:AnthropicAdapter",
  "openai": "adapters.openai_adapter:OpenAIAdapter",
}


def load(name: str) -> type[Adapter]:
  """
  The adapter class for a name or a ``module:Class`` location.

  The module is imported only when it is selected, so the SDK of one
  API is not required to use a different one.
  """
  # Look up a built-in name. Any other value is a location.
  module_name, _, class_name = ADAPTERS.get(name, name).partition(":")

  if not class_name:
    known = ", ".join(sorted(ADAPTERS))
    raise SystemExit(
      f"{name!r} is not a known adapter. Use one of: {known}, or module:Class."
    )

  # Import the module and check the class.
  found = getattr(importlib.import_module(module_name), class_name)

  if not (isinstance(found, type) and issubclass(found, Adapter)):
    raise SystemExit(f"{class_name} is not a subclass of Adapter.")

  return found


def main(argv: list[str]) -> int:
  """Runs the command."""
  # Read only --adapter here. The other options go to the adapter.
  parser = argparse.ArgumentParser(add_help=False)
  parser.add_argument("--adapter", required=True)
  chosen, rest = parser.parse_known_args(argv)
  prog = f"python -m adapters --adapter {chosen.adapter}"

  return load(chosen.adapter)(rest, prog).run()


if __name__ == "__main__":
  sys.exit(main(sys.argv[1:]))
