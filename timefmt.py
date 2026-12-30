"""Small helpers for reading and showing times. No Flask, no database."""
import re

_CLOCK = re.compile(r"^\s*(\d+):([0-5]\d)\s*$")


def convertToSeconds(text):
    """'4:32' -> 272. Returns None if the text isn't a positive m:ss time."""
    match = _CLOCK.match(text or "")
    if not match:
        return None
    total = int(match.group(1)) * 60 + int(match.group(2))
    return total if total > 0 else None


def convertToMinutes(seconds):
    """272 -> '4:32'. Accepts floats (averages) and shows an en dash for None."""
    if seconds is None:
        return "\u2013"
    seconds = int(round(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"


def describeDuration(seconds):
    """For sentences: 20 -> '20 seconds', 95 -> '1 min 35 sec'."""
    seconds = int(round(abs(seconds)))
    if seconds < 60:
        return f"{seconds} second{'' if seconds == 1 else 's'}"
    minutes, rest = divmod(seconds, 60)
    return f"{minutes} min {rest} sec" if rest else f"{minutes} min"
