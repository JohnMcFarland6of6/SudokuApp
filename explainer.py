#save meta data, to .json, function registry
from enum import Enum


def _cellName(cell):
    return f"row {cell.x+1}, column {cell.y+1}"


def _join(items, word="and"):
    items = [str(i) for i in items]
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + f" {word} " + items[-1]


class Step():
    def __init__(self, cell= None, solution= None, explanation= None, unit= None):
        self.cell = cell
        self.solution = solution
        self.explanation = explanation
        self.unit = unit
        self.peers = None
        self.finalCandidates = None
    def __str__(self):
        match self.explanation:
            case Method.FORCED_DIGIT:
                return f"The cell at {_cellName(self.cell)} is {self.solution} because this is the cell's only candidate."
            case Method.HIDDEN_SINGLE:
                return f"The cell at {_cellName(self.cell)} is {self.solution} because it is the only cell in its {self.unit} that can be a {self.solution}."

    def setPeers(self, peers):
        self.peers = peers

class EliminationStep():
    def __init__(self, cells= None, solutions= None, explanation= None, unit= None):
        self.cells = cells
        self.solutions = solutions
        self.explanation = explanation
        self.unit = unit
        self.peers = None
        self.eliminations = {}

    def __str__(self):
        cells = _join([_cellName(c) for c in self.cells])
        digits = _join(self.solutions)
        anyDigit = _join(self.solutions, "or")
        match self.explanation:
            case Method.BOX_LINE_REDUCTION:
                return (f"In this box, {digits} can only go in {cells}, which all sit in the same {self.unit}. "
                        f"So no other cell in that {self.unit} can be {anyDigit}.")
            case Method.LINE_BOX_REDUCTION:
                return (f"In this {self.unit}, {digits} can only go in {cells}, which all sit in the same box. "
                        f"So no other cell in that box can be {anyDigit}.")
            case Method.NAKED_PAIR:
                return (f"The cells at {cells} can only be {_join(self.solutions, 'or')}. "
                        f"Those two digits must go in these two cells, so no other cell in the {self.unit} can be {anyDigit}.")


class Method(Enum):
    FORCED_DIGIT = 1
    HIDDEN_SINGLE = 2
    NAKED_PAIR = 3
    LINE_BOX_REDUCTION = 4
    BOX_LINE_REDUCTION = 5

class UnitType(Enum):
    CELL = 0
    ROW = 1
    COL = 2
    BOX = 3

    def __str__(self):
        match self:
            case UnitType.CELL:
                return "cell"
            case UnitType.ROW:
                return "row"
            case UnitType.COL:
                return "column"
            case UnitType.BOX:
                return "box"


'''
1) add variable so we know if its row/col/box for reduction x
1) put steps in GUI x
2) make steps readable, don't include greyed boxes in reduction, etc x
2) reorganize logic so it does easier steps first x
3) program back button x
4) program naked pair or hidden subsets or both 

    a) loop through grid[i][j].widget and reset values when you go to each puzzle x
    b) run update with data from stepQueue and cell.widget.label x
    c) do something with candidate vs cell 
    d) back button 
    
    a) each cell holds a cell.original and cell.final 
    b) write better print funct for GUI
    c) make linked list instead of queue x
    d) make steps readable 
    e) make back button x

        
'''