"""Flask app with three parts:
  /solver    step-by-step Sudoku solver (also saves each day's puzzles as JSON)
  /stats     your times (and /stats/input to add them)
  /analysis  what the saved puzzles say about your times
"""
import threading
from datetime import date

from flask import Flask, abort, flash, jsonify, redirect, render_template, request, url_for

import analysis
import puzzle_store
import stats
from models import db
from sudoku_scraper import getPuzzles
from timefmt import convertToSeconds
from web_export import buildTimeline

app = Flask(__name__)
app.secret_key = "local-only-secret"  # only signs the flash messages; this app runs on your own machine
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///lab.db"  # ends up in instance/lab.db
db.init_app(app)

with app.app_context():
    db.create_all()

PUZZLE_NAMES = ["Easy", "Medium", "Hard"]
_cache = {"date": None, "payload": None}
_lock = threading.Lock()


@app.template_filter("longdate")
def longdate(d):
    return f"{d.strftime('%B')} {d.day}, {d.year}"


@app.template_filter("shortdate")
def shortdate(d):
    return f"{d.strftime('%b')} {d.day}"


@app.template_filter("numericdate")
def numericdate(d):
    return d.strftime("%m/%d/%y")


# ---------------------------------------------------------------- solver

def _buildPayload(today):
    puzzles, source = getPuzzles()  # source is "nyt" or "sample"
    timelines = [buildTimeline(p, PUZZLE_NAMES[i]) for i, p in enumerate(puzzles)]
    if source == "nyt":
        # Only real puzzles are saved. The built-in samples aren't what you actually
        # played, so saving them under today's date would poison the analysis.
        for name, timeline in zip(PUZZLE_NAMES, timelines):
            try:
                puzzle_store.savePuzzle(today, name, source, timeline)
            except OSError as error:
                print(f"Could not save the {name} puzzle for the analysis: {error}")
    return {"source": source, "date": today, "puzzles": timelines}


def getPayload():
    """Scrape, solve and save once per day, then serve from memory."""
    today = date.today().isoformat()
    with _lock:
        if _cache["date"] != today or _cache["payload"] is None:
            _cache["payload"] = _buildPayload(today)
            _cache["date"] = today
        return _cache["payload"]


@app.route("/")
def home():
    return redirect(url_for("solver"))


@app.route("/solver")
def solver():
    return render_template("solver.html")


@app.route("/api/puzzles")
def puzzles():
    return jsonify(getPayload())


# ---------------------------------------------------------------- stats

@app.route("/stats")
@app.route("/stats/day/<day>")
def stats_page(day=None):
    try:
        shown = date.fromisoformat(day) if day else date.today()
    except ValueError:
        abort(404)

    row = stats.getDay(shown)
    return render_template(
        "stats.html",
        day=shown,
        daily=stats.getDailyStats(row) if row else None,
        overall=stats.getOverallStats(),
        bestDay=stats.getBestDay(),
        worstDay=stats.getWorstDay(),
        week=stats.getWeekStats(),
        difficulties=stats.DIFFICULTIES,
    )


@app.route("/stats/input", methods=["GET", "POST"])
def enter_times():
    form = {}
    if request.method == "POST":
        form = request.form
        try:
            day = date.fromisoformat(form.get("day", ""))
        except ValueError:
            day = None

        times = {d: convertToSeconds(form.get(d, "")) for d in stats.DIFFICULTIES}
        unreadable = [d.title() for d, seconds in times.items() if seconds is None]

        if day is None or day > date.today():
            flash("Pick a date that isn't in the future.", "error")
        elif unreadable:
            flash(f"Couldn't read the {' and '.join(unreadable)} time. Use minutes:seconds, like 4:32.", "error")
        else:
            replaced = stats.saveTimes(day, times["easy"], times["medium"], times["hard"])
            flash(f"{'Replaced' if replaced else 'Saved'} the times for {day.strftime('%m/%d/%y')}.", "success")
            noPuzzle = [d.title() for d in stats.DIFFICULTIES if not puzzle_store.hasPuzzle(day.isoformat(), d)]
            if noPuzzle:
                flash(f"No puzzle was saved for {', '.join(noPuzzle)} on that day, so those times won't be part "
                      "of the analysis. Puzzles are saved when the app starts or the Solver page loads.", "info")
            return redirect(url_for("enter_times"))

    return render_template("enter_times.html", today=date.today().isoformat(),
                           form=form, difficulties=stats.DIFFICULTIES)


@app.route("/api/distribution/<day>")
def distribution(day):
    try:
        dayDate = date.fromisoformat(day)
    except ValueError:
        return jsonify(error="That isn't a valid date."), 400

    total = stats.countDays()
    if total < stats.MIN_DAYS_FOR_CHART:
        return jsonify(error=f"The chart needs at least {stats.MIN_DAYS_FOR_CHART} days of times; you have {total}."), 404
    try:
        return jsonify(stats.getKdeData(dayDate))
    except ValueError as error:
        return jsonify(error=str(error)), 404


# ---------------------------------------------------------------- analysis

@app.route("/analysis")
def analysis_page():
    report = analysis.analyze(puzzle_store.loadPuzzles(), stats.getAllTimes())
    return render_template("analysis.html", report=report, minDays=analysis.MIN_DAYS,
                           difficulties=analysis.DIFFICULTIES)
