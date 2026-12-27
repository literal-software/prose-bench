#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
The downloads that come from an API one page at a time.

Each page is saved as it was received, in ``data/raw/<source>/``. A page
that is already on disk is not requested again, so a stopped download
continues from the last page.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

USER_AGENT = "prose-bench-build/0.1"
TIMEOUT_S = 60
ATTEMPTS = 3

VOICES = "https://globalvoices.org"
VOICES_YEARS = range(2018, 2022)
# The crawl delay in the robots.txt file of globalvoices.org.
VOICES_DELAY_S = 10
VOICES_FIELDS = "id,date_gmt,link,title,author,content,class_list"
VOICES_PAGE = 100

PLOS = "https://api.plos.org/search"
PLOS_DELAY_S = 6
PLOS_PAGE = 100
PLOS_TYPES = (
  "Perspective",
  "Essay",
  "Opinion",
  "Editorial",
  "Policy Forum",
  "Education",
  "Community Page",
  "Feature",
  "Primer",
)


def page(url: str, target: Path, delay_s: int) -> bool:
  """
  Saves one page, unless it is already on disk.

  Returns whether the server has the page. The delay is after each
  request, so the pages of a source are never requested faster than it.
  """
  if target.exists():
    return True

  request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})

  for attempt in range(1, ATTEMPTS + 1):
    try:
      with urllib.request.urlopen(request, timeout=TIMEOUT_S) as reply:
        target.write_bytes(reply.read())
    except urllib.error.HTTPError as error:
      if error.code in {400, 404}:
        return False

      if attempt == ATTEMPTS:
        raise
    except OSError:
      if attempt == ATTEMPTS:
        raise
    else:
      return True
    finally:
      time.sleep(delay_s)

  return False


def global_voices(folder: Path) -> None:
  """
  The posts of each year, and one feed page for each month.

  A post gives the id of its author but not the name. The feeds give the
  name for each post, so the two are joined by the loader.
  """
  for year in VOICES_YEARS:
    number = 1

    while True:
      query = urllib.parse.urlencode({
        "per_page": VOICES_PAGE,
        "page": number,
        "orderby": "id",
        "order": "asc",
        "after": f"{year}-01-01T00:00:00",
        "before": f"{year + 1}-01-01T00:00:00",
        "_fields": VOICES_FIELDS,
      })
      target = folder / f"posts-{year}-{number:02d}.json"
      url = f"{VOICES}/wp-json/wp/v2/posts?{query}"

      if not page(url, target, VOICES_DELAY_S):
        break

      if len(json.loads(target.read_text("utf-8"))) < VOICES_PAGE:
        break

      number += 1

    for month in range(1, 13):
      url = f"{VOICES}/{year}/{month:02d}/feed/"
      page(url, folder / f"feed-{year}-{month:02d}.xml", VOICES_DELAY_S)


def plos(folder: Path) -> None:
  """The essays, perspectives and other opinion articles up to 2021."""
  types = " OR ".join(f'"{name}"' for name in PLOS_TYPES)
  start = 0

  while True:
    query = urllib.parse.urlencode({
      "q": (
        "doc_type:full AND publication_date:"
        "[2004-01-01T00:00:00Z TO 2021-12-31T00:00:00Z]"
      ),
      "fq": f"article_type:({types})",
      "fl": (
        "id,title_display,author_display,article_type,publication_date,"
        "copyright,body"
      ),
      "sort": "id asc",
      "rows": PLOS_PAGE,
      "start": start,
      "wt": "json",
    })
    target = folder / f"articles-{start:05d}.json"

    if not page(f"{PLOS}?{query}", target, PLOS_DELAY_S):
      break

    found = json.loads(target.read_text("utf-8"))["response"]

    if start + PLOS_PAGE >= found["numFound"]:
      break

    start += PLOS_PAGE
