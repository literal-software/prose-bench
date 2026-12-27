#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
A second detector that runs on this computer: the Fakespot classifier.

The model is a RoBERTa classifier with open weights. It was trained by
Fakespot to separate generated text from human text. See
https://huggingface.co/fakespot-ai/roberta-base-ai-text-detection-v1.

A text gets one probability, which is not the share of the text that
is generated. So ``fraction_ai`` is 1 when the probability is at or
above ``LIMIT``, and 0 below it. The probability is stored as
``score``. ``LIMIT`` is the default of the model and is not adjusted
to the task set.

The packages are optional. Install them with ``make setup-local``. The
model is downloaded from Hugging Face on the first use.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import importlib
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any, Optional

from bench.api import Spend
from bench.common import Json
from bench.score.detector import Detector

MODEL = "fakespot-ai/roberta-base-ai-text-detection-v1"
REVISION = "f9cdb14d1f8b105f597d80fa7b56f20c6ea0e9db"
VERSION = f"{MODEL}@{REVISION[:7]}"
GENERATED = "AI"
LIMIT = 0.5
MAX_TOKENS = 512

Scorer = Callable[[str], float]


def _packages() -> tuple[Any, Any]:
  try:
    return (
      importlib.import_module("torch"),
      importlib.import_module("transformers"),
    )
  except ImportError:
    raise RuntimeError(
      "The packages for the local detector are not installed. "
      "Run make setup-local."
    ) from None


def load_scorer() -> Scorer:
  """Loads the model and returns the function that scores a text."""
  torch, transformers = _packages()

  # Load a fixed revision, so that the results do not change.
  tokenizer = transformers.AutoTokenizer.from_pretrained(
    MODEL,
    revision=REVISION,
  )
  model = transformers.AutoModelForSequenceClassification.from_pretrained(
    MODEL,
    revision=REVISION,
  ).eval()

  # The model has one output for each label. Find the one for generated text.
  column = model.config.label2id[GENERATED]

  def score(text: str) -> float:
    tokens = tokenizer(
      text,
      return_tensors="pt",
      truncation=True,
      max_length=MAX_TOKENS,
    )

    with torch.inference_mode():
      return float(model(**tokens).logits.softmax(-1)[0, column])

  return score


class Fakespot(Detector):
  """
  The Fakespot classifier, on the processor of this computer.

  The model is loaded for the first text that is not in the cache.
  Texts are scored one at a time.
  """

  name = "fakespot"

  def __init__(
    self,
    cache: Optional[Path] = None,
    load: Callable[[], Scorer] = load_scorer,
  ) -> None:
    super().__init__(cache)
    self.load = load
    self.scorer: Optional[Scorer] = None
    self.model_lock = threading.Lock()

  def cached(self) -> dict[str, Json]:
    """The stored results of the current model."""
    return {
      sha: entry
      for sha, entry in super().cached().items()
      if entry.get("version") == VERSION
    }

  def classify(self, text: str, spend: Spend) -> Json:  # noqa: ARG002
    """Scores one excerpt. There is no cost."""
    try:
      # Load the model on the first call, then score one text at a time.
      with self.model_lock:
        self.scorer = self.scorer or self.load()
        score = self.scorer(text)
    except (OSError, RuntimeError) as error:
      return {"status": "failed", "reason": str(error)}

    # Report a yes or no as the share, and keep the probability.
    return {
      "status": "done",
      "fraction_ai": float(score >= LIMIT),
      "score": round(score, 4),
      "version": VERSION,
    }
