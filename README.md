# Sudoku Solver, Stats and Analysis

A browser app with three parts:

- **Solver** fetches the New York Times Easy, Medium and Hard puzzles, solves each one with human-style techniques, and lets you step through the solution one move at a time with an explanation of every step.
- **Stats** is where you log your own solve times and see averages, bests, worsts, and where each day falls among all your days.
- **Analysis** compares your times with how each puzzle was built (how many of each digit were given, how the givens are spread over the boxes, which techniques the solution needed) and reports patterns like *"your time on easy tends to be 20 seconds higher when there are fewer than 5 ones given."*

## How the three parts fit together

Every day the solver saves each puzzle it solves to `data/puzzles/<date>_<level>.json`: the puzzle, the full list of solving steps, and a set of counts (below). When you log your times on the Stats page, the Analysis page joins the two by date and level and looks for relationships between the counts and your time.

Puzzles are saved when the app starts and when the Solver page loads, so run the app on each day you play. A day you log times for but never ran the app has no saved puzzle and is left out of the analysis (the page tells you how many days that is). You can fill those days in afterwards; see [Adding puzzles for past days](#adding-puzzles-for-past-days). The built-in sample puzzles are never saved, since they aren't what you actually played.

### What gets counted for every puzzle

- how many times each technique was used (forced digit, hidden single, naked pair, line-box reduction, box-line reduction) and the total number of steps
- how many of each digit 1-9 are given, and the total number of givens
- how many boxes have 1 or fewer givens
- how many boxes have 4 or more givens

```json
{
  "date": "2026-12-30",
  "difficulty": "hard",
  "source": "nyt",
  "puzzle": "020000137049201050030500090000000004301004000004093700010000000200000960000065000",
  "solved": true,
  "features": {
    "method_counts": {"FORCED_DIGIT": 36, "HIDDEN_SINGLE": 19, "NAKED_PAIR": 1,
                      "LINE_BOX_REDUCTION": 2, "BOX_LINE_REDUCTION": 1},
    "total_steps": 59,
    "given_counts": {"1": 4, "2": 3, "3": 4, "4": 4, "5": 3, "6": 2, "7": 2, "8": 0, "9": 4},
    "total_givens": 26,
    "boxes_with_1_or_fewer_givens": 0,
    "boxes_with_4_or_more_givens": 2,
    "givens_per_box": [4, 3, 5, 3, 3, 2, 2, 2, 2]
  },
  "steps": [ {"method": "HIDDEN_SINGLE", "text": "The cell at row 3, column 1 is 1 because ...", "focus": [18], "...": "..."} ]
}
```

### How the analysis decides what counts as a pattern

For each level separately, once there are at least 10 days with both a time and a saved puzzle:

1. Each measure (13 to 18 of them, depending on which techniques the puzzles needed) gets a Spearman rank correlation with your time. Rank correlation is used so one interrupted game (a 40-minute "easy") can't distort the result.
2. For each measure the page also finds the "fewer than N" cutoff that splits your days most evenly (at least 3 days per side) and compares the median time on each side. That produces the plain-English sentence.
3. Testing this many measures at once means a few will look meaningful by luck. A measure is a **clear pattern** only if it still passes after a Benjamini-Hochberg correction. Measures that pass only before the correction are listed as **possible patterns** and labelled as maybe chance.

This takes a lot of data. In a simulation with realistic day-to-day variation (45 seconds of noise on a 5-minute puzzle), a measure that really adds a minute to your time was reported as a clear pattern in about 3 of 4 runs after 60 days. One that adds 30 seconds was reported as clear in about 1 of 5 runs after 60 days and 2 of 5 after 120. Smaller effects, like the 20-second example above, take longer still. "Possible patterns" appear sooner and are worth watching, but treat them as hints until they hold up.

If the solver gets stuck on a hard puzzle, that puzzle's technique counts only cover the part it solved.

## Adding puzzles for past days

If you logged times on days the app wasn't running, `backfill.py` can create the missing puzzle files from the grids. Put one puzzle per line in a text file:

```
# date  level  grid (81 digits, 0 or . for empty, or a list like [0,8,3,...])
2026-12-29 easy 083095410001800059095000062070004900000070000309600500108400705964750031000010008
2026-12-29 medium 000300506000005000079408000080006000000920008690503020103000069400000700020000300
```

then run:

```bash
python backfill.py puzzles.txt
```

Each line is checked (right length, no repeated digit in a row, column or box), solved, and saved exactly like a puzzle the app fetched itself, but marked `"source": "archive"`. Existing files are skipped unless you add `--overwrite`. Lines with problems are reported and the rest still import.

Make sure the date on each line is the date you logged your time under, and that the grids are really the puzzles you played. A third-party archive can differ from the NYT puzzle, so compare one day first: the grid for today from the archive should match `puzzle` in `data/puzzles/<today>_easy.json` (which the app fetched from the NYT itself).

## Requirements

- [Python](https://www.python.org/downloads/) **3.10 or newer** (the code uses `match` statements)
- [Git](https://git-scm.com/downloads)
- A web browser

## Run it

### 1. Clone the repository

```bash
git clone https://github.com/<your-username>/<your-repo>.git
cd <your-repo>
```

### 2. Create a virtual environment (recommended)

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

> On Windows, if PowerShell refuses to run the activate script, run
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once and try again.

### 3. Install the dependencies

```bash
pip install -r requirements.txt
```

### 4. Start the app

```bash
python main.py
```

Your browser should open to **http://127.0.0.1:8000**. If it doesn't, paste that address into your browser. Press `Ctrl+C` in the terminal to stop the server.

The first load each day can take a few seconds while the app fetches, solves and saves the day's puzzles.

### Bringing over times you already logged

The old stats app kept its database at `instance/lab.db`. Copy that file into this project's `instance/` folder (create the folder if it isn't there) before the first run and your history comes with it.

## Project layout

```
.
├── main.py               Starts the server, opens your browser, and fetches today's puzzles
├── server.py             Flask app: all the pages and the two JSON endpoints
├── models.py             DailyStats table (your times, in seconds)
├── stats.py              Every database query the Stats pages use
├── analysis.py           Correlations between puzzle counts and your times
├── puzzle_features.py    Counts givens, boxes and techniques for a puzzle
├── puzzle_store.py       Saves and loads the per-puzzle JSON files
├── backfill.py           Imports puzzles for past days from a text file
├── timefmt.py            Reads "4:32" into seconds and formats times for display
├── web_export.py         Solves a puzzle and records a board snapshot after every step
├── sudoku_scraper.py     Downloads the NYT puzzles (with a sample-puzzle fallback)
├── sudoku_model.py       Sudoku, Unit and Cell classes and the solving techniques
├── explainer.py          Step types and the plain-English explanations
├── double_linked_list.py Linked list that stores the solution steps
├── requirements.txt      Python dependencies
├── templates/            base, solver, stats, enter_times, analysis
├── static/
│   ├── css/              base (shared), solver, stats, analysis
│   └── js/               solver.js (step-through board), stats.js (distribution chart)
├── tests/                Unit tests for the counting, storage and analysis code
├── data/puzzles/         Created on first run: one JSON file per puzzle (not committed)
└── instance/lab.db       Created on first run: your times (not committed)
```

## Tests

```bash
python -m unittest discover tests
```

These cover time parsing, the givens/box/technique counts (checked against the real solver), the JSON store, and the analysis, including a check that data with no real effect rarely produces a "clear pattern".

## Troubleshooting

**The menu says "built-in sample puzzles".**
The NYT page couldn't be fetched or parsed. Look in the terminal for a line starting with `Could not load NYT puzzles`, which gives the reason. Samples are not saved for the analysis. Once you're back online, stop the app and start it again; the day's puzzles are fetched and saved on startup.

**The Analysis page says "Needs N more days".**
It needs 10 days per level that have both a time on the Stats page and a saved puzzle. Days logged without the app running that day don't count.

**The chart on the Stats page is missing.**
It needs at least 10 days of times and an internet connection (the chart library loads from a CDN). The page says which one is missing.

**`ModuleNotFoundError`.**
Make sure you ran `pip install -r requirements.txt` with your virtual environment active.

**Something else is already using port 8000.**
Change the port in `main.py`:

```python
PORT = 8765
```

and open `http://127.0.0.1:8765`.

## Notes

- The server is Flask's built-in development server, which is fine for running locally but isn't meant for public hosting.
- If you leave the app running overnight, open the Solver page once the next day so that day's puzzles are fetched and saved.
- Puzzles are fetched from the New York Times Sudoku page for personal and educational use. Please respect their terms of service.
