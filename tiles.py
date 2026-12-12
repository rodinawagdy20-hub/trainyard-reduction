"""Tile vocabulary for our Trainyard model.

A level is a rectangular grid of cells.  Every cell is a small dict so that it
can be written to JSON directly:

    {"type": "rail", "sides": ["E", "W"]}
    {"type": "cross"}
    {"type": "merge", "sides": ["E", "N", "W"]}
    {"type": "splitter", "entrance": "W", "exits": ["E", "N"]}
    {"type": "spawn", "dir": "E", "trains": 1}
    {"type": "arrival", "entrance": "W", "capacity": 1, "filled": 0}
    {"type": "rock"}
    {"type": "empty"}

Directions are "N", "S", "E", "W".  For a rail, "sides" are the sides of the
cell the rail piece connects.  Two connected sides make a straight or a turn,
three connected sides make a merge cell (see simulator.py for the rule).
"""

DIRS = {"N": (-1, 0), "S": (1, 0), "E": (0, 1), "W": (0, -1)}
OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E"}

EMPTY = {"type": "empty"}


def rail(*sides):
    """A rail piece joining two (or three) sides of the cell."""
    return {"type": "rail", "sides": sorted(sides)}


def cross():
    """Two independent rails crossing: W-E and N-S."""
    return {"type": "cross"}


def merge(*sides):
    """A three-way cell: two trains must enter at the same time."""
    assert len(set(sides)) == 3
    return {"type": "merge", "sides": sorted(sides)}


def splitter(entrance, *exits):
    """One entrance, two exits: the train that enters is duplicated."""
    assert len(set(exits)) == 2
    return {"type": "splitter", "entrance": entrance, "exits": sorted(exits)}


def spawn(direction, trains=1):
    return {"type": "spawn", "dir": direction, "trains": trains}


def arrival(entrance, capacity=1):
    return {"type": "arrival", "entrance": entrance, "capacity": capacity,
            "filled": 0}


def rock():
    return {"type": "rock"}


def direction_from_to(a, b):
    """Direction you move in to go from cell a to the neighbouring cell b."""
    dr, dc = b[0] - a[0], b[1] - a[1]
    for name, (ddr, ddc) in DIRS.items():
        if (dr, dc) == (ddr, ddc):
            return name
    raise ValueError("cells %r and %r are not neighbours" % (a, b))


# --------------------------------------------------------------------------
# Drawing
# --------------------------------------------------------------------------

# keys are sorted tuples of sides, so look them up with tuple(sorted(sides))
_UNICODE_RAIL = {
    ("N", "S"): "\u2502", ("E", "W"): "\u2500",
    ("E", "S"): "\u250c", ("S", "W"): "\u2510",
    ("E", "N"): "\u2514", ("N", "W"): "\u2518",
}
_UNICODE_MERGE = {
    ("E", "N", "S"): "\u251c", ("N", "S", "W"): "\u2524",
    ("E", "N", "W"): "\u2534", ("E", "S", "W"): "\u252c",
}
_ASCII_RAIL = {
    ("N", "S"): "|", ("E", "W"): "-",
    ("E", "S"): "/", ("S", "W"): "\\",
    ("E", "N"): "\\", ("N", "W"): "/",
}


def char(cell, ascii_only=False):
    kind = cell["type"]
    if kind == "empty":
        return " "
    if kind == "rock":
        return "#"
    if kind == "spawn":
        return ">" if ascii_only else "\u25b6"
    if kind == "arrival":
        return "A"
    if kind == "cross":
        return "+"
    if kind == "splitter":
        return "*"
    sides = tuple(sorted(cell["sides"]))
    if kind == "rail":
        table = _ASCII_RAIL if ascii_only else _UNICODE_RAIL
        return table.get(sides, "?")
    if kind == "merge":
        if ascii_only:
            return "+"
        return _UNICODE_MERGE.get(sides, "?")
    return "?"
