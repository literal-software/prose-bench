#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Choose the revisions that can be the reference of an Edit task.

An Edit task asks a system to tighten, clarify or expand a passage. The
reference is the author's own revision of that passage, so the revision
must do that operation to the passage. Most revisions do not: they fix a
spelling, add a link or add a note at the end.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import re
from collections import Counter
from difflib import SequenceMatcher
from typing import Optional

from build.markup import URL
from build.text import (
  SENTENCE_ENDS,
  Edit,
  mostly_prose,
  units,
  word_count,
  words,
)

BEFORE_WORDS = (120, 300)
AFTER_WORDS = (100, 420)
SENTENCES_MIN = 5

# The length of the revision divided by the length of the passage.
TIGHTEN_RATIO = (0.55, 0.9)
CLARIFY_RATIO = (0.85, 1.2)
EXPAND_RATIO = (1.2, 1.6)

# The share of the passage's words that the revision keeps in order.
KEPT_MIN = {"tighten": 0.55, "clarify": 0.6, "expand": 0.8}
# The share of the revision's words that come from the passage. A lower
# share means different content.
TAKEN_MIN = {"tighten": 0.82, "clarify": 0.6, "expand": 0.55}
# The share of the longer text that is different. A smaller change is a
# correction and not an edit.
CHANGED_MIN = 0.1
CLARIFY_CHANGES_MIN = 4
CHANGES_MIN = 3
# The largest share of all changed words in one change. A higher share
# means that one block of text was added or removed.
LARGEST_CHANGE = 0.8

CLARITY_LABELS = {"clarity", "fluency", "coherence", "style"}
CLARITY_LABEL_SHARE = 0.65
CLARITY_NOTE = re.compile(
  r"\bclarif|\bclear(?:er|ly)?\b|\bclarity\b|\brewor|\brephras|\breadab"
  r"|\bwording\b|\brewrit|\brewrot|\bflow\b|\bphrasing\b|\bpolish"
  r"|\bimproved? (?:the )?(?:language|text|explanation|answer|style)"
  r"|\brestructur|\breorgani[sz]|\bcleaned? up\b|\btidi",
  re.IGNORECASE,
)

# A remark about the revision, or to one reader, that a new version of a
# passage would not contain.
REMARK = re.compile(
  r"\b(?:edit(?:ed)?|updated?|eta|addendum|p\.?s)\s*(?:\d+\s*)?[:\-–—(]"
  r"|\bin (?:response|reply|answer) to\b|\bcomments?\b|\b(?:as|like) @?\w+ "
  r"(?:said|says|mentioned|pointed|noted|suggested)|@\w+|\bdownvot|\bupvot"
  r"|\bi(?:'ve| have) (?:edited|updated|added)\b|\bthis (?:answer|question)\b",
  re.IGNORECASE,
)


def in_range(value: float, bounds: tuple[float, float]) -> bool:
  """Whether a value is inside two bounds."""
  return bounds[0] <= value <= bounds[1]


def changes_of(before: str, after: str) -> tuple[float, list[int]]:
  """
  How a revision changed a passage.

  Returns the share of the passage's words that were kept, and the size
  of each change in words.
  """
  # Align the words of the two versions, without their case.
  old = [word.lower() for word in words(before)]
  new = [word.lower() for word in words(after)]
  matcher = SequenceMatcher(None, old, new, autojunk=False)

  # Count the words that are in both versions.
  kept = sum(block.size for block in matcher.get_matching_blocks())

  # The size of a change is the longer of its two sides.
  sizes = [
    max(old_end - old_start, new_end - new_start)
    for tag, old_start, old_end, new_start, new_end in matcher.get_opcodes()
    if tag != "equal"
  ]
  return kept / max(len(old), 1), sizes


def clarity_is_stated(edit: Edit) -> bool:
  """Whether the author or an annotator says that the edit is for clarity."""
  # Use the annotator's labels when the source has them.
  if edit.labels:
    counts = Counter(edit.labels)
    clear = sum(counts[label] for label in CLARITY_LABELS)
    return clear / len(edit.labels) >= CLARITY_LABEL_SHARE

  # Use the author's note when there are no labels.
  return CLARITY_NOTE.search(edit.note) is not None


def is_passage(text: str, bounds: tuple[int, int]) -> bool:
  """Whether a text is a passage of prose of the right length."""
  return (
    in_range(word_count(text), bounds)
    and len(units(text)) >= SENTENCES_MIN
    and text.rstrip().endswith(SENTENCE_ENDS)
    and mostly_prose(text)
    and not URL.search(text)
    and "**" not in text
  )


def adds_remark(edit: Edit) -> bool:
  """Whether the revision has a remark about the text and not of it."""
  return (
    REMARK.search(edit.after) is not None
    or REMARK.search(edit.before) is not None
  )


def likely_operation(ratio: float, stated: bool) -> Optional[str]:
  """The operation that fits a change in length, before the other checks."""
  # A stated purpose has priority, because the length ranges overlap.
  if in_range(ratio, CLARIFY_RATIO) and stated:
    return "clarify"

  if in_range(ratio, TIGHTEN_RATIO):
    return "tighten"

  if in_range(ratio, EXPAND_RATIO):
    return "expand"

  return None


def is_real_edit(edit: Edit, operation: str, ratio: float) -> bool:
  """Whether a revision keeps its content and changes it in many places."""
  kept, sizes = changes_of(edit.before, edit.after)
  longest = max(word_count(edit.before), word_count(edit.after))
  fewest = CLARIFY_CHANGES_MIN if operation == "clarify" else CHANGES_MIN

  return (
    kept >= KEPT_MIN[operation]
    and kept / ratio >= TAKEN_MIN[operation]
    and len(sizes) >= fewest
    and sum(sizes) / longest >= CHANGED_MIN
    and max(sizes) / sum(sizes) <= LARGEST_CHANGE
  )


def operation_of(edit: Edit) -> Optional[str]:
  """
  The operation that a revision does, or ``None`` when it is not clear.

  The operation comes from the author's note or the annotator's labels
  for ``clarify``, and from the change in length for the other two.
  """
  # Both versions must be passages of prose with no remarks.
  passages = is_passage(edit.before, BEFORE_WORDS) and is_passage(
    edit.after, AFTER_WORDS
  )

  if not passages or adds_remark(edit):
    return None

  # Find the operation from the length and the stated purpose.
  ratio = word_count(edit.after) / word_count(edit.before)
  operation = likely_operation(ratio, clarity_is_stated(edit))

  # Compare the words only when there is an operation, because the
  # comparison is slow.
  if operation is None or not is_real_edit(edit, operation, ratio):
    return None

  return operation
