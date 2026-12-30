"""Saves each day's solved puzzles as JSON files that the analysis page reads later.

One file per puzzle: data/puzzles/2026-12-30_easy.json
"""
import json
import os
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data" / "puzzles"


def _path(day, difficulty):
    return DATA_DIR / f"{day}_{difficulty.lower()}.json"


def hasPuzzle(day, difficulty):
    return _path(day, difficulty).exists()


def savePuzzle(day, difficulty, source, timeline):
    """day is an ISO date string. timeline is what web_export.buildTimeline returned."""
    record = {
        "date": day,
        "difficulty": difficulty.lower(),
        "source": source,
        "puzzle": "".join(str(v) for v in timeline["states"][0]["v"]),
        "solved": timeline["solved"],
        "features": timeline["features"],
        "steps": timeline["steps"],
    }
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    path = _path(day, difficulty)
    temp = path.with_suffix(".json.tmp")
    with open(temp, "w", encoding="utf-8") as f:
        json.dump(record, f, indent=2)
    os.replace(temp, path)  # never leaves a half-written file behind
    return path


def loadPuzzles():
    """Every readable record in the folder. Broken files are skipped with a message."""
    records = []
    for path in sorted(DATA_DIR.glob("*.json")):
        try:
            with open(path, encoding="utf-8") as f:
                record = json.load(f)
            record["date"], record["difficulty"], record["features"]  # must all exist
        except (OSError, ValueError, KeyError, TypeError) as error:
            print(f"Skipping {path.name}: {error!r}")
            continue
        records.append(record)
    return records
