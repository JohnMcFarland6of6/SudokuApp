"""Adds puzzles for past days to data/puzzles/, for days you logged times but the app wasn't running.

Put one puzzle per line in a text file:

    2026-12-29 easy 083095410001800059095000062070004900000070000309600500108400705964750031000010008
    2026-12-29 medium 000300506...

The grid can be 81 digits in a row (0 or . for empty) or a list like [0,8,3,...].
Blank lines and lines starting with # are ignored.

    python backfill.py puzzles.txt              adds puzzles, skips days that already have a file
    python backfill.py puzzles.txt --overwrite  replaces existing files too

Imported puzzles are saved with source "archive" so you can tell them from the ones
the app fetched itself.
"""
import re
import sys
from datetime import date

import puzzle_store
from sudoku_scraper import listToPuzzle
from web_export import buildTimeline

LEVELS = ("easy", "medium", "hard")


def parseGrid(text):
    """'0830...' or '[0,8,3,...]' -> list of 81 ints. Raises ValueError if it isn't a grid."""
    digits = re.sub(r"[^0-9.]", "", text).replace(".", "0")
    if len(digits) != 81:
        raise ValueError(f"expected 81 cells, found {len(digits)}")
    return [int(c) for c in digits]


def isConsistent(grid):
    """False if any row, column or box repeats a digit (catches typos and bad copies)."""
    groups = []
    for n in range(9):
        groups.append([n * 9 + c for c in range(9)])                                   # row
        groups.append([r * 9 + n for r in range(9)])                                   # column
        top, left = (n // 3) * 3, (n % 3) * 3
        groups.append([(top + r) * 9 + left + c for r in range(3) for c in range(3)])  # box
    for group in groups:
        seen = [grid[i] for i in group if grid[i]]
        if len(seen) != len(set(seen)):
            return False
    return True


def parseLine(line):
    """-> (iso date, level, grid). Raises ValueError with a readable reason."""
    parts = line.split(None, 2)
    if len(parts) != 3:
        raise ValueError("expected: date level grid")
    day, level, gridText = parts
    date.fromisoformat(day)  # ValueError if not YYYY-MM-DD
    level = level.lower()
    if level not in LEVELS:
        raise ValueError(f"level must be one of {', '.join(LEVELS)}")
    grid = parseGrid(gridText)
    if not isConsistent(grid):
        raise ValueError("the grid repeats a digit in a row, column or box")
    return day, level, grid


def importLines(lines, overwrite=False):
    """Returns (saved, skipped, problems): lists of messages."""
    saved, skipped, problems = [], [], []
    for number, line in enumerate(lines, start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            day, level, grid = parseLine(line)
        except ValueError as error:
            problems.append(f"line {number}: {error}")
            continue
        if puzzle_store.hasPuzzle(day, level) and not overwrite:
            skipped.append(f"{day} {level} (already saved)")
            continue
        timeline = buildTimeline(listToPuzzle(grid), level.title())
        puzzle_store.savePuzzle(day, level, "archive", timeline)
        saved.append(f"{day} {level}" + ("" if timeline["solved"] else " (solver got stuck partway)"))
    return saved, skipped, problems


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        return 2
    with open(args[0], encoding="utf-8") as f:
        saved, skipped, problems = importLines(f.read().splitlines(), overwrite="--overwrite" in argv)
    for label, items in (("Saved", saved), ("Skipped", skipped), ("Problem", problems)):
        for item in items:
            print(f"{label}: {item}")
    print(f"\n{len(saved)} saved, {len(skipped)} skipped, {len(problems)} with problems.")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
