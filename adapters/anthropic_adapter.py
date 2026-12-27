#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
An adapter for the Anthropic Messages API.

  --system "cmd:python -m adapters --adapter anthropic --model <model>"

The official SDK is used: ``pip install anthropic``. The key is read
from ``ANTHROPIC_API_KEY``.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import argparse

from anthropic import Anthropic

from adapters.base_adapter import ModelAdapter, Reply


class AnthropicAdapter(ModelAdapter):
  """A model behind the Anthropic Messages API."""

  key_name = "ANTHROPIC_API_KEY"

  def options(self, parser: argparse.ArgumentParser) -> None:
    """Adds the output limit, which this API requires."""
    super().options(parser)
    parser.add_argument("--max-tokens", type=int, default=4000)

  def client(self) -> Anthropic:
    """The SDK client. A test replaces it with a fake."""
    return Anthropic(api_key=self.key, base_url=self.args.base_url)

  def generate(self, prompt: str) -> Reply:
    """Sends the prompt as one user turn."""
    reply = self.client().messages.create(
      model=self.args.model,
      max_tokens=self.args.max_tokens,
      system=self.args.system,
      messages=[{"role": "user", "content": prompt}],
    )

    # Keep only the text blocks.
    text = "".join(
      block.text for block in reply.content if block.type == "text"
    )

    # Count cached tokens as input.
    used = reply.usage
    tokens_in = (
      used.input_tokens
      + (used.cache_creation_input_tokens or 0)
      + (used.cache_read_input_tokens or 0)
    )
    return Reply(text, self.usd(tokens_in, used.output_tokens))
