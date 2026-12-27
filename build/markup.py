#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""Functions that remove HTML and Markdown from the text of a source."""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import html
import re
from html.parser import HTMLParser
from typing import Optional

SKIPPED_TAGS = frozenset({
  "blockquote", "figure", "figcaption", "script", "style", "table", "pre",
  "code", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6", "iframe",
})  # fmt: skip
BLOCK_TAGS = frozenset({"p", "div", "section", "article"})

COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
TAG = re.compile(r"</?[A-Za-z][^>]*>")
LINK = re.compile(r"!?\[([^\]]*)\](?:\([^)]*\)|\[[^\]]*\])")
LINK_TARGET = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*\S+.*$", re.MULTILINE)
EMPHASIS = re.compile(r"(\*{1,3}|(?<!\w)_{1,3})(?=\S)(.+?)(?<=\S)\1")
RULE = re.compile(r"^\s*(?:[-*_]\s*){3,}$", re.MULTILINE)
ESCAPED = re.compile(r"\\([\\`*_{}\[\]()#+\-.!])")
URL = re.compile(r"https?://\S+")

# A code block, a quotation, an image, a list or a heading.
STRUCTURE = re.compile(
  r"^(?: {4}|\t)\S|^\s*>|!\[|<(?:pre|code|blockquote|img|li|h[1-6])\b"
  r"|^\s*(?:[-*+]|\d+[.)])\s+\S|^\s*#{1,6}\s*\S|`|^\s*[-=]{3,}\s*$",
  re.MULTILINE,
)


class Prose(HTMLParser):
  """
  The paragraphs of an HTML page.

  Quotations, captions, tables, lists, headings and code are removed.
  """

  def __init__(self) -> None:
    """Start with no text."""
    super().__init__(convert_charrefs=True)
    self.parts: list[str] = []
    self.skipped: list[str] = []

  def handle_starttag(
    self,
    tag: str,
    attrs: list[tuple[str, Optional[str]]],
  ) -> None:
    """Opens a paragraph or a part that is removed."""
    del attrs

    if tag in SKIPPED_TAGS:
      self.skipped.append(tag)
    elif tag in BLOCK_TAGS:
      self.parts.append("\n\n")
    elif tag == "br":
      self.parts.append("\n")

  def handle_endtag(self, tag: str) -> None:
    """Closes a paragraph or a part that is removed."""
    if tag in self.skipped:
      while self.skipped.pop() != tag:
        pass

      self.parts.append("\n\n")
    elif tag in BLOCK_TAGS:
      self.parts.append("\n\n")

  def handle_data(self, data: str) -> None:
    """Keeps text that is not in a removed part."""
    if not self.skipped:
      self.parts.append(data)


def from_html(text: str) -> str:
  """The paragraphs of an HTML text, without markup."""
  parser = Prose()
  parser.feed(text)
  parser.close()
  return "".join(parser.parts).replace("\xa0", " ")


def has_structure(text: str) -> bool:
  """Whether a Markdown text has code, quotations, lists or headings."""
  return STRUCTURE.search(text) is not None


def from_markdown(text: str) -> str:
  """A Markdown text without links, emphasis, HTML tags and rules."""
  text = COMMENT.sub("", text.replace("\r\n", "\n"))
  text = LINK_TARGET.sub("", text)
  text = LINK.sub(r"\1", text)
  text = TAG.sub("", text)
  text = RULE.sub("", text)
  text = EMPHASIS.sub(r"\2", EMPHASIS.sub(r"\2", text))
  text = ESCAPED.sub(r"\1", text)
  return html.unescape(text).replace("\xa0", " ")
