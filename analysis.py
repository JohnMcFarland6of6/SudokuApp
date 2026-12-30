"""Looks for patterns between how a puzzle is built and how long you took to solve it.

Plain Python plus scipy: no Flask, no database. server.py hands it the saved puzzle
records and your times, and it hands back plain dicts for the template.

How it works, for each difficulty on its own:
  1. Join each day's saved puzzle (data/puzzles/*.json) with the time you entered.
  2. For every measure (givens, each digit's count, sparse/dense boxes, steps, and each
     technique's count) compute the Spearman rank correlation with your time. Rank
     correlation is used because one interrupted game (a 40 minute "easy") would
     distort an ordinary correlation badly.
  3. For each measure also find the "fewer than N" split that divides your days most
     evenly, and compare the median time on each side. That gives sentences like
     "your time tends to be 20 seconds higher when there are fewer than 5 ones given".
  4. Testing ~20 measures at once means a couple will look "significant" by pure luck, so
     the p-values are adjusted (Benjamini-Hochberg). Measures that still pass are "clear"
     patterns; measures that only pass before adjusting are "possible" patterns and are
     labelled as maybe luck. Nothing is reported until there are at least MIN_DAYS days.
"""
import statistics

from scipy.stats import spearmanr

from timefmt import convertToMinutes, describeDuration

DIFFICULTIES = ("easy", "medium", "hard")
MIN_DAYS = 10        # days with both a time and a saved puzzle before anything is reported
MIN_GROUP = 3        # days needed on each side of a "fewer than N" comparison
ALPHA = 0.05         # p-value (or adjusted p-value) below this passes
MAX_PATTERNS = 8     # per list (clear / possible)
REAL_SOURCES = ("nyt", "archive")  # scraped by the app, or imported with backfill.py. Never "sample".

DIGIT_PLURALS = ["ones", "twos", "threes", "fours", "fives", "sixes", "sevens", "eights", "nines"]
METHOD_PLURALS = {
    "FORCED_DIGIT": "forced digits",
    "HIDDEN_SINGLE": "hidden singles",
    "NAKED_PAIR": "naked pairs",
    "LINE_BOX_REDUCTION": "line-box reductions",
    "BOX_LINE_REDUCTION": "box-line reductions",
}


# ---------- turning saved records into rows ----------

def flattenFeatures(features):
    """The nested "features" block from a puzzle's JSON -> one flat {measure: number} dict."""
    flat = {
        "total_givens": features["total_givens"],
        "boxes_le1": features["boxes_with_1_or_fewer_givens"],
        "boxes_ge4": features["boxes_with_4_or_more_givens"],
        "total_steps": features["total_steps"],
    }
    for digit, count in features["given_counts"].items():
        flat[f"given_{digit}"] = count
    for method, count in features["method_counts"].items():
        flat[f"method_{method}"] = count
    return flat


def buildRows(puzzles, times):
    """
    puzzles: records loaded from the JSON files.
    times:   {"2026-12-30": {"easy": 212, "medium": 340, "hard": 615}, ...}
    Returns (rows, missing): rows[difficulty] is a list of {date, seconds, features, solved}
    sorted by date; missing[difficulty] counts days that have a time but no usable puzzle.
    """
    saved = {}
    for record in puzzles:
        if record.get("source") in REAL_SOURCES:  # never mix in the built-in sample puzzles
            saved[(record.get("date"), record.get("difficulty"))] = record

    rows = {d: [] for d in DIFFICULTIES}
    missing = {d: 0 for d in DIFFICULTIES}
    for day in sorted(times):
        for difficulty in DIFFICULTIES:
            seconds = times[day].get(difficulty)
            if seconds is None:
                continue
            record = saved.get((day, difficulty))
            try:
                flat = flattenFeatures(record["features"])
            except (KeyError, TypeError, AttributeError):  # no record, or an unreadable one
                missing[difficulty] += 1
                continue
            rows[difficulty].append({
                "date": day,
                "seconds": seconds,
                "features": flat,
                "solved": record.get("solved", True),
            })
    return rows, missing


# ---------- wording ----------

def describeFeature(key):
    """-> (short label, lead-in for a sentence, plural noun)."""
    if key == "total_givens":
        return "Total givens", "there are", "givens"
    if key == "total_steps":
        return "Total steps", "the solution takes", "steps"
    if key == "boxes_le1":
        return "Boxes with 1 or fewer givens", "there are", "boxes with 1 or fewer givens"
    if key == "boxes_ge4":
        return "Boxes with 4 or more givens", "there are", "boxes with 4 or more givens"
    if key.startswith("given_"):
        plural = DIGIT_PLURALS[int(key[len("given_"):]) - 1]
        return f"{plural.capitalize()} given", "there are", f"{plural} given"
    if key.startswith("method_"):
        name = key[len("method_"):]
        plural = METHOD_PLURALS.get(name, name.replace("_", " ").lower() + "s")
        return f"{plural.capitalize()} used", "the solution uses", plural
    return key, "there are", key


def _condition(lead, plural, threshold):
    if threshold == 1:
        return f"{lead} no {plural}"
    return f"{lead} fewer than {threshold} {plural}"


def _strength(rho):
    size = abs(rho)
    if size < 0.2:
        return "very weak"
    if size < 0.4:
        return "weak"
    if size < 0.6:
        return "moderate"
    if size < 0.8:
        return "strong"
    return "very strong"


def _formatP(p):
    return "<0.001" if p < 0.001 else f"{p:.3f}"


# ---------- the statistics ----------

def _bestSplit(values, seconds):
    """
    The 'fewer than N' threshold that splits the days most evenly (each side needs
    MIN_GROUP days), with the median time on each side. None if no split qualifies.
    """
    best = None
    for threshold in sorted(set(values))[1:]:
        low = [s for v, s in zip(values, seconds) if v < threshold]
        high = [s for v, s in zip(values, seconds) if v >= threshold]
        if len(low) < MIN_GROUP or len(high) < MIN_GROUP:
            continue
        imbalance = abs(len(low) - len(high))
        if best is None or imbalance < best[0]:
            best = (imbalance, threshold, low, high)
    if best is None:
        return None
    _, threshold, low, high = best
    lowMedian, highMedian = statistics.median(low), statistics.median(high)
    return {
        "threshold": threshold,
        "lowDays": len(low),
        "highDays": len(high),
        "lowMedian": lowMedian,
        "highMedian": highMedian,
        "diff": lowMedian - highMedian,  # positive: slower when the measure is low
    }


def adjustPValues(pvalues):
    """Benjamini-Hochberg adjusted p-values: the share of findings at or below each one
    that you'd expect to be flukes. Same order as the input."""
    n = len(pvalues)
    order = sorted(range(n), key=lambda i: pvalues[i])
    adjusted = [0.0] * n
    running = 1.0
    for rank in range(n, 0, -1):  # walk from the largest p-value down
        i = order[rank - 1]
        running = min(running, pvalues[i] * n / rank)
        adjusted[i] = running
    return adjusted


def _makeFinding(key, values, seconds, difficulty):
    if len(set(values)) < 2 or len(set(seconds)) < 2:
        return None  # a measure that never changes (or identical times) can't correlate
    rho, p = spearmanr(values, seconds)
    if rho != rho:  # NaN
        return None

    label, lead, plural = describeFeature(key)
    split = _bestSplit(values, seconds)
    # Use the split sentence only when it agrees with the correlation's direction
    # (more of the measure = slower means the low group should be faster) and is at least a second.
    if split and split["diff"] * rho < 0 and abs(split["diff"]) >= 1:
        higher = "higher" if split["diff"] > 0 else "lower"
        sentence = (f"Your time on {difficulty} tends to be {describeDuration(split['diff'])} {higher} "
                    f"when {_condition(lead, plural, split['threshold'])}.")
    else:
        direction = "rise" if rho > 0 else "fall"
        sentence = f"Your time on {difficulty} tends to {direction} as the number of {plural} goes up."

    return {
        "key": key,
        "label": label,
        "rho": float(rho),
        "p": float(p),
        "pText": _formatP(p),
        "q": None,       # adjusted p-value, filled in by analyzeDifficulty
        "tier": None,    # "clear", "possible" or None, filled in by analyzeDifficulty
        "strength": _strength(rho),
        "sentence": sentence,
        "split": split,
    }


def analyzeDifficulty(difficulty, rows, missing):
    seconds = [row["seconds"] for row in rows]
    enough = len(rows) >= MIN_DAYS

    findings = []
    if enough:
        keys = sorted({key for row in rows for key in row["features"]})
        for key in keys:
            values = [row["features"].get(key, 0) for row in rows]
            finding = _makeFinding(key, values, seconds, difficulty)
            if finding:
                findings.append(finding)
        for finding, q in zip(findings, adjustPValues([f["p"] for f in findings])):
            finding["q"] = q
            if q < ALPHA:
                finding["tier"] = "clear"
            elif finding["p"] < ALPHA:
                finding["tier"] = "possible"
        findings.sort(key=lambda f: (-abs(f["rho"]), f["key"]))

    table = [{
        "date": row["date"],
        "time": convertToMinutes(row["seconds"]),
        "givens": row["features"]["total_givens"],
        "sparse": row["features"]["boxes_le1"],
        "dense": row["features"]["boxes_ge4"],
        "steps": row["features"]["total_steps"],
        "solved": row["solved"],
    } for row in sorted(rows, key=lambda r: r["date"], reverse=True)]

    return {
        "difficulty": difficulty,
        "days": len(rows),
        "missingPuzzle": missing,
        "enough": enough,
        "typical": convertToMinutes(statistics.median(seconds)) if seconds else None,
        "clearPatterns": [f for f in findings if f["tier"] == "clear"][:MAX_PATTERNS],
        "possiblePatterns": [f for f in findings if f["tier"] == "possible"][:MAX_PATTERNS],
        "findings": findings,
        "tested": len(findings),
        "expectedByChance": round(len(findings) * ALPHA, 1),
        "table": table,
    }


def analyze(puzzles, times):
    """The whole report: {"easy": {...}, "medium": {...}, "hard": {...}}."""
    rows, missing = buildRows(puzzles, times)
    return {d: analyzeDifficulty(d, rows[d], missing[d]) for d in DIFFICULTIES}
