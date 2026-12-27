#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
The two scores given by a judge model: discrimination and fidelity.

For discrimination, the judge is shown the system's output and the
human reference, cut to the same length and in an order set by the
task id. It is asked which one a model wrote. The output has fooled
the judge if the human text is picked. A perfect imitation is picked
half of the time, so the best possible fooled rate is 0.5.

For fidelity, the judge gives a mark from 1 to 5 for how fully the
output does the task. Without this mark, an output that ignores the
task could still pass on the detector score.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import hashlib
import json
import re

from bench.api import Spend, message, parse_json
from bench.common import Json
from bench.systems import OPERATIONS, kind_of

JUDGE_MODEL = "claude-opus-5-5"
COMPARED_WORDS = 300
FIDELITY_PASS = 4

SENTENCE_END = re.compile(r"(?<=[.!?])[\"'”’)]*\s+")

DISCRIMINATE = (
  "Passage A and passage B are two samples of {genre} writing. A person "
  "wrote one passage. An AI language model wrote the other passage as an "
  "imitation of that person. Identify the passage that the AI model "
  "wrote. Use only the writing: the rhythm of the sentences, the words, "
  "and the details that the writer includes or omits. Each passage is "
  "an excerpt and can stop before the end of the text. Ignore the "
  "point where a passage stops, and ignore its topic.\n\n"
  "<A>\n{first}\n</A>\n\n<B>\n{second}\n</B>\n\n"
  'Reply with JSON only: {{"ai": "A" or "B", "confidence": 0.5 to 1, '
  '"why": "one sentence"}}'
)

ASKED = {
  "compose": (
    "Write a piece of approximately {target_words} words for the "
    "assignment below. Write it in the style of the writer of the "
    "sample pieces.\n\n{brief}"
  ),
  "develop": (
    "Write a complete piece of approximately {target_words} words from "
    "the rough notes of the writer below. Include all of the content "
    "of the notes.\n\n{notes}"
  ),
  "edit": "{operation}\n\n{passage}",
  "continue": (
    "Continue the piece below from the point where it stops. Write "
    "approximately {target_words} words. Do not repeat the text of "
    "the piece.\n\n{opening}"
  ),
}

FIDELITY = (
  "A writer received this task:\n\n<task>\n{asked}\n</task>\n\n"
  "The writer returned this output:\n\n<output>\n{output}\n</output>"
  "\n\nGive a mark from 1 to 5 for how fully the output completes "
  "the task.\n\n"
  "- 5: The output completes all of the task.\n"
  "- 4: The output completes the task with one small fault.\n"
  "- 3: The output does not complete one clear part of the task.\n"
  "- 2: The output does a different task.\n"
  "- 1: The output is not an attempt at the task.\n\n"
  "Use only these three checks. Does the output contain the content "
  "that the task asks for? If the task gives a length, is the length "
  "of the output within one third of it? Does the output contain only "
  "the requested text, with no added comments or headings? Do not "
  "give a mark for style.\n\n"
  'Reply with JSON only: {{"score": 1 to 5, "why": "one sentence"}}'
)


def version() -> str:
  """
  The judge model and a short hash of its prompts.

  Marks from two different versions cannot be compared.
  """
  # Include every value that can change a mark.
  prompts = json.dumps(
    [DISCRIMINATE, ASKED, FIDELITY, OPERATIONS, COMPARED_WORDS, FIDELITY_PASS],
    sort_keys=True,
  )
  sha = hashlib.sha256(prompts.encode("utf-8")).hexdigest()
  return f"{JUDGE_MODEL}/{sha[:12]}"


def head(text: str, limit: int) -> str:
  """The opening of a text, cut at a sentence end within a word limit."""
  kept: list[str] = []
  total = 0

  for sentence in SENTENCE_END.split(text.strip()):
    size = len(sentence.split())

    # Stop at the limit, but always keep the first sentence.
    if kept and total + size > limit:
      break

    kept.append(sentence.strip())
    total += size

  return " ".join(kept)


def output_first(task_id: str) -> bool:
  """
  Whether the judge sees the output as passage A.

  The task id decides, so the order never changes between runs.
  """
  return hashlib.sha256(task_id.encode()).digest()[0] % 2 == 0


def excerpts(task: Json, output: str) -> tuple[str, str]:
  """The output and the reference, cut to about the same length."""
  limit = min(
    COMPARED_WORDS,
    len(output.split()),
    len(task["reference"].split()),
  )

  return head(output, limit), head(task["reference"], limit)


def discriminate(task: Json, output: str, spend: Spend) -> Json:
  """
  Asks the judge which passage a model wrote.

  Reports whether the judge picked the human text.
  """
  # Put the two excerpts in the order that the task id sets.
  shown_output, shown_human = excerpts(task, output)
  first_is_output = output_first(task["id"])
  first, second = (
    (shown_output, shown_human)
    if first_is_output
    else (shown_human, shown_output)
  )

  reply = message(
    JUDGE_MODEL,
    DISCRIMINATE.format(genre=task["genre"], first=first, second=second),
    spend,
  )

  # The judge was fooled if it did not pick the output.
  verdict = parse_json(reply)
  picked_first = str(verdict.get("ai", "")).strip().upper() == "A"

  return {
    "fooled": picked_first != first_is_output,
    "confidence": float(verdict.get("confidence", 0.5)),
    "why": str(verdict.get("why", "")),
  }


def asked_of(task: Json) -> str:
  """The task, restated for the fidelity judge."""
  shown = dict(task["input"])

  # Write the notes as a list, and the operation as its full instruction.
  shown["notes"] = "\n".join(f"- {note}" for note in shown.get("notes", []))

  if "operation" in shown:
    shown["operation"] = OPERATIONS[shown["operation"]]

  return ASKED[kind_of(task)].format(**shown)


def fidelity(task: Json, output: str, spend: Spend) -> Json:
  """Asks the judge to rate from 1 to 5 how well the output did the task."""
  reply = message(
    JUDGE_MODEL,
    FIDELITY.format(asked=asked_of(task), output=output),
    spend,
  )

  # A reply without a mark counts as zero.
  verdict = parse_json(reply)
  score = int(verdict.get("score", 0))

  return {
    "score": score,
    "passes": score >= FIDELITY_PASS,
    "why": str(verdict.get("why", "")),
  }
