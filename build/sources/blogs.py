#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Loader for the Blog Authorship Corpus: posts by 19,320 bloggers.

Schler, Koppel, Argamon and Pennebaker (2006), "Effects of age and
gender on blogging", AAAI Spring Symposium on Computational Approaches
to Analyzing Weblogs. The posts were collected from blogger.com in
August 2004.

The licence only permits non-commercial research, so the text is not
in the repository and the tasks from this corpus are references.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import re
import zipfile
from collections.abc import Iterator
from pathlib import Path

from build.text import Doc, mostly_prose, normalise, word_count

ARCHIVE = "blogs.zip"
LICENCE = "Non-commercial research use"
YEAR = 2004

POST = re.compile(r"<post>(.*?)</post>", re.DOTALL)
LINK = re.compile(r"urlLink", re.IGNORECASE)
ENTITY = re.compile(r"&(?:nbsp|amp|quot|lt|gt|#\d+);")

POST_MIN_WORDS = 300
POST_MAX_WORDS = 2500
AUTHOR_MIN_POSTS = 6


def clean(post: str) -> str:
  """One post, with leftover markup removed."""
  text = ENTITY.sub(" ", LINK.sub(" ", post))
  return normalise(text)


def posts_of(body: str) -> list[str]:
  """The posts of one blog that are prose of a usable length."""
  posts: list[str] = []

  for match in POST.finditer(body):
    post = clean(match.group(1))
    in_range = POST_MIN_WORDS <= word_count(post) <= POST_MAX_WORDS

    if in_range and mostly_prose(post):
      posts.append(post)

  return posts


def load(raw: Path) -> Iterator[Doc]:
  """The long prose posts of every blogger who wrote several of them."""
  with zipfile.ZipFile(raw / ARCHIVE) as archive:
    for name in sorted(archive.namelist()):
      if not name.endswith(".xml"):
        continue

      # Each file is one blog, and its name starts with the blogger's id.
      blogger = Path(name).name.split(".")[0]
      posts = posts_of(archive.read(name).decode("latin-1"))

      if len(posts) < AUTHOR_MIN_POSTS:
        continue

      for index, post in enumerate(posts):
        yield Doc(
          source="blogs",
          doc_id=f"{blogger}/{index:04d}",
          author=blogger,
          genre="blog",
          text=post,
          licence=LICENCE,
          shippable=False,
          year=YEAR,
        )
