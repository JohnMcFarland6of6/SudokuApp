"""Everything the stats pages ask the database. (Moved here from the old main_1.py.)

Times are stored in seconds. Anything shown on a page is turned into "m:ss" here.
"""
import statistics
from datetime import date, timedelta

import numpy as np
from numpy.linalg import LinAlgError
from scipy.stats import gaussian_kde
from sqlalchemy import func

from models import db, DailyStats
from timefmt import convertToMinutes

DIFFICULTIES = ("easy", "medium", "hard")
MIN_DAYS_FOR_CHART = 10


# ---------- reading and writing days ----------

def countDays():
    return db.session.scalar(db.select(func.count()).select_from(DailyStats))


def getDay(day):
    return db.session.get(DailyStats, day)


def saveTimes(day, easy, medium, hard):
    """Adds the day, or replaces its times if it's already there. Returns True if it replaced."""
    row = db.session.get(DailyStats, day)
    replaced = row is not None
    if replaced:
        row.easy, row.medium, row.hard = easy, medium, hard
    else:
        db.session.add(DailyStats(day=day, easy=easy, medium=medium, hard=hard))
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
    return replaced


def getAllTimes():
    """{"2026-12-30": {"easy": 212, "medium": 340, "hard": 615}, ...} for the analysis page."""
    rows = db.session.scalars(db.select(DailyStats).order_by(DailyStats.day)).all()
    return {row.day.isoformat(): {d: getattr(row, d) for d in DIFFICULTIES} for row in rows}


def getWeekStats():
    """The last 7 days that have times, newest first."""
    since = date.today() - timedelta(days=6)
    return db.session.scalars(
        db.select(DailyStats).where(DailyStats.day >= since).order_by(DailyStats.day.desc())
    ).all()


# ---------- one day ----------

def getDailyStats(row):
    return {
        d: {"time": convertToMinutes(getattr(row, d)), "percentile": getDifficultyPercentile(row, d)}
        for d in DIFFICULTIES
    }


def getDifficultyPercentile(row, difficulty):
    """Share of your *other* days that were slower than this one (None with only one day)."""
    total = countDays()
    if total < 2:
        return None
    column = getattr(DailyStats, difficulty)
    slower = db.session.scalar(
        db.select(func.count()).select_from(DailyStats).where(column > getattr(row, difficulty))
    )
    return round(slower / (total - 1) * 100)


# ---------- all days ----------

def getAvg(difficulty):
    return db.session.scalar(db.select(func.avg(getattr(DailyStats, difficulty))))


def getBestTime(difficulty):
    column = getattr(DailyStats, difficulty)
    return db.session.scalar(db.select(DailyStats).order_by(column.asc()).limit(1))


def getWorstTime(difficulty):
    column = getattr(DailyStats, difficulty)
    return db.session.scalar(db.select(DailyStats).order_by(column.desc()).limit(1))


def getOverallStats():
    """Average, best and worst for each difficulty. None until a day has been entered."""
    if countDays() == 0:
        return None
    overall = {}
    for d in DIFFICULTIES:
        best, worst = getBestTime(d), getWorstTime(d)
        overall[d] = {
            "average": convertToMinutes(getAvg(d)),
            "best": {"time": convertToMinutes(getattr(best, d)), "day": best.day},
            "worst": {"time": convertToMinutes(getattr(worst, d)), "day": worst.day},
        }
    return overall


# ---------- best / worst day, judged against your own averages ----------

def getStd(difficulty):
    values = db.session.scalars(db.select(getattr(DailyStats, difficulty))).all()
    return statistics.stdev(values) or 1  # all-identical times give 0; avoid dividing by it


def calculateZ(difficulty):  # builds a SQL expression, no calculation happens here
    column = getattr(DailyStats, difficulty)
    return (column - getAvg(difficulty)) / getStd(difficulty)


def makeZSum():  # also a SQL expression
    return calculateZ("easy") + calculateZ("medium") + calculateZ("hard")


def _dayByZ(descending):
    if countDays() < 2:  # a standard deviation needs at least two days
        return None
    zSum = makeZSum()
    order = zSum.desc() if descending else zSum.asc()
    row = db.session.scalar(db.select(DailyStats).order_by(order).limit(1))
    return {"day": row.day, "times": {d: convertToMinutes(getattr(row, d)) for d in DIFFICULTIES}}


def getBestDay():
    return _dayByZ(descending=False)


def getWorstDay():
    return _dayByZ(descending=True)


def getKdeData(day):
    """Curve of all your days plus where `day` falls on it (higher x = better).
    Raises ValueError with a message the page can show."""
    zSum = makeZSum()
    scores = np.array(db.session.scalars(db.select(zSum)).all(), dtype=float)
    todayScore = db.session.scalar(db.select(zSum).where(DailyStats.day == day))
    if todayScore is None:
        raise ValueError("No times were entered for that day.")

    scores = -scores
    todayScore = -float(todayScore)
    try:
        kde = gaussian_kde(scores)
    except (LinAlgError, ValueError):
        raise ValueError("Your days are too alike to draw a curve yet.")

    xs = np.linspace(scores.min() - 1, scores.max() + 1, 200)
    ys = kde(xs)
    return {
        "curve": [{"x": float(x), "y": float(y)} for x, y in zip(xs, ys)],
        "today": {"x": float(todayScore), "y": float(kde(todayScore)[0])},
    }
