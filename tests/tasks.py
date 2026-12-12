#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
One small task for each track.

Each task has the format that an adapter reads on stdin.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

from bench.common import Json

SAMPLES = ["First piece.", "Second piece.", "Third piece."]

TASKS: dict[str, Json] = {
  "compose": {
    "id": "compose-test",
    "track": "compose",
    "genre": "essay",
    "input": {
      "samples": SAMPLES,
      "brief": "Describe a walk to the harbor.",
      "target_words": 300,
    },
  },
  "develop": {
    "id": "develop-test",
    "track": "develop",
    "genre": "blog",
    "input": {
      "samples": SAMPLES,
      "notes": ["The boat was late.", "Nobody minded."],
      "target_words": 300,
    },
  },
  "edit": {
    "id": "edit-test",
    "track": "edit",
    "genre": "news",
    "input": {
      "passage": "The council met on Tuesday.",
      "operation": "tighten",
    },
  },
  "continue": {
    "id": "continue-test",
    "track": "continue",
    "genre": "fiction",
    "input": {
      "opening": "The door was already open.",
      "target_words": 250,
    },
  },
}

# The last line of the plain prompt for each task. The ``Echo`` adapter
# returns this line.
LAST_LINES = {
  "compose": "Describe a walk to the harbor.",
  "develop": "- Nobody minded.",
  "edit": "The council met on Tuesday.",
  "continue": "The door was already open.",
}
