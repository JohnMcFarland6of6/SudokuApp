"""Run from the project folder with:  python -m unittest discover tests"""
import json
import random
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import analysis
import backfill
import puzzle_store
from explainer import Method
from puzzle_features import boxIndex, extractFeatures
from sudoku_scraper import FALLBACK_PUZZLES, listToPuzzle
from timefmt import convertToMinutes, convertToSeconds, describeDuration
from web_export import buildTimeline


class TimeFormatting(unittest.TestCase):
    def test_parses_minutes_and_seconds(self):
        self.assertEqual(convertToSeconds("4:32"), 272)
        self.assertEqual(convertToSeconds(" 75:05 "), 75 * 60 + 5)

    def test_rejects_bad_input(self):
        for text in ["", None, "432", "4:5", "4:60", "0:00", "a:bc", "-1:30", "1:2:3"]:
            self.assertIsNone(convertToSeconds(text), text)

    def test_formats(self):
        self.assertEqual(convertToMinutes(272), "4:32")
        self.assertEqual(convertToMinutes(65.4), "1:05")
        self.assertEqual(describeDuration(1), "1 second")
        self.assertEqual(describeDuration(20), "20 seconds")
        self.assertEqual(describeDuration(95), "1 min 35 sec")
        self.assertEqual(describeDuration(120), "2 min")


class Features(unittest.TestCase):
    def test_box_index(self):
        self.assertEqual(boxIndex(0), 0)
        self.assertEqual(boxIndex(8), 2)
        self.assertEqual(boxIndex(27), 3)
        self.assertEqual(boxIndex(80), 8)
        self.assertEqual(boxIndex(4 * 9 + 4), 4)

    def test_counts_on_a_hand_made_grid(self):
        grid = [0] * 81
        grid[0] = grid[1] = grid[2] = grid[9] = 1      # four 1s, all in box 0
        grid[40] = 5                                   # one 5 in the centre box
        steps = [{"method": "FORCED_DIGIT"}, {"method": "FORCED_DIGIT"}, {"method": "NAKED_PAIR"}]
        f = extractFeatures(grid, steps)
        self.assertEqual(f["given_counts"]["1"], 4)
        self.assertEqual(f["given_counts"]["5"], 1)
        self.assertEqual(f["total_givens"], 5)
        self.assertEqual(f["givens_per_box"], [4, 0, 0, 0, 1, 0, 0, 0, 0])
        self.assertEqual(f["boxes_with_4_or_more_givens"], 1)
        self.assertEqual(f["boxes_with_1_or_fewer_givens"], 8)  # 0 and 1 both count
        self.assertEqual(f["method_counts"]["FORCED_DIGIT"], 2)
        self.assertEqual(f["method_counts"]["NAKED_PAIR"], 1)
        self.assertEqual(f["method_counts"]["HIDDEN_SINGLE"], 0)
        self.assertEqual(f["total_steps"], 3)

    def test_every_method_is_listed(self):
        f = extractFeatures([0] * 81, [])
        self.assertEqual(set(f["method_counts"]), {m.name for m in Method})


class RealSolver(unittest.TestCase):
    def test_features_match_the_actual_steps(self):
        for name, text in zip(["Easy", "Medium", "Hard"], FALLBACK_PUZZLES):
            grid = [int(c) for c in text]
            timeline = buildTimeline(listToPuzzle(grid), name)
            f = timeline["features"]
            self.assertEqual(f["total_steps"], len(timeline["steps"]))
            self.assertEqual(sum(f["method_counts"].values()), len(timeline["steps"]))
            for digit in range(1, 10):
                self.assertEqual(f["given_counts"][str(digit)], grid.count(digit))
            json.dumps(timeline)  # must be JSON-safe


class Store(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.original = puzzle_store.DATA_DIR
        puzzle_store.DATA_DIR = Path(self.tmp.name) / "puzzles"

    def tearDown(self):
        puzzle_store.DATA_DIR = self.original
        self.tmp.cleanup()

    def test_round_trip(self):
        grid = [int(c) for c in FALLBACK_PUZZLES[0]]
        timeline = buildTimeline(listToPuzzle(grid), "Easy")
        self.assertFalse(puzzle_store.hasPuzzle("2026-12-30", "Easy"))
        path = puzzle_store.savePuzzle("2026-12-30", "Easy", "nyt", timeline)
        self.assertEqual(path.name, "2026-12-30_easy.json")
        self.assertTrue(puzzle_store.hasPuzzle("2026-12-30", "easy"))
        records = puzzle_store.loadPuzzles()
        self.assertEqual(len(records), 1)
        r = records[0]
        self.assertEqual((r["date"], r["difficulty"], r["source"]), ("2026-12-30", "easy", "nyt"))
        self.assertEqual(r["puzzle"], FALLBACK_PUZZLES[0])
        self.assertEqual(r["features"], timeline["features"])
        self.assertEqual(len(r["steps"]), len(timeline["steps"]))

    def test_broken_files_are_skipped(self):
        puzzle_store.DATA_DIR.mkdir(parents=True)
        (puzzle_store.DATA_DIR / "bad.json").write_text("{not json")
        (puzzle_store.DATA_DIR / "list.json").write_text("[1, 2]")
        (puzzle_store.DATA_DIR / "partial.json").write_text('{"date": "2026-01-01"}')
        self.assertEqual(puzzle_store.loadPuzzles(), [])

    def test_empty_folder(self):
        self.assertEqual(puzzle_store.loadPuzzles(), [])


class Backfill(unittest.TestCase):
    EASY, MEDIUM = FALLBACK_PUZZLES[0], FALLBACK_PUZZLES[1]

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.original = puzzle_store.DATA_DIR
        puzzle_store.DATA_DIR = Path(self.tmp.name) / "puzzles"

    def tearDown(self):
        puzzle_store.DATA_DIR = self.original
        self.tmp.cleanup()

    def test_grid_formats(self):
        listForm = "[" + ",".join(self.EASY) + "]"
        self.assertEqual(backfill.parseGrid(self.EASY), backfill.parseGrid(listForm))
        self.assertEqual(backfill.parseGrid(self.EASY.replace("0", ".")), backfill.parseGrid(self.EASY))
        with self.assertRaises(ValueError):
            backfill.parseGrid(self.EASY[:-1])

    def test_consistency_check_catches_a_repeat(self):
        grid = backfill.parseGrid(self.EASY)
        self.assertTrue(backfill.isConsistent(grid))
        bad = list(grid)
        first = next(i for i, v in enumerate(bad) if v)
        row = first // 9
        empty = next(i for i in range(row * 9, row * 9 + 9) if bad[i] == 0)
        bad[empty] = bad[first]               # same digit twice in one row
        self.assertFalse(backfill.isConsistent(bad))

    def test_import_saves_files_the_analysis_can_use(self):
        lines = [f"# comment", "", f"2026-12-29 easy {self.EASY}", f"2026-12-29 MEDIUM {self.MEDIUM}"]
        saved, skipped, problems = backfill.importLines(lines)
        self.assertEqual((len(saved), skipped, problems), (2, [], []))
        records = {r["difficulty"]: r for r in puzzle_store.loadPuzzles()}
        self.assertEqual(records["easy"]["source"], "archive")
        self.assertEqual(records["easy"]["puzzle"], self.EASY)
        self.assertEqual(records["medium"]["features"]["total_givens"], sum(c != "0" for c in self.MEDIUM))
        # same lines again: nothing is overwritten unless asked
        saved, skipped, problems = backfill.importLines(lines)
        self.assertEqual((len(saved), len(skipped)), (0, 2))
        saved, skipped, problems = backfill.importLines(lines, overwrite=True)
        self.assertEqual(len(saved), 2)

    def test_bad_lines_are_reported_not_fatal(self):
        lines = ["2026-12-29 easy 123", "2026-13-40 easy " + self.EASY, "2026-12-29 brutal " + self.EASY,
                 "just words", f"2026-12-28 hard {self.EASY}"]
        saved, skipped, problems = backfill.importLines(lines)
        self.assertEqual(len(problems), 4)
        self.assertEqual(len(saved), 1)


def fakeRecord(day, difficulty, ones, rng, source="nyt"):
    counts = {str(d): rng.randint(2, 5) for d in range(1, 10)}
    counts["1"] = ones
    return {
        "date": day, "difficulty": difficulty, "source": source, "solved": True,
        "features": {
            "method_counts": {m.name: 0 for m in Method},      # never used -> must be skipped
            "total_steps": rng.randint(40, 60),
            "given_counts": counts,
            "total_givens": sum(counts.values()),
            "boxes_with_1_or_fewer_givens": rng.randint(0, 2),
            "boxes_with_4_or_more_givens": rng.randint(1, 4),
        },
    }


def makeDays(n, effect, seed=1):
    """n days of easy puzzles; time is 45s slower when fewer than 3 ones are given."""
    rng = random.Random(seed)
    puzzles, times = [], {}
    for i in range(n):
        day = f"2026-11-{i + 1:02d}"
        ones = rng.randint(1, 6)
        puzzles.append(fakeRecord(day, "easy", ones, rng))
        times[day] = {"easy": 300 + (effect if ones < 3 else 0) + rng.randint(-10, 10)}
    return puzzles, times


class Analysis(unittest.TestCase):
    def test_finds_a_planted_pattern(self):
        puzzles, times = makeDays(28, effect=45)
        report = analysis.analyze(puzzles, times)["easy"]
        self.assertTrue(report["enough"])
        self.assertEqual(report["days"], 28)
        top = report["clearPatterns"][0]
        self.assertEqual(top["tier"], "clear")
        self.assertEqual(top["key"], "given_1")
        self.assertLess(top["rho"], 0)       # more ones given -> faster
        self.assertLess(top["p"], 0.001)
        self.assertIn("higher when there are fewer than", top["sentence"])
        self.assertIn("ones given", top["sentence"])
        self.assertEqual(top["split"]["lowDays"] + top["split"]["highDays"], 28)
        self.assertGreater(top["split"]["diff"], 20)

    def test_luck_is_not_called_a_clear_pattern(self):
        # seed 7 has a raw p < 0.05 by chance; the correction must keep it out of "clear"
        puzzles, times = makeDays(28, effect=0, seed=7)
        report = analysis.analyze(puzzles, times)["easy"]
        self.assertEqual(report["clearPatterns"], [])
        self.assertTrue(report["possiblePatterns"])
        for finding in report["possiblePatterns"]:
            self.assertLess(finding["p"], analysis.ALPHA)
            self.assertGreaterEqual(finding["q"], analysis.ALPHA)

    def test_false_alarm_rate_stays_low(self):
        alarms = sum(bool(analysis.analyze(*makeDays(25, effect=0, seed=s))["easy"]["clearPatterns"])
                     for s in range(100, 200))
        self.assertLessEqual(alarms, 10)   # nominal 5%; 100 runs, so allow some slack

    def test_adjusted_p_values(self):
        # p = 0.01, 0.04, 0.03, 0.20 (n=4). Raw p*n/rank: 0.04, 0.0533 (p=.04), 0.06 (p=.03), 0.20;
        # stepping down from the largest keeps each no bigger than the one above it.
        q = analysis.adjustPValues([0.01, 0.04, 0.03, 0.20])
        self.assertAlmostEqual(q[0], 0.04)
        self.assertAlmostEqual(q[1], 0.16 / 3)
        self.assertAlmostEqual(q[2], 0.16 / 3)
        self.assertAlmostEqual(q[3], 0.20)
        self.assertEqual(analysis.adjustPValues([]), [])

    def test_constant_measures_are_skipped(self):
        puzzles, times = makeDays(20, effect=30)
        keys = {f["key"] for f in analysis.analyze(puzzles, times)["easy"]["findings"]}
        self.assertNotIn("method_NAKED_PAIR", keys)
        self.assertIn("given_1", keys)

    def test_needs_enough_days(self):
        puzzles, times = makeDays(analysis.MIN_DAYS - 1, effect=45)
        report = analysis.analyze(puzzles, times)["easy"]
        self.assertFalse(report["enough"])
        self.assertEqual(report["findings"], [])
        self.assertEqual((report["clearPatterns"], report["possiblePatterns"]), ([], []))
        self.assertEqual(report["days"], analysis.MIN_DAYS - 1)

    def test_days_without_a_saved_puzzle_are_counted_not_analyzed(self):
        puzzles, times = makeDays(12, effect=45)
        times["2026-10-01"] = {"easy": 250}     # a time, but no puzzle was ever saved
        report = analysis.analyze(puzzles, times)["easy"]
        self.assertEqual(report["days"], 12)
        self.assertEqual(report["missingPuzzle"], 1)

    def test_sample_puzzles_are_ignored(self):
        puzzles, times = makeDays(12, effect=45)
        puzzles[0]["source"] = "sample"
        report = analysis.analyze(puzzles, times)["easy"]
        self.assertEqual(report["days"], 11)
        self.assertEqual(report["missingPuzzle"], 1)

    def test_imported_archive_puzzles_count(self):
        puzzles, times = makeDays(12, effect=45)
        for record in puzzles:
            record["source"] = "archive"
        self.assertEqual(analysis.analyze(puzzles, times)["easy"]["days"], 12)

    def test_other_difficulties_are_independent(self):
        puzzles, times = makeDays(12, effect=45)
        report = analysis.analyze(puzzles, times)
        self.assertEqual(report["medium"]["days"], 0)
        self.assertIsNone(report["medium"]["typical"])
        self.assertEqual(report["hard"]["table"], [])

    def test_wording(self):
        self.assertEqual(analysis.describeFeature("given_6")[0], "Sixes given")
        self.assertEqual(analysis._condition("there are", "ones given", 1), "there are no ones given")
        self.assertEqual(analysis._condition("there are", "ones given", 5), "there are fewer than 5 ones given")
        label, lead, plural = analysis.describeFeature("method_NAKED_PAIR")
        self.assertEqual((lead, plural), ("the solution uses", "naked pairs"))
        self.assertEqual(analysis.describeFeature("method_SOMETHING_NEW")[2], "something news")  # graceful fallback

    def test_split_needs_enough_days_each_side(self):
        self.assertIsNone(analysis._bestSplit([1, 1, 1, 1, 2], [10, 11, 12, 13, 14]))
        split = analysis._bestSplit([1, 1, 1, 2, 2, 2], [60, 62, 64, 30, 32, 34])
        self.assertEqual(split["threshold"], 2)
        self.assertEqual(split["diff"], 62 - 32)


if __name__ == "__main__":
    unittest.main()
