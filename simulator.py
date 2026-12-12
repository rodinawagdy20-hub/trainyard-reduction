"""A small Trainyard simulator.

The rules implemented here are the ones the paper uses (section 2 and 4.2):

* time is discrete; at every step a train moves exactly one cell;
* a train follows the rail piece of the cell it enters: it must enter through
  one of the connected sides and it leaves through the other one;
* two trains that are on the same cell with the same direction merge into one;
* two trains that touch in any other way pass through each other;
* a train crashes if it enters an empty cell, a rock, a station from the wrong
  side, or an arrival station that is already full;
* the level is won when every train has reached an arrival station, no train is
  left moving, and every arrival station is exactly full.

Two tiles go beyond the game's basic pieces, and both are used by the paper's
construction:

``splitter``
    one entrance, two exits.  A train entering it is duplicated: one copy
    leaves through each exit.  This is how the paper's Cross-Satisfy gadget
    makes a copy of a row train that goes up a column.

``merge``
    a three-way rail.  A single train entering it has an ambiguous way out, so
    it crashes; the cell only works when two trains enter it **on the same
    step** through the two other sides, in which case they merge and leave
    through the third side.  This is exactly what the AND gadget needs, and it
    is why the reduction has to synchronise the trains that meet there.
"""

from .tiles import DIRS, OPPOSITE


class Train:
    __slots__ = ("r", "c", "d")

    def __init__(self, r, c, d):
        self.r, self.c, self.d = r, c, d

    def __repr__(self):
        return "Train(%d,%d,%s)" % (self.r, self.c, self.d)


class Result:
    def __init__(self, won, reason, steps, crash=None, arrivals=None):
        self.won = won
        self.reason = reason
        self.steps = steps
        self.crash = crash              # (row, col) or None
        self.arrivals = arrivals or []  # (row, col, filled, capacity)

    def __bool__(self):
        return self.won

    def __repr__(self):
        state = "WON" if self.won else "LOST"
        return "<Result %s %s after %d steps>" % (state, self.reason, self.steps)


class Level:
    """A grid of tiles plus the trains that will run on it."""

    def __init__(self, rows, name=""):
        # rows is a list of lists of cell dicts; cells are copied so that
        # running a level twice always gives the same answer.
        self.rows = [[dict(cell) for cell in row] for row in rows]
        self.height = len(self.rows)
        self.width = len(self.rows[0]) if self.rows else 0
        self.name = name

    # -- helpers ---------------------------------------------------------
    def cell(self, r, c):
        if 0 <= r < self.height and 0 <= c < self.width:
            return self.rows[r][c]
        return None

    def arrivals(self):
        out = []
        for r, row in enumerate(self.rows):
            for c, cell in enumerate(row):
                if cell["type"] == "arrival":
                    out.append((r, c, cell["filled"], cell["capacity"]))
        return out

    def run(self, max_steps=500000, trace=False):
        """Simulate until the level is won, lost, or the step budget runs out."""
        rows = [[dict(cell) for cell in row] for row in self.rows]
        trains = []
        steps = 0
        log = []

        def pending_spawns():
            for r, row in enumerate(rows):
                for c, cell in enumerate(row):
                    if cell["type"] == "spawn" and cell["trains"] > 0:
                        yield r, c, cell

        while True:
            if steps >= max_steps:
                return Result(False, "step limit reached", steps,
                              arrivals=self.arrivals())
            # 1. departure stations output their trains
            for r, c, cell in list(pending_spawns()):
                trains.append(Train(r, c, cell["dir"]))
                cell["trains"] -= 1
            if not trains:
                unfilled = [a for a in self._arrivals_of(rows)
                            if a[2] < a[3]]
                if unfilled:
                    return Result(False, "no trains left but %d arrival(s) "
                                  "not full" % len(unfilled), steps,
                                  arrivals=unfilled)
                if not any(True for _ in pending_spawns()):
                    return Result(True, "all arrival stations are full", steps,
                                  arrivals=self._arrivals_of(rows))
            steps += 1
            # 2. every train tries to move one cell
            targets = {}
            for t in trains:
                dr, dc = DIRS[t.d]
                targets.setdefault((t.r + dr, t.c + dc), []).append(t)
            moved = []
            for (nr, nc), group in targets.items():
                cell = rows[nr][nc] if (0 <= nr < self.height and
                                        0 <= nc < self.width) else None
                if cell is None or cell["type"] in ("empty", "rock"):
                    return Result(False, "train crashed into %s at (%d,%d)" %
                                  ("the border" if cell is None
                                   else cell["type"], nr, nc), steps,
                                  crash=(nr, nc), arrivals=self._arrivals_of(rows))
                out = self._enter(cell, group, nr, nc, steps, rows)
                if out is None:
                    return Result(False, "crash at (%d,%d)" % (nr, nc), steps,
                                  crash=(nr, nc), arrivals=self._arrivals_of(rows))
                moved.extend(out)
            # 3. trains that ended up on the same cell going the same way merge
            trains = []
            seen = set()
            for t in moved:
                key = (t.r, t.c, t.d)
                if key in seen:
                    continue
                seen.add(key)
                trains.append(t)
            if trace:
                log.append([(t.r, t.c, t.d) for t in trains])

    @staticmethod
    def _arrivals_of(rows):
        out = []
        for r, row in enumerate(rows):
            for c, cell in enumerate(row):
                if cell["type"] == "arrival":
                    out.append((r, c, cell["filled"], cell["capacity"]))
        return out

    @staticmethod
    def _enter(cell, group, r, c, step, rows):
        """Resolve one cell that ``group`` trains are trying to enter.

        Returns the list of trains that come out, or None on a crash.
        """
        kind = cell["type"]
        if kind == "arrival":
            if len(group) != 1:
                return None
            entry = OPPOSITE[group[0].d]
            if entry != cell["entrance"]:
                return None
            if cell["filled"] >= cell["capacity"]:
                return None
            cell["filled"] += 1
            return []
        if kind == "rail":
            out = []
            for t in group:
                entry = OPPOSITE[t.d]
                if entry not in cell["sides"]:
                    return None
                exit_side = [s for s in cell["sides"] if s != entry][0]
                out.append(Train(r, c, exit_side))
            return out
        if kind == "cross":
            out = []
            for t in group:
                entry = OPPOSITE[t.d]
                out.append(Train(r, c, OPPOSITE[entry]))
            return out
        if kind == "merge":
            sides = set(cell["sides"])
            if len(group) != 2:
                return None          # one train alone cannot pick a way out
            entries = {OPPOSITE[t.d] for t in group}
            if len(entries) != 2 or not entries <= sides:
                return None
            exits = sides - entries
            if len(exits) != 1:
                return None
            return [Train(r, c, exits.pop())]
        if kind == "splitter":
            if len(group) != 1:
                return None
            entry = OPPOSITE[group[0].d]
            if entry != cell["entrance"]:
                return None
            return [Train(r, c, side) for side in cell["exits"]]
        return None
