#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
A template for an adapter. Copy it to test a new model or agent.

  --system "cmd:python -m adapters --adapter adapters.example:Example"

Replace the body of ``generate`` with a call to the model or the agent
under test.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

from adapters.base_adapter import Adapter, Reply


class Example(Adapter):
  """A system that is not connected to a model yet."""

  def generate(self, prompt: str) -> Reply:
    """The text written by the model or the agent under test."""
    raise NotImplementedError("Call the model or the agent here.")
