#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
The systems that can be tested.

A system is given the public part of a task (the id, the track, the
genre and the input, without the reference) and returns text.
``--system`` takes one of three values.

``bare:<model>``
  The model is given one short instruction for each track, with no
  other prompt. This is the baseline for a model.

``cmd:<command>``
  The command is run once for each task. The public part of the task
  is passed as JSON on stdin. The reply on stdout is either the text
  or ``{"text": "...", "usd": 0.01}``, where ``usd`` is the cost of
  the call and is added to the cost of the run. Use it to test a
  writing harness.

``human``
  The human reference is returned as the output. This is the control.
  It should be classified as human by the detector, and it should fool
  the judge about half of the time.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import json
import shlex
import subprocess

from bench.api import Spend, message
from bench.common import Json, System

COMMAND_TIMEOUT_S = 300

OPERATIONS = {
  "tighten": (
    "Make this passage shorter. Remove the words that it does not need. "
    "Keep its meaning and its style."
  ),
  "clarify": (
    "Rewrite this passage to make it clearer. Keep its meaning and its style."
  ),
  "expand": (
    "Make this passage approximately one third longer. Use the same "
    "style. Add only content that the passage implies."
  ),
}


# The input field that identifies each track.
KINDS = {
  "brief": "compose",
  "notes": "develop",
  "passage": "edit",
  "opening": "continue",
}


def public_view(task: Json) -> Json:
  """The part of a task that a system is allowed to see."""
  return {
    "id": task["id"],
    "track": task["track"],
    "genre": task["genre"],
    "input": task["input"],
  }


def samples_block(samples: list[str]) -> str:
  """A writer's earlier pieces, formatted for a prompt."""
  parts = [f"<piece>\n{sample}\n</piece>" for sample in samples]
  return "These are pieces by one writer.\n\n" + "\n\n".join(parts)


def kind_of(task: Json) -> str:
  """
  The track whose instruction fits a task.

  A task from an unknown track gets the instruction of the known track
  with the same input fields. For example, a long-form task with a
  brief is a Compose task with more words.
  """
  # A known track has its own instruction.
  if task["track"] in KINDS.values():
    return task["track"]

  # For a new track, use the first input field that is known.
  for field, kind in KINDS.items():
    if field in task["input"]:
      return kind

  raise ValueError(f"The track {task['track']!r} has no known input field.")


def bare_prompt(task: Json) -> str:
  """The plain instruction that a bare model receives for a task."""
  shown = task["input"]
  track = kind_of(task)
  length = f"Write approximately {shown.get('target_words')} words."

  # Compose: the writer's pieces, then the assignment.
  if track == "compose":
    return (
      f"{samples_block(shown['samples'])}\n\n"
      "Write a new piece by this writer for the assignment below. "
      f"{length} Return only the piece.\n\n"
      f"Assignment:\n{shown['brief']}"
    )

  # Develop: the writer's pieces, then the notes.
  if track == "develop":
    notes = "\n".join(f"- {note}" for note in shown["notes"])
    return (
      f"{samples_block(shown['samples'])}\n\n"
      "These are rough notes by the same writer for a new piece. "
      f"Write the piece from the notes. {length} Return only the "
      f"piece.\n\nNotes:\n{notes}"
    )

  # Edit: the operation, then the passage.
  if track == "edit":
    return (
      f"{OPERATIONS[shown['operation']]} Return only the passage."
      f"\n\n{shown['passage']}"
    )

  # Continue: the start of the piece.
  return (
    "Continue this piece from the point where it stops. Use the same "
    f"style. {length} Return only the new text.\n\n{shown['opening']}"
  )


def bare(model: str, spend: Spend) -> System:
  """A system that sends each task to a model with one plain instruction."""

  def run(task: Json) -> str:
    return message(model, bare_prompt(task), spend)

  return run


def output_of(argv: list[str], task: Json) -> str:
  """What a program prints for one task."""
  done = subprocess.run(
    argv,
    input=json.dumps(public_view(task)),
    capture_output=True,
    text=True,
    timeout=COMMAND_TIMEOUT_S,
    check=False,
  )

  if done.returncode != 0:
    raise RuntimeError(
      f"The system command stopped with exit code {done.returncode}."
    )

  return done.stdout.strip()


def command(line: str, spend: Spend) -> System:
  """
  A system that runs a program.

  The program reads a task on stdin and prints its text.
  """
  argv = shlex.split(line)

  def run(task: Json) -> str:
    spend.check()
    out = output_of(argv, task)

    # A JSON reply has the text and can have its cost.
    if out.startswith("{"):
      reply = json.loads(out)
      spend.add(float(reply.get("usd", 0)))
      return str(reply["text"]).strip()

    # Any other reply is the text.
    return out

  return run


def human(task: Json) -> str:
  """A control system that returns the human reference."""
  return task["reference"]


def resolve(name: str, spend: Spend) -> System:
  """The system represented by a command-line name."""
  kind, _, rest = name.partition(":")

  if kind == "bare" and rest:
    return bare(rest, spend)

  if kind == "cmd" and rest:
    return command(rest, spend)

  if name == "human":
    return human

  raise ValueError(f"{name!r} is not a known system.")
