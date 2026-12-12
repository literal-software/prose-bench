#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Test adapters that do not call a model.

``FakeAnthropic`` and ``FakeOpenAI`` are the real adapters with a fake
SDK client. The fake client records each request and returns a fixed
reply in the format of its API. ``Echo`` is a custom adapter without a
model.

  python -m adapters --adapter tests.fakes:FakeOpenAI --model fake
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

from types import SimpleNamespace
from typing import ClassVar, cast

from anthropic import Anthropic
from openai import OpenAI

from adapters.anthropic_adapter import AnthropicAdapter
from adapters.base_adapter import Adapter, Reply
from adapters.openai_adapter import OpenAIAdapter
from bench.common import Json

ANTHROPIC_TEXT = "A reply from the fake Anthropic API."
OPENAI_TEXT = "A reply from the fake OpenAI API."
TOKENS_IN = 1000
TOKENS_OUT = 500


class FakeAnthropicClient:
  """A client with the one method that the Anthropic adapter calls."""

  def __init__(self, requests: list[Json]) -> None:
    self.requests = requests
    self.messages = self

  def create(self, **request: object) -> SimpleNamespace:
    """Records the request and returns a reply with two blocks."""
    self.requests.append(request)

    return SimpleNamespace(
      content=[
        SimpleNamespace(type="thinking", thinking="Not part of the text."),
        SimpleNamespace(type="text", text=f" {ANTHROPIC_TEXT} "),
      ],
      usage=SimpleNamespace(
        input_tokens=TOKENS_IN // 2,
        cache_creation_input_tokens=None,
        cache_read_input_tokens=TOKENS_IN // 2,
        output_tokens=TOKENS_OUT,
      ),
    )


class FakeOpenAIClient:
  """A client with the one method that the OpenAI adapter calls."""

  def __init__(self, requests: list[Json]) -> None:
    self.requests = requests
    self.chat = self
    self.completions = self

  def create(self, **request: object) -> SimpleNamespace:
    """Records the request and returns a reply with one choice."""
    self.requests.append(request)
    message = SimpleNamespace(content=f" {OPENAI_TEXT} ")

    return SimpleNamespace(
      choices=[SimpleNamespace(message=message)],
      usage=SimpleNamespace(
        prompt_tokens=TOKENS_IN,
        completion_tokens=TOKENS_OUT,
      ),
    )


class FakeAnthropic(AnthropicAdapter):
  """The Anthropic adapter with a fake client."""

  requests: ClassVar[list[Json]] = []

  def client(self) -> Anthropic:
    """A fake client that records requests in ``requests``."""
    return cast(Anthropic, FakeAnthropicClient(self.requests))


class FakeOpenAI(OpenAIAdapter):
  """The OpenAI adapter with a fake client."""

  requests: ClassVar[list[Json]] = []

  def client(self) -> OpenAI:
    """A fake client that records requests in ``requests``."""
    return cast(OpenAI, FakeOpenAIClient(self.requests))


class Echo(Adapter):
  """A custom adapter that returns the last line of its prompt."""

  def generate(self, prompt: str) -> Reply:
    """The last line of the prompt, with a fixed cost."""
    return Reply(prompt.splitlines()[-1], 0.25)


class NotAnAdapter:
  """A class that ``--adapter`` must refuse."""
