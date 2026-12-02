# Exam Block Reviewer - an exam-style reviewer layout for Anki.
# Copyright (C) 2026 Exam Block Reviewer contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Exam Block Reviewer: shows your existing Anki cards inside an exam-style block layout.

Runtime-only reviewer skin: it never modifies notes, templates, cards, tags, decks,
scheduling, review history or FSRS parameters. Toggle via Tools > Exam Block mode.
"""

from . import main

main.setup()
