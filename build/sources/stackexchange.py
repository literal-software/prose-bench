#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Loader for seven Stack Exchange sites: questions, answers and edits.

The source is the April 2024 data dump at
https://archive.org/details/stackexchange. The text is licensed under
CC BY-SA 2.5, 3.0 or 4.0, and the dump gives the licence of each
revision.

``PostHistory.xml`` has every revision of every post, with its author
and its date. A post can be edited by other people, so a text is only
used if the owner of the post wrote each revision up to that point. A
revision from after 2021 is not used.

The archives are in the 7z format, which the Python standard library
cannot read. They are read through ``bsdtar``, which is a part of macOS
and is in the package ``libarchive-tools`` on Debian and Ubuntu.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import re
import subprocess
from collections import defaultdict
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from functools import cache
from itertools import pairwise
from pathlib import Path
from typing import Optional
from xml.etree import ElementTree

from build.markup import URL, from_markdown, has_structure
from build.text import Doc, Edit, mostly_prose, normalise, word_count

SITES = {
  "cooking": "how-to",
  "gardening": "how-to",
  "outdoors": "how-to",
  "parenting": "advice",
  "woodworking": "how-to",
  "workplace": "advice",
  "writers": "advice",
}
# The writers site changed its address after the dump files were named.
HOSTS = {"writers": "writing"}
YEAR_LAST = 2021

FIRST_BODY = "2"
EDITED_BODY = "5"
BODY_TYPES = {FIRST_BODY, EDITED_BODY}

TEXT_MIN_WORDS = 250
TEXT_MAX_WORDS = 3000
AUTHOR_MIN_POSTS = 6
# A link, or a mark that the Markdown rules did not match.
LEFTOVER = re.compile(rf"{URL.pattern}|\*\*|\]\(")


@dataclass(frozen=True)
class Revision:
  """One version of the body of a post."""

  post: str
  user: str
  year: int
  text: str
  comment: str
  licence: str


Site = tuple[dict[str, str], dict[str, list[Revision]]]


def rows(
  archive: Path,
  name: str,
  mark: bytes = b"",
) -> Iterator[dict[str, str]]:
  """
  The rows of one XML file in a 7z archive, read as a stream.

  Only a line that contains ``mark`` is parsed.
  """
  command = ["bsdtar", "-xOf", str(archive), name]

  with subprocess.Popen(command, stdout=subprocess.PIPE) as process:
    if process.stdout is None:
      raise RuntimeError(f"The output of bsdtar for {archive} is not open.")

    # Each row of the file is one line, so the file is never all in memory.
    for line in process.stdout:
      if line.lstrip().startswith(b"<row ") and mark in line:
        yield ElementTree.fromstring(line).attrib

  if process.returncode != 0:
    raise RuntimeError(f"bsdtar did not read {name} from {archive}.")


def revision_of(row: dict[str, str]) -> Revision:
  """The revision in one row of the post history."""
  return Revision(
    post=row["PostId"],
    user=row.get("UserId", ""),
    year=int(row["CreationDate"][:4]),
    text=row.get("Text", ""),
    comment=row.get("Comment", ""),
    licence=row.get("ContentLicense", ""),
  )


def own_revisions(archive: Path) -> dict[str, list[Revision]]:
  """
  The first revisions of each post, up to the first one by another person.

  Revisions from after 2021 are left out.
  """
  found: dict[str, list[Revision]] = defaultdict(list)
  closed: set[str] = set()

  for row in rows(archive, "PostHistory.xml"):
    # Skip changes to titles and tags, and posts that are closed.
    if row["PostHistoryTypeId"] not in BODY_TYPES or row["PostId"] in closed:
      continue

    revision = revision_of(row)
    held = found[revision.post]

    # Close the post at the first revision by another person or after
    # the last year.
    same_user = not held or held[0].user == revision.user
    by_owner = bool(revision.user) and same_user

    if by_owner and revision.year <= YEAR_LAST:
      held.append(revision)
    else:
      closed.add(revision.post)

  return found


def names_of(archive: Path) -> dict[str, str]:
  """The display name of each user."""
  return {
    row["Id"]: row.get("DisplayName", "") for row in rows(archive, "Users.xml")
  }


def credit(site: str, revision: Revision, name: str) -> str:
  """The attribution that the licence requires."""
  host = f"{HOSTS.get(site, site)}.stackexchange.com"
  return (
    f"{name} (https://{host}/users/{revision.user}), "
    f"https://{host}/posts/{revision.post}/revisions, {revision.licence}"
  )


def clean(text: str) -> str:
  """The prose of a post, without markup."""
  return normalise(from_markdown(text))


def read(archive: Path) -> Site:
  """The names of the users of a site, and the revisions of its posts."""
  return names_of(archive), own_revisions(archive)


@cache
def sites(raw: Path) -> dict[str, Site]:
  """Every site, read in parallel. The result is used two times."""
  order = sorted(SITES)
  archives = [raw / f"{site}.stackexchange.com.7z" for site in order]

  with ProcessPoolExecutor() as pool:
    return dict(zip(order, pool.map(read, archives), strict=True))


def prose_of(revision: Revision) -> Optional[str]:
  """The text of a post, or ``None`` when it is not long, plain prose."""
  if has_structure(revision.text):
    return None

  text = clean(revision.text)
  in_range = TEXT_MIN_WORDS <= word_count(text) <= TEXT_MAX_WORDS
  usable = in_range and mostly_prose(text) and not LEFTOVER.search(text)
  return text if usable else None


def posts_by_user(
  history: dict[str, list[Revision]],
) -> dict[str, list[tuple[Revision, str]]]:
  """The last own revision of each prose post, grouped by user."""
  posts: dict[str, list[tuple[Revision, str]]] = defaultdict(list)

  for revisions in history.values():
    if not revisions:
      continue

    last = revisions[-1]
    text = prose_of(last)

    if text is not None:
      posts[last.user].append((last, text))

  return posts


def load(raw: Path) -> Iterator[Doc]:
  """The long prose posts of each person who wrote several of them."""
  for site, (names, history) in sites(raw).items():
    for user, pieces in posts_by_user(history).items():
      # The licence requires a name, so a user with no name is skipped.
      if len(pieces) < AUTHOR_MIN_POSTS or not names.get(user):
        continue

      for revision, text in pieces:
        yield Doc(
          source="stackexchange",
          doc_id=f"{site}/{revision.post}",
          author=f"{site}/{user}",
          genre=SITES[site],
          text=text,
          licence=revision.licence,
          shippable=True,
          year=revision.year,
          credit=credit(site, revision, names[user]),
        )


def load_edits(raw: Path) -> Iterator[Edit]:
  """Each pair of consecutive revisions by the owner of a short post."""
  for site, (names, history) in sites(raw).items():
    for post, revisions in history.items():
      for index, (before, after) in enumerate(pairwise(revisions), start=1):
        # Skip a user with no name, and a post that is not plain prose.
        named = names.get(after.user)
        plain = not has_structure(before.text) and not has_structure(after.text)

        if not named or not plain:
          continue

        yield Edit(
          source="stackexchange",
          doc_id=f"{site}/{post}/{index}",
          author=f"{site}/{after.user}",
          genre=SITES[site],
          before=clean(before.text),
          after=clean(after.text),
          note=after.comment,
          labels=(),
          licence=after.licence,
          shippable=True,
          credit=credit(site, after, named),
        )
