#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
The folders that the runner reads and writes.

``DATA`` holds the built task sets and the detector caches. It is
``data/`` in the repository. Set ``PROSE_BENCH_DATA`` to use the folder
of a different checkout, so that no text is paid for twice.
"""

from __future__ import annotations

__author__ = "Literal Software"
__copyright__ = "Copyright 2026"

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("PROSE_BENCH_DATA") or ROOT / "data")
CACHE = DATA / "cache"
