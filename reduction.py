"""The reduction from Min-Mon-SAT to a Trainyard level.

Given a monotone CNF formula phi with n variables and m clauses, and a set of
exactly k variables that satisfies it, :class:`Reduction` builds the level that
the paper (Almanza, Leucci, Panconesi, "Trainyard is NP-Hard", TCS 748, 2018)
describes in section 4:

    departure stations  k stations at the left, one per true variable
    clause matrix       n rows x m columns of Cross-Satisfy / Cross-Ignore
                        cells; row i carries the train of variable i and
                        column j collects the copy that satisfies clause j
    Terminus            one arrival station at the right end of every row
    AND                 one three-way merge per column, chained into a tree
                        that lets a train out only if all m columns delivered
    Replicator          duplicates the AND output n-k times and feeds the
                        rows of the false variables

Everything is placed on a grid whose row and column pitch is 4, which leaves a
free row and a free column between neighbouring gadgets.  Trains need the same
*phase* to merge (section 4.2 of the paper), so the column lanes are padded with
small zig-zags: a jog of four cells covers two rows, which delays a train by two
steps, and that is enough to make every column train reach the AND at the same
time.
"""

from .simulator import Level
from .tiles import (DIRS, OPPOSITE, EMPTY, arrival, cross, direction_from_to,
                    merge, rail, rock, spawn, splitter)

ROW_PITCH = 4
COL_PITCH = 4


class BuildError(Exception):
    pass


class Canvas:
    """A sparse grid that knows how to merge wires that share a cell."""

    def __init__(self):
        self.cells = {}
        self.regions = []

    def put(self, r, c, cell):
        old = self.cells.get((r, c))
        if old is None or old["type"] == "empty":
            self.cells[(r, c)] = cell
            return
        if old == cell:
            return
        if old["type"] == "rail" and cell["type"] == "rail":
            sides = set(old["sides"]) | set(cell["sides"])
            if len(sides) == 2:
                self.cells[(r, c)] = rail(*sides)
                return
            if len(sides) == 4:
                self.cells[(r, c)] = cross()
                return
            raise BuildError("three rails meet at (%d,%d): %s"
                             % (r, c, sorted(sides)))
        raise BuildError("cannot put a %s on a %s at (%d,%d)"
                         % (cell["type"], old["type"], r, c))

    def wire(self, path, strict=True):
        """Lay rails along ``path`` (a list of cells the train visits).

        Cells that already hold a gadget (station, splitter, merge cell,
        crossing) are left alone; the wire is only attached to them.
        """
        if len(path) < 2:
            raise BuildError("a wire needs at least two cells")
        for i, pos in enumerate(path):
            here = self.cells.get(pos)
            if here is not None and here["type"] not in ("rail", "empty"):
                continue
            sides = []
            if i > 0:
                sides.append(direction_from_to(pos, path[i - 1]))
            if i + 1 < len(path):
                sides.append(direction_from_to(pos, path[i + 1]))
            if len(sides) < 2:
                if strict:
                    raise BuildError("dangling wire end at %r" % (pos,))
                self.put(pos[0], pos[1], rail(*sides))
                continue
            self.put(pos[0], pos[1], rail(*sides))

    def region(self, name, r0, c0, r1, c1):
        self.regions.append({"name": name, "top": min(r0, r1),
                             "left": min(c0, c1), "bottom": max(r0, r1),
                             "right": max(c0, c1)})

    def to_level(self, name=""):
        for pos, cell in self.cells.items():
            if cell["type"] == "rail" and len(cell["sides"]) != 2:
                raise BuildError("unfinished rail at %r with sides %s"
                                 % (pos, cell["sides"]))
        rows_used = [p[0] for p in self.cells]
        cols_used = [p[1] for p in self.cells]
        top, bottom = min(rows_used), max(rows_used)
        left, right = min(cols_used), max(cols_used)
        height = bottom - top + 1
        width = right - left + 1
        rows = [[dict(EMPTY) for _ in range(width)] for _ in range(height)]
        for (r, c), cell in self.cells.items():
            rows[r - top][c - left] = dict(cell)
        for reg in self.regions:
            reg["top"] -= top
            reg["bottom"] -= top
            reg["left"] -= left
            reg["right"] -= left
        return Level(rows, name=name), self.regions


class Reduction:
    def __init__(self, cnf, true_vars):
        self.cnf = cnf
        self.vars = list(cnf.variables)
        self.n = len(self.vars)
        self.m = cnf.m
        self.true = list(true_vars)
        if len(set(self.true)) != len(self.true):
            raise ValueError("duplicate variable in %r" % (self.true,))
        for v in self.true:
            if v not in self.vars:
                raise ValueError("unknown variable %r" % (v,))
        if not self.m:
            raise ValueError("the formula has no clause")
        self.true_set = set(self.true)
        self.k = len(self.true)
        self.false_rows = [i for i in range(self.n)
                           if self.vars[i] not in self.true_set]
        # the row that satisfies clause j: the first true variable of the
        # clause, counting rows from the bottom (paper, section 4.4)
        self.satisfy_row = []
        for clause in cnf.clauses:
            row = None
            for i, v in enumerate(self.vars):
                if v in clause and v in self.true_set:
                    row = i
                    break
            self.satisfy_row.append(row)
        self.canvas = Canvas()

    # -- coordinates -----------------------------------------------------
    def x_in(self, row):
        """Column where row ``row`` gets its train (station or replicator)."""
        return 2 * row + 1

    @property
    def x0(self):
        return 2 * self.n + 2

    def x_col(self, col):
        return self.x0 + COL_PITCH * col + 1

    def y_row(self, row):
        return ROW_PITCH * row + 1

    @property
    def x_end(self):
        return self.x0 + COL_PITCH * self.m

    # -- the parts -------------------------------------------------------
    def _matrix(self):
        for i in range(self.n):
            y = self.y_row(i)
            for j in range(self.m):
                x = self.x_col(j)
                self.canvas.put(y - 1, x, rail("N", "S"))
                self.canvas.put(y + 1, x, rail("N", "S"))
                self.canvas.put(y, x - 1, rail("E", "W"))
                self.canvas.put(y, x + 1, rail("E", "W"))
                if j + 1 < self.m:
                    self.canvas.put(y, x + 2, rail("E", "W"))
                if i + 1 < self.n:
                    self.canvas.put(y + 2, x, rail("N", "S"))
                if self.satisfy_row[j] == i:
                    # Cross-Satisfy, second design: the row train is copied
                    # and the copy leaves through the top of the cell.
                    self.canvas.put(y, x, splitter("W", "E", "N"))
                else:
                    # Cross-Ignore, and Cross-Satisfy in its first design:
                    # both trains just go straight through.
                    self.canvas.put(y, x, cross())
                self.canvas.region(
                    "cross-satisfy" if self.satisfy_row[j] == i else "cross-ignore",
                    y - 1, x - 1, y + 1, x + 1)

    def _column_lane(self, col, extra, y_leaf):
        """The lane of column ``col`` from its splitter up to the AND tree.

        ``extra`` is an even number of extra steps this lane has to burn; each
        zig-zag jog spends two rows and adds two steps.
        """
        x = self.x_col(col)
        top_row = self.satisfy_row[col]
        if top_row is None:
            # no variable of this clause is true: the column gets no train, so
            # its lane is only there to keep the AND tree in shape
            path = [(0, x)]
        else:
            path = [(self.y_row(top_row), x)]
            path += [(y, x) for y in range(self.y_row(top_row) - 1, -1, -1)]
        jogs = extra // 2
        y = 0
        for _ in range(jogs):
            path += [(y - 1, x), (y - 1, x + 1), (y - 2, x + 1), (y - 2, x)]
            y -= 2
        path += [(yy, x) for yy in range(y - 1, y_leaf - 1, -1)]
        self.canvas.wire(path, strict=False)

    def _and_tree(self, y_leaf):
        nodes = [(y_leaf, self.x_col(j)) for j in range(self.m)]
        level = 0
        while len(nodes) > 1:
            level += 1
            row = y_leaf - 2 * level
            nxt = []
            i = 0
            while i < len(nodes):
                if i + 1 == len(nodes):
                    # Odd node: it has no partner at this level, so it only
                    # has to climb two rows.  It still has to take exactly the
                    # same number of steps as a merge does (two rows plus two
                    # sideways cells), otherwise it would reach the next level
                    # out of phase.  A one-cell jog does that.
                    r0, c0 = nodes[i]
                    self.canvas.wire([(r0, c0), (r0 - 1, c0),
                                      (r0 - 1, c0 + 1), (row, c0 + 1),
                                      (row, c0)], strict=False)
                    nxt.append((row, c0))
                    i += 1
                    continue
                (r1, c1), (r2, c2) = nodes[i], nodes[i + 1]
                mid = (c1 + c2) // 2
                if mid == c1 or mid == c2:
                    raise BuildError("columns %d and %d are too close to "
                                     "merge" % (c1, c2))
                self.canvas.put(row, mid, merge("N", "W", "E"))
                self.canvas.region("and-merge", row, mid, row, mid)
                self.canvas.wire([(r1, c1)]
                                 + [(y, c1) for y in range(r1 - 1, row - 1, -1)]
                                 + [(row, x) for x in range(c1 + 1, mid + 1)],
                                 strict=False)
                self.canvas.wire([(r2, c2)]
                                 + [(y, c2) for y in range(r2 - 1, row - 1, -1)]
                                 + [(row, x) for x in range(c2 - 1, mid - 1, -1)],
                                 strict=False)
                nxt.append((row, mid))
                i += 2
            nodes = nxt
        return nodes[0]

    def _replicator(self, root):
        """Chain of splitters: one copy per false row, plus a drain station."""
        root_row, root_x = root
        count = len(self.false_rows)
        if count == 0:
            self.canvas.put(root_row - 2, root_x, arrival("S"))
            self.canvas.wire([(root_row, root_x), (root_row - 1, root_x),
                              (root_row - 2, root_x)])
            return
        y0 = root_row - 2
        xs = [self.x_in(row) + 1 for row in self.false_rows]
        # 1. place every splitter and the final drain station first, so that
        #    the wires below can be attached to them
        for s in range(count):
            self.canvas.put(y0 - 2 * s, xs[s], splitter("S", "N", "W"))
            self.canvas.region("replicator-stage", y0 - 2 * s, xs[s] - 1,
                               y0 - 2 * s, xs[s])
        self.canvas.put(y0 - 2 * count, xs[-1], arrival("S"))
        # 2. the train coming out of the AND tree enters the first splitter
        path = [(root_row, root_x), (root_row - 1, root_x)]
        if xs[0] != root_x:
            step = 1 if xs[0] > root_x else -1
            path += [(root_row - 1, x)
                     for x in range(root_x + step, xs[0] + step, step)]
        path.append((y0, xs[0]))
        self.canvas.wire(path)
        # 3. one drop per false row: west out of the splitter, then down, then
        #    east along the row up to its Terminus station
        for s, row in enumerate(self.false_rows):
            ys = y0 - 2 * s
            x_here = xs[s]
            drop = [(ys, x_here), (ys, x_here - 1)]
            drop += [(y, x_here - 1) for y in range(ys + 1, self.y_row(row) + 1)]
            drop += [(self.y_row(row), x) for x in range(x_here, self.x_end)]
            drop.append((self.y_row(row), self.x_end))
            self.canvas.wire(drop)
        # 4. the copy that keeps going up feeds the next splitter
        for s in range(count - 1):
            ys = y0 - 2 * s
            x_here, x_next = xs[s], xs[s + 1]
            path = [(ys, x_here), (ys - 1, x_here)]
            if x_next != x_here:
                step = 1 if x_next > x_here else -1
                path += [(ys - 1, x)
                         for x in range(x_here + step, x_next + step, step)]
            path.append((ys - 2, x_next))
            self.canvas.wire(path)
        self.canvas.wire([(y0 - 2 * (count - 1), xs[-1]),
                          (y0 - 2 * (count - 1) - 1, xs[-1]),
                          (y0 - 2 * count, xs[-1])])
        self.canvas.region("replicator", y0, xs[0] - 1, y0 - 2 * count, xs[-1])

    def _arrivals(self):
        for i in range(self.n):
            y = self.y_row(i)
            self.canvas.put(y, self.x_end, arrival("W"))
            self.canvas.region("terminus", y, self.x_end, y, self.x_end)

    def _rows(self):
        """Departure stations and the lanes of the true rows.

        A false row is wired by the replicator: its lane starts where the
        drop from the replicator turns east.
        """
        for i in range(self.n):
            if i in self.false_rows:
                continue
            y = self.y_row(i)
            self.canvas.put(y, self.x_in(i), spawn("E"))
            lane = ([(y, self.x_in(i))]
                    + [(y, x) for x in range(self.x_in(i) + 1, self.x_end)]
                    + [(y, self.x_end)])
            self.canvas.wire(lane)
        self.canvas.region("departure", self.y_row(0), 0,
                           self.y_row(self.n - 1), 2 * self.n)

    # -- putting it together ---------------------------------------------
    def build(self, name=""):
        self._matrix()
        self._arrivals()
        # how many steps each column train needs before it reaches the leaf
        # row: A_j = COL_PITCH*j + 2*satisfy_row[j], up to a common constant.
        need = {}
        for j, row in enumerate(self.satisfy_row):
            if row is not None:
                need[j] = COL_PITCH * j + 2 * row
        extra = {j: (max(need.values()) - need[j]) for j in need}
        band = (max(extra.values()) if extra else 0) + 4
        y_leaf = -band
        for j in range(self.m):
            self._column_lane(j, extra.get(j, 0), y_leaf)
        root = self._and_tree(y_leaf)
        self._replicator(root)
        self._rows()
        level, regions = self.canvas.to_level(name)
        info = {
            "formula": str(self.cnf),
            "variables": self.vars,
            "clauses": self.cnf.clauses,
            "k": self.k,
            "true_variables": self.true,
            "false_variables": [self.vars[i] for i in self.false_rows],
            "satisfying_row_of_clause": self.satisfy_row,
            "uncovered_clauses": [j for j, row in enumerate(self.satisfy_row)
                                  if row is None],
            "delay_of_column": extra,
            "band_height": band,
            "regions": regions,
        }
        return level, info
