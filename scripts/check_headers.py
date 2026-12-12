#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Check that each Python file has its header lines and its credits.

  python scripts/check_headers.py [--fix]

Each non-empty Python file must start with the two lines in ``HEADER``
followed by a blank line, and must have the two lines in ``CREDITS``
below its ``__future__`` import. With ``--fix``, missing lines are
added.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEADER = "#!/usr/bin/env python\n# -*- coding: utf-8 -*-\n"
FUTURE = "from __future__ import annotations\n"
CREDITS = '__author__ = "Literal Software"\n__copyright__ = "Copyright 2026"\n'
SKIPPED = {"data", "node_modules", ".venv", ".git"}


def sources() -> list[Path]:
  """Every non-empty Python file in the repository."""
  return sorted(
    path
    for path in ROOT.rglob("*.py")
    if not SKIPPED & set(path.relative_to(ROOT).parts)
    and path.stat().st_size > 0
  )


def repaired(text: str) -> str:
  """A file's text, with any missing header or credits added."""
  if not text.startswith(HEADER):
    text = f"{HEADER}\n{text}"

  if CREDITS not in text:
    text = text.replace(FUTURE, f"{FUTURE}\n{CREDITS}", 1)

  return text


def main(argv: list[str]) -> int:
  """Runs the command."""
  fix = "--fix" in argv
  wrong: list[Path] = []

  for path in sources():
    text = path.read_text("utf-8")
    wanted = repaired(text)

    if wanted == text and CREDITS in text:
      continue

    wrong.append(path.relative_to(ROOT))

    if fix:
      path.write_text(wanted, "utf-8")

  for path in wrong:
    state = "fixed" if fix else "does not have its header lines or its credits"
    print(f"{path}: {state}")

  return 0 if fix or not wrong else 1


if __name__ == "__main__":
  sys.exit(main(sys.argv[1:]))
