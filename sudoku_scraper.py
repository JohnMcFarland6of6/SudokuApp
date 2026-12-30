import numpy as np
import bs4
import requests

from sudoku_model import Sudoku, Cell

NYT_URL = "https://www.nytimes.com/puzzles/sudoku/easy"

# Used when the NYT page can't be fetched or parsed (offline, layout change, blocked, ...).
# Order matches getPuzzles(): easy, medium, hard.
FALLBACK_PUZZLES = [
    "083095410001800059095000062070004900000070000309600500108400705964750031000010008",
    "000300506000005000079408000080006000000920008690503020103000069400000700020000300",
    "020000137049201050030500090000000004301004000004093700010000000200000960000065000",
]


def getPuzzles():
    """Returns (puzzles, source) where puzzles is [easy, medium, hard] and
    source is "nyt" or "sample"."""
    try:
        puzzleList = getGameData()
        if len(puzzleList) < 3 or any(len(p) != 81 for p in puzzleList[:3]):
            raise ValueError("unexpected puzzle data")
        puzzleList = puzzleList[:3]
        # the page lists them as | 0: easy | 1: hard | 2: medium |
        puzzleList[1], puzzleList[2] = puzzleList[2], puzzleList[1]
        source = "nyt"
    except Exception as error:
        print(f"Could not load NYT puzzles ({error}); using sample puzzles.")
        puzzleList = [[int(ch) for ch in puzzle] for puzzle in FALLBACK_PUZZLES]
        source = "sample"

    puzzles = []
    for i, puzzle in enumerate(puzzleList):
        puzzles.append(listToPuzzle(puzzle))
        puzzles[i].difficulty = i
    return puzzles, source


def getGameData():
    nytHTML = requests.get(NYT_URL, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
    nytHTML.raise_for_status()
    soup = bs4.BeautifulSoup(nytHTML.text, 'html.parser')
    lines = str(soup.prettify()).splitlines()

    gameData = ""
    for line in lines:
        if "gameData" in line:
            gameData = line
            break
    puzzles = gameData.split('"puzzle":[')
    puzzles.pop(0)
    for i in range(len(puzzles)): #scrub string
        scrubbedPuzzle = puzzles[i].split("]")
        puzzles[i] = scrubbedPuzzle[0]

    for i in range(len(puzzles)): #string to int
        puzzles[i] = puzzles[i].split(",")
        for j in range(len(puzzles[i])):
            puzzles[i][j] = int(puzzles[i][j])

    return puzzles # | 0: easy | 1: hard | 2: medium |


def listToPuzzle(puzzleList):
    COLS = 9
    ROWS = 9
    puzzle = Sudoku(np.empty((9,9), dtype= object))
    for i in range(ROWS):
        for j in range(COLS):

            if puzzleList[i*COLS + j] != 0:
                puzzle.grid[i][j] = Cell(i, j, puzzleList[i*COLS + j], [], puzzle, True)

            else:
                puzzle.grid[i][j] = Cell(i, j, 0, [1,2,3,4,5,6,7,8,9], puzzle)

    return puzzle
