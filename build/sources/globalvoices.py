#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Loader for Global Voices: news reports by named writers, 2018 to 2021.

https://globalvoices.org publishes reports by volunteer writers in many
countries, under CC BY 3.0. A post is not used if it says that it was
first published by a different organisation, because a different licence
can apply to it, or that it is a translation.

A post in the API has the id of its author. The name is in the monthly
feeds. The two are joined on the id of the post, and an author with no
name in the feeds is not used.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import html
import json
import re
from collections.abc import Iterator
from pathlib import Path
from xml.etree import ElementTree

from build.markup import URL, from_html
from build.text import (
  SENTENCE_ENDS,
  Doc,
  mostly_prose,
  normalise,
  paragraphs,
  word_count,
)

LICENCE = "CC BY 3.0"
CREATOR = "{http://purl.org/dc/elements/1.1/}creator"
POST_ID = re.compile(r"[?&]p=(\d+)")

ELSEWHERE = re.compile(
  r"republish|originally (?:published|appeared|written|posted)"
  r"|first (?:published|appeared)|content[- ]sharing"
  r"|partnership (?:with|between)"
  r"|version of this|cross-?post|translated (?:by|from)|this (?:post|article"
  r"|story|piece) (?:was|is) (?:written|part|by)",
  re.IGNORECASE,
)
TEAM = re.compile(
  r"global voices|\b(?:press|news|media|project|team|desk|network|voices"
  r"|observatory|watch|foundation|institute|magazine|advox)\b",
  re.IGNORECASE,
)
# The line below a picture, or a note about the rights to it.
CAPTION = re.compile(
  r"^(?:photo|image|picture|screen(?:shot|grab|\s?cap)|illustration|collage)"
  r"|\b(?:image|photo\w*|picture|screen(?:shot|grab)|illustration|video)s?"
  r" (?:by|from|via|courtesy|credit|taken)\b"
  r"|\bused with permission|\bcreative commons\b|\bCC[- ]BY\b"
  r"|\bpublic domain\b",
  re.IGNORECASE,
)
CAPTION_MAX_WORDS = 60
QUOTATIONS_MAX = 4
TEXT_MIN_WORDS = 300
TEXT_MAX_WORDS = 3500


def names_of(raw: Path) -> dict[int, str]:
  """The byline of each post in the monthly feeds."""
  found: dict[int, str] = {}

  for path in sorted(raw.glob("feed-*.xml")):
    for item in ElementTree.fromstring(path.read_bytes().strip()).iter("item"):
      match = POST_ID.search(item.findtext("guid") or "")
      name = (item.findtext(CREATOR) or "").strip()

      if match and name:
        found[int(match.group(1))] = name

  return found


def is_caption(part: str) -> bool:
  """Whether a paragraph is about a picture and not a part of the report."""
  return (
    word_count(part) <= CAPTION_MAX_WORDS and CAPTION.search(part) is not None
  )


def prose_of(markup: str) -> str:
  """The paragraphs of a post that are complete sentences."""
  kept = [
    part
    for part in paragraphs(from_html(markup))
    if part.endswith(SENTENCE_ENDS)
    and not URL.search(part)
    and not is_caption(part)
  ]
  return normalise("\n\n".join(kept))


def load(raw: Path) -> Iterator[Doc]:
  """The reports that were written for Global Voices by one named person."""
  posts = [
    post
    for path in sorted(raw.glob("posts-*.json"))
    for post in json.loads(path.read_text("utf-8"))
  ]
  bylines = names_of(raw)
  names = {
    post["author"]: bylines[post["id"]]
    for post in posts
    if post["id"] in bylines
  }

  for post in posts:
    name = names.get(post["author"])
    markup = post["content"]["rendered"]
    few_quotations = markup.count("<blockquote") <= QUOTATIONS_MAX

    if not name or TEAM.search(name) or not few_quotations:
      continue

    text = prose_of(markup)
    in_range = TEXT_MIN_WORDS <= word_count(text) <= TEXT_MAX_WORDS
    elsewhere = ELSEWHERE.search(from_html(markup)) is not None

    if elsewhere or not in_range or not mostly_prose(text):
      continue

    title = html.unescape(post["title"]["rendered"])

    yield Doc(
      source="globalvoices",
      doc_id=str(post["id"]),
      author=str(post["author"]),
      genre="news",
      text=text,
      licence=LICENCE,
      shippable=True,
      year=int(post["date_gmt"][:4]),
      credit=f"{name}, {title}, {post['link']}, {LICENCE}",
    )
