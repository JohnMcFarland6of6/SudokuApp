"""Turns a Sudoku + its solver steps into plain JSON for the browser.

Instead of the browser applying/undoing each step (what GUI.py did with the
linked list), we record a full snapshot of the board after every step.
Stepping forward/back in the page is then just moving an index.

Cells are addressed by a flat index: row * 9 + col.
Candidates are stored as a 9-bit mask: bit (d-1) set means digit d is a candidate.
"""
from explainer import Step, EliminationStep, UnitType
from puzzle_features import extractFeatures


def _idx(cell):
    return cell.x * 9 + cell.y


def _snapshot(puzzle):
    values, masks = [], []
    for row in puzzle.grid:
        for cell in row:
            values.append(cell.solution)
            mask = 0
            for d in cell.candidates:
                mask |= 1 << (d - 1)
            masks.append(mask)
    return {"v": values, "c": masks}


def _unitCells(cell, unitType):
    if unitType == UnitType.ROW:
        return cell.getRow().cells
    if unitType == UnitType.COL:
        return cell.getCol().cells
    if unitType == UnitType.BOX:
        return cell.getBox().cells
    return []


def _describe(step, before):
    """Everything the page needs to highlight a step, computed against the
    board as it looked *before* the step was applied."""
    if isinstance(step, Step):
        focus = [step.cell]
        anchor = step.cell
    else:
        focus = list(step.cells)
        anchor = step.cells[0]

    focusIdx = [_idx(c) for c in focus]
    unit = [_idx(c) for c in _unitCells(anchor, step.unit)
            if before["v"][_idx(c)] == 0 and _idx(c) not in focusIdx]

    info = {
        "method": step.explanation.name,
        "text": str(step),
        "focus": focusIdx,
        "unit": unit,
    }
    if isinstance(step, Step):
        info["kind"] = "place"
        info["digit"] = step.solution
    else:
        info["kind"] = "eliminate"
        info["digits"] = list(step.solutions)
    return info


def buildTimeline(puzzle, name):
    """Solve `puzzle` and return a JSON-serialisable dict describing every step."""
    puzzle.getCandidates()
    states = [_snapshot(puzzle)]
    recorded = []

    # snapshot the board right after each step is applied
    linkedList = puzzle.linkedList
    originalAddTail = linkedList.addTail

    def addTailAndSnapshot(node):
        originalAddTail(node)
        recorded.append(node.data)
        states.append(_snapshot(puzzle))

    linkedList.addTail = addTailAndSnapshot
    try:
        puzzle.solve()
    finally:
        linkedList.addTail = originalAddTail

    steps = [_describe(step, states[i]) for i, step in enumerate(recorded)]
    return {
        "name": name,
        "given": [1 if v else 0 for v in states[0]["v"]],
        "states": states,
        "steps": steps,
        "features": extractFeatures(states[0]["v"], steps),
        "solved": puzzle.isSolved(),
    }
