#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Loader for Reuters 50-50: 100 news texts by each of 50 reporters.

Liu, Z. (2006). Reuter_50_50. UCI Machine Learning Repository.
https://doi.org/10.24432/C5DS42 (CC BY 4.0). The dataset is a subset
of RCV1, with articles from August 1996 to August 1997.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import html
import zipfile
from collections.abc import Iterator
from pathlib import Path

from build.text import Doc, normalise

ARCHIVE = "reuter_50_50.zip"
LICENCE = "CC BY 4.0"
YEAR = 1996


def load(raw: Path) -> Iterator[Doc]:
  """Every article in the archive, with the reporter who wrote it."""
  with zipfile.ZipFile(raw / ARCHIVE) as archive:
    for name in sorted(archive.namelist()):
      # The path of an article is split/author/file.
      parts = name.split("/")

      if len(parts) != 3 or not parts[2].endswith(".txt"):
        continue

      # Each line of the file is one paragraph.
      split, author, filename = parts
      body = archive.read(name).decode("utf-8", "replace")
      lines = html.unescape(body).replace("\r", "").split("\n")

      yield Doc(
        source="c50",
        doc_id=f"{split}/{author}/{filename}",
        author=author,
        genre="news",
        text=normalise("\n\n".join(lines)),
        licence=LICENCE,
        shippable=True,
        year=YEAR,
      )
