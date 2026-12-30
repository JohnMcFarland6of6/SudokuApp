"""Counts the things about a puzzle that might change how long it takes to solve.

Works on plain lists and dicts (no solver classes), so it can be tested on its own.
"""
from explainer import Method


def boxIndex(i):
    """Flat cell index (row * 9 + col) -> box number 0-8, left to right, top to bottom."""
    return (i // 27) * 3 + (i % 9) // 3


def extractFeatures(given, steps):
    """
    given: the 81 starting values, row by row, 0 = empty.
    steps: the step dicts from web_export (each has a "method" name).
    """
    givenCounts = {str(digit): 0 for digit in range(1, 10)}
    perBox = [0] * 9
    for i, value in enumerate(given):
        if value:
            givenCounts[str(value)] += 1
            perBox[boxIndex(i)] += 1

    methodCounts = {method.name: 0 for method in Method}
    for step in steps:
        methodCounts[step["method"]] = methodCounts.get(step["method"], 0) + 1

    return {
        "method_counts": methodCounts,
        "total_steps": len(steps),
        "given_counts": givenCounts,
        "total_givens": sum(givenCounts.values()),
        "boxes_with_1_or_fewer_givens": sum(1 for n in perBox if n <= 1),
        "boxes_with_4_or_more_givens": sum(1 for n in perBox if n >= 4),
        "givens_per_box": perBox,
    }
