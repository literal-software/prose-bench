#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Loader for Python Enhancement Proposals (PEPs) by one author.

https://github.com/python/peps, at the last commit of 2021. A PEP is a
technical document that proposes or records a change to Python. Only a
PEP that has a statement that it is in the public domain is used.

Code blocks, lists, tables, headings and the reference section are
removed.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import re
import textwrap
import zipfile
from collections.abc import Iterator
from pathlib import Path

from build.markup import URL
from build.text import (
  SENTENCE_ENDS,
  Doc,
  mostly_prose,
  normalise,
  word_count,
)

ARCHIVE = "peps.zip"
LICENCE = "Public domain"
YEAR_LAST = 2021

NAME = re.compile(r"/pep-(\d{4})\.(?:txt|rst)$")
AUTHOR = re.compile(r"^Author:[ \t]*(.*(?:\n[ \t]+.*)*)", re.MULTILINE)
CREATED = re.compile(r"^Created:.*?(\d{4})\s*$", re.MULTILINE)
PUBLIC_DOMAIN = re.compile(r"public\s+domain", re.IGNORECASE)
NAME_IN_BRACKETS = re.compile(r"\S+@\S+\s+\((.+)\)")
ADDRESS = re.compile(r"\s*<[^>]*>")
TAIL = re.compile(
  r"^(?:References(?: and Footnotes)?|Footnotes|Copyright)[ \t]*$",
  re.MULTILINE | re.IGNORECASE,
)
BLOCK = re.compile(r"\n[ \t]*\n+")
LIST_ITEM = re.compile(r"^(?:[-*+]|\(?\w{1,2}[.)]|\.\.|\||>>>)(?:\s|$)")
ROLE = re.compile(r":[a-z:]+:`([^`<]+?)(?:\s*<[^>]*>)?`")
QUOTED = re.compile(r"``?([^`]+?)(?:\s*<[^>`]*>)?``?_{0,2}")
FOOTNOTE = re.compile(r"\s*\[(?:#[\w-]*|\d+|\w+)\]_?")
# A term with its definition on the next line, further to the right.
DEFINITION = re.compile(r"^\S[^\n]*\n[ \t]+\S")
# A sentence whose end was a link or a footnote mark.
CUT_SENTENCE = re.compile(
  r"(?:[:,]|\b(?:at|in|by|see|from|on|and|the|of|to))\s*\.(?=\s|$)",
  re.IGNORECASE,
)
SPACE_BEFORE = re.compile(r"\s+([,.;:!?)])(?=\s|$)")
STRONG = re.compile(r"\*{1,2}(\S(?:.*?\S)?)\*{1,2}")

# The spellings of one name in the headers.
SAME_PERSON = {
  "Martin v. Löwis": "Martin von Löwis",
  "Andrew Kuchling": "A.M. Kuchling",
}
TEXT_MIN_WORDS = 300
TEXT_MAX_WORDS = 9000


def sole_author(text: str) -> str | None:
  """The name of the author, or ``None`` when there are several."""
  match = AUTHOR.search(text)

  if match is None or "," in match.group(1) or "\n" in match.group(1):
    return None

  field = match.group(1).strip()
  bracketed = NAME_IN_BRACKETS.fullmatch(field)
  name = bracketed.group(1) if bracketed else ADDRESS.sub("", field)
  name = name.strip()
  return SAME_PERSON.get(name, name) if " " in name else None


def body_of(text: str) -> str:
  """The paragraphs of a PEP, without its header, code and references."""
  body = text.replace("\r\n", "\n").replace("\f", "\n").partition("\n\n")[2]
  tail = TAIL.search(textwrap.dedent(body))
  body = textwrap.dedent(body)[: tail.start() if tail else None]
  indent = "    " if re.search(r"^Abstract\n\n    \S", body, re.M) else ""
  kept: list[str] = []

  for block in BLOCK.split(body):
    if not block.startswith(indent):
      continue

    block = textwrap.dedent(block) if indent else block
    marked = LIST_ITEM.match(block) or DEFINITION.match(block)

    if block[:1].isspace() or marked:
      continue

    part = SPACE_BEFORE.sub(r"\1", plain(block)).rstrip()
    broken = CUT_SENTENCE.search(part) or URL.search(part) or "<" in part

    if part.endswith(SENTENCE_ENDS) and not broken:
      kept.append(part)

  return normalise("\n\n".join(kept))


def plain(block: str) -> str:
  """A paragraph without reStructuredText marks."""
  block = ROLE.sub(r"\1", block)
  block = QUOTED.sub(r"\1", block)
  block = FOOTNOTE.sub("", block)
  return STRONG.sub(r"\1", block)


def load(raw: Path) -> Iterator[Doc]:
  """The prose of each public-domain PEP with one author."""
  with zipfile.ZipFile(raw / ARCHIVE) as archive:
    for name in sorted(archive.namelist()):
      match = NAME.search(name)

      if match is None:
        continue

      text = archive.read(name).decode("utf-8", "replace")
      author = sole_author(text)
      created = CREATED.search(text)

      if author is None or created is None or not PUBLIC_DOMAIN.search(text):
        continue

      prose = body_of(text)
      in_range = TEXT_MIN_WORDS <= word_count(prose) <= TEXT_MAX_WORDS

      if not in_range or not mostly_prose(prose):
        continue

      number = match.group(1)

      yield Doc(
        source="peps",
        doc_id=f"pep-{number}",
        author=author,
        genre="technical",
        text=prose,
        licence=LICENCE,
        shippable=True,
        year=min(int(created.group(1)), YEAR_LAST),
        credit=f"{author}, https://peps.python.org/pep-{number}/",
      )
