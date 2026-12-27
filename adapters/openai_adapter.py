#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
An adapter for any API in the OpenAI Chat Completions format.

  --system "cmd:python -m adapters --adapter openai --model <model>"

The official SDK is used: ``pip install openai``. The key is read
from ``OPENAI_API_KEY``. ``--base-url`` selects a different provider
or a local server.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

from openai import OpenAI
from openai.types.chat import ChatCompletionMessageParam

from adapters.base_adapter import ModelAdapter, Reply


class OpenAIAdapter(ModelAdapter):
  """A model behind an API in the OpenAI Chat Completions format."""

  key_name = "OPENAI_API_KEY"

  def client(self) -> OpenAI:
    """The SDK client. A test replaces it with a fake."""
    return OpenAI(api_key=self.key, base_url=self.args.base_url)

  def generate(self, prompt: str) -> Reply:
    """Sends the prompt as one user turn."""
    messages: list[ChatCompletionMessageParam] = [
      {"role": "user", "content": prompt},
    ]

    # This API takes the system prompt as the first message.
    if self.args.system:
      messages.insert(0, {"role": "system", "content": self.args.system})

    reply = self.client().chat.completions.create(
      model=self.args.model,
      messages=messages,
    )
    text = reply.choices[0].message.content or ""
    used = reply.usage

    # Some servers do not report the tokens, so the cost is unknown.
    if not used:
      return Reply(text)

    return Reply(text, self.usd(used.prompt_tokens, used.completion_tokens))
