#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Download the source corpora into ``data/raw/<source>/``.

    python -m build.fetch c50 gutenberg
    python -m build.fetch all

``all`` downloads the sources of the public set. The source of the
private set is only downloaded by name (``loc``).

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
from collections.abc import Callable
from pathlib import Path
from typing import Optional

from build.fetch_pages import TIMEOUT_S, USER_AGENT, global_voices, plos

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
BOOKS = Path(__file__).resolve().parent / "gutenberg_books.toml"

CHUNK = 1 << 20

STACK_SITES = (
  "writers",
  "cooking",
  "parenting",
  "outdoors",
  "workplace",
  "woodworking",
  "gardening",
)
STACK_DUMP = "https://archive.org/download/stackexchange"
ITERATER = "https://huggingface.co/datasets/wanyu"
# The last commit of 2021 in github.com/python/peps.
PEPS_COMMIT = "f2f542d54442d7304b95ff6652ec89b6e6a2d45b"
LOC = "https://tile.loc.gov/storage-services/master/gdc/gdcdatasets"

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
  "stackexchange": [
    (
      f"{STACK_DUMP}/{site}.stackexchange.com.7z",
      f"{site}.stackexchange.com.7z",
    )
    for site in STACK_SITES
  ],
  "iterater": [
    (
      f"{ITERATER}/IteraTeR_{kind}/resolve/main/{split}.json",
      f"{kind}_{split}.json",
    )
    for kind in ("human_doc", "full_doc")
    for split in ("train", "dev", "test")
  ],
  "persuade": [
    (
      "https://drive.usercontent.google.com/download"
      "?id=13phHyDzIsb0MHyJr6q-B-qIa9P2tM135&export=download&confirm=t",
      "persuade_2.0_train.csv",
    ),
  ],
  "peps": [
    (
      f"https://codeload.github.com/python/peps/zip/{PEPS_COMMIT}",
      "peps.zip",
    ),
  ],
  "loc": [
    (f"{LOC}/2025474267/2025474267..zip", "goldsborough.zip"),
    (f"{LOC}/2023514955/2023514955.zip", "antrim.zip"),
    (f"{LOC}/2023527889_v2/2023527889_v2.zip", "blackwell.zip"),
  ],
}

PAGED: dict[str, Callable[[Path], None]] = {
  "globalvoices": global_voices,
  "plos": plos,
}

PRIVATE = {"loc"}


def gutenberg_files() -> list[tuple[str, str]]:
  """The plain-text URL and the local file name of every pinned book."""
  books = tomllib.loads(BOOKS.read_text("utf-8"))["book"]
  files: list[tuple[str, str]] = []

  for book in books:
    number = book["id"]
    url = f"https://www.gutenberg.org/cache/epub/{number}/pg{number}.txt"
    files.append((url, f"pg{number}.txt"))

  return files


def remote_size(url: str) -> Optional[int]:
  """
  The size that the server reports for a URL.

  ``None`` when it reports no size.
  """
  request = urllib.request.Request(
    url,
    method="HEAD",
    headers={"User-Agent": USER_AGENT},
  )

  # Some servers refuse a HEAD request. The size is then not known.
  try:
    with urllib.request.urlopen(request, timeout=TIMEOUT_S) as reply:
      length = reply.headers.get("Content-Length")
  except OSError:
    return None

  return int(length) if length else None


def save(url: str, target: Path) -> None:
  """Writes the reply of a URL to a file, one chunk at a time."""
  request = urllib.request.Request(
    url,
    headers={"User-Agent": USER_AGENT},
  )

  with (
    urllib.request.urlopen(request, timeout=TIMEOUT_S) as reply,
    target.open("wb") as out,
  ):
    while chunk := reply.read(CHUNK):
      out.write(chunk)


def download(url: str, target: Path) -> str:
  """Fetches one file, unless a complete copy is already on disk."""
  # Keep the copy on disk if its size is correct or cannot be checked.
  size = remote_size(url)
  held = target.stat().st_size if target.exists() else 0

  if held > 0 and (size is None or held == size):
    return "kept"

  # Write to a partial file first, so that a download that stops early
  # does not look complete.
  partial = target.with_suffix(target.suffix + ".part")
  save(url, partial)
  partial.replace(target)
  return "fetched"


def fetch(source: str) -> None:
  """Fetches every file of one source."""
  folder = RAW / source
  folder.mkdir(parents=True, exist_ok=True)

  # A source with an API is fetched page by page.
  if source in PAGED:
    PAGED[source](folder)
    print(f"{source}: {len(list(folder.iterdir()))} pages", flush=True)
    return

  # The other sources have a fixed list of files.
  files = gutenberg_files() if source == "gutenberg" else FILES[source]

  for url, name in files:
    state = download(url, folder / name)
    size = (folder / name).stat().st_size
    print(f"{source}/{name}: {state}, {size:,} bytes", flush=True)


def main(argv: list[str]) -> int:
  """Runs the command."""
  # ``all`` does not include the sources of the private set.
  known = [*FILES, *PAGED, "gutenberg"]
  public = [source for source in known if source not in PRIVATE]
  wanted = public if argv == ["all"] else argv

  # Check every name before the first download.
  for source in wanted:
    if source not in known:
      print(f"{source} is not a known source. Use one of: {', '.join(known)}.")
      return 2

  for source in wanted:
    fetch(source)

  return 0


if __name__ == "__main__":
  sys.exit(main(sys.argv[1:]))
