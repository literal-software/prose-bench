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
from typing import Optional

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


def sole_author(text: str) -> Optional[str]:
  """The name of the author, or ``None`` when there are several."""
  match = AUTHOR.search(text)

  # A comma or a second line means that there are more authors.
  if match is None or "," in match.group(1) or "\n" in match.group(1):
    return None

  # The field is "name <address>" or "address (name)".
  field = match.group(1).strip()
  bracketed = NAME_IN_BRACKETS.fullmatch(field)
  name = bracketed.group(1) if bracketed else ADDRESS.sub("", field)
  name = name.strip()

  # Use one name for a person who signs in two ways.
  return SAME_PERSON.get(name, name) if " " in name else None


def without_ends(text: str) -> str:
  """A PEP without its header, and without the references at its end."""
  text = text.replace("\r\n", "\n").replace("\f", "\n")
  body = textwrap.dedent(text.partition("\n\n")[2])
  tail = TAIL.search(body)
  return body[: tail.start() if tail else None]


def paragraph_of(block: str) -> Optional[str]:
  """The text of a block, or ``None`` when it is not a full paragraph."""
  # Skip code, which is indented, and the items of a list.
  marked = LIST_ITEM.match(block) or DEFINITION.match(block)

  if block[:1].isspace() or marked:
    return None

  # Skip a paragraph with a link, markup or a sentence that is cut.
  part = SPACE_BEFORE.sub(r"\1", plain(block)).rstrip()
  broken = CUT_SENTENCE.search(part) or URL.search(part) or "<" in part
  return part if part.endswith(SENTENCE_ENDS) and not broken else None


def body_of(text: str) -> str:
  """The paragraphs of a PEP, without its header, code and references."""
  body = without_ends(text)

  # In the older format, the text of each section has an indent.
  indent = "    " if re.search(r"^Abstract\n\n    \S", body, re.M) else ""
  kept: list[str] = []

  for block in BLOCK.split(body):
    # Without the indent, a block of the older format is a heading.
    if not block.startswith(indent):
      continue

    part = paragraph_of(textwrap.dedent(block) if indent else block)

    if part is not None:
      kept.append(part)

  return normalise("\n\n".join(kept))


def plain(block: str) -> str:
  """A paragraph without reStructuredText marks."""
  block = ROLE.sub(r"\1", block)
  block = QUOTED.sub(r"\1", block)
  block = FOOTNOTE.sub("", block)
  return STRONG.sub(r"\1", block)


def document(number: str, text: str) -> Optional[Doc]:
  """One PEP, or ``None`` when it cannot be used."""
  # The PEP must have one author, a date and a public-domain notice.
  author = sole_author(text)
  created = CREATED.search(text)

  if author is None or created is None or not PUBLIC_DOMAIN.search(text):
    return None

  # Keep prose of a usable length.
  prose = body_of(text)
  in_range = TEXT_MIN_WORDS <= word_count(prose) <= TEXT_MAX_WORDS

  if not in_range or not mostly_prose(prose):
    return None

  return Doc(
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


def load(raw: Path) -> Iterator[Doc]:
  """The prose of each public-domain PEP with one author."""
  with zipfile.ZipFile(raw / ARCHIVE) as archive:
    for name in sorted(archive.namelist()):
      # The archive also has files that are not PEPs.
      match = NAME.search(name)

      if match is None:
        continue

      text = archive.read(name).decode("utf-8", "replace")
      doc = document(match.group(1), text)

      if doc is not None:
        yield doc
