#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Download the source corpora into ``data/raw/<source>/``.

    python -m build.fetch c50 gutenberg
    python -m build.fetch all

Each source is saved in its own directory. Downloaded files are not
unpacked or run. They are read as data by the loaders in
``build.sources``. A file that is already on disk at the correct size
is not downloaded again.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import sys
import tomllib
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
BOOKS = Path(__file__).resolve().parent / "gutenberg_books.toml"

USER_AGENT = "prose-bench-build/0.1"
CHUNK = 1 << 20
TIMEOUT_S = 60

FILES: dict[str, list[tuple[str, str]]] = {
  "c50": [
    (
      "https://archive.ics.uci.edu/static/public/217/reuter+50+50.zip",
      "reuter_50_50.zip",
    ),
  ],
  "blogs": [
    (
      "https://huggingface.co/datasets/barilan/"
      "blog_authorship_corpus/resolve/main/data/blogs.zip",
      "blogs.zip",
    ),
  ],
  "raid": [
    (
      "https://dataset.raid-bench.xyz/train_none.csv",
      "train_none.csv",
    ),
  ],
  "tech": [
    (
      "https://huggingface.co/datasets/siavava/ai-tech-articles/"
      "resolve/main/data/train-00000.parquet",
      "train-00000.parquet",
    ),
  ],
}


def gutenberg_files() -> list[tuple[str, str]]:
  """The plain-text URL and the local file name of every pinned book."""
  books = tomllib.loads(BOOKS.read_text("utf-8"))["book"]
  files: list[tuple[str, str]] = []

  for book in books:
    number = book["id"]
    url = f"https://www.gutenberg.org/cache/epub/{number}/pg{number}.txt"
    files.append((url, f"pg{number}.txt"))

  return files


def remote_size(url: str) -> int | None:
  """
  The size that the server reports for a URL.

  ``None`` when it reports no size.
  """
  request = urllib.request.Request(
    url,
    method="HEAD",
    headers={"User-Agent": USER_AGENT},
  )

  try:
    with urllib.request.urlopen(request, timeout=TIMEOUT_S) as reply:
      length = reply.headers.get("Content-Length")
  except OSError:
    return None

  return int(length) if length else None


def download(url: str, target: Path) -> str:
  """Fetches one file, unless a complete copy is already on disk."""
  size = remote_size(url)

  held = target.stat().st_size if target.exists() else 0

  if held > 0 and (size is None or held == size):
    return "kept"

  partial = target.with_suffix(target.suffix + ".part")
  request = urllib.request.Request(
    url,
    headers={"User-Agent": USER_AGENT},
  )

  with (
    urllib.request.urlopen(request, timeout=TIMEOUT_S) as reply,
    partial.open("wb") as out,
  ):
    while True:
      chunk = reply.read(CHUNK)

      if not chunk:
        break

      out.write(chunk)

  partial.replace(target)
  return "fetched"


def fetch(source: str) -> None:
  """Fetches every file of one source."""
  files = gutenberg_files() if source == "gutenberg" else FILES[source]

  folder = RAW / source
  folder.mkdir(parents=True, exist_ok=True)

  for url, name in files:
    state = download(url, folder / name)
    size = (folder / name).stat().st_size
    print(f"{source}/{name}: {state}, {size:,} bytes", flush=True)


def main(argv: list[str]) -> int:
  """Runs the command."""
  known = [*FILES, "gutenberg"]
  wanted = known if argv == ["all"] else argv

  for source in wanted:
    if source not in known:
      print(f"{source} is not a known source. Use one of: {', '.join(known)}.")
      return 2

  for source in wanted:
    fetch(source)

  return 0


if __name__ == "__main__":
  sys.exit(main(sys.argv[1:]))
