# Trainyard is NP-Hard — the reduction, in code

A small Python project that turns a **Min-Mon-SAT** instance into a **Trainyard
level**, following the reduction of

> Matteo Almanza, Stefano Leucci, Alessandro Panconesi.
> *Trainyard is NP-Hard.* Theoretical Computer Science 748 (2018) 66-76.
> doi:10.1016/j.tcs.2017.09.039 (preprint: arXiv:1603.00928)

Standard library only. No dependencies, no installation.

## What the paper proves

*Trainyard* is a mobile puzzle game. You are given a board with departure
stations (each holding a train), arrival stations (each with a capacity), rocks
and empty cells; you draw rails on the empty cells and press play. Trains move
one cell per step, follow your rails, merge when they end up on the same cell
going the same way, and crash into empty cells, rocks, or a full arrival
station. You win when every train has arrived and every arrival station is
exactly full.

The paper shows that deciding whether a level can be won is **NP-hard**, by a
polynomial reduction from **Min-Mon-SAT**: given a CNF formula whose clauses
contain only positive literals, and an integer *k*, is there a set of at most
*k* variables that satisfies every clause? (NP-hard because Minimum Dominating
Set reduces to it.)

The paper also points out that Trainyard is *not known to be in NP*: a solution
can need exponentially many steps to simulate, so even checking a proposed rail
layout is not obviously polynomial.

## What this project does

Given a formula and a set of exactly *k* variables that satisfies it, it builds
the level from section 4 of the paper and **simulates it**:

```
$ python3 -m trainyard.cli level --formula "a|b|c a|b a|c" --k 2 --ascii
...
size        31 x 20 cells
clauses     3
rows        3  (2 departure stations, 1 replicator outputs)
satisfying row of each clause: [0, 0, 0]

simulation  WON - every arrival station is full after 91 steps
```

and it checks the reduction's defining property on small instances:

```
$ python3 -m trainyard.cli check --formula "a|b|c b|d a|d" --k 2
formula (a | b | c) & (b | d) & (a | d), k = 2
variables set to true  satisfies  level    steps
a, b                   yes        won      105
a, c                   no         lost     48      <-- the AND starves
...
22 levels, 0 mismatches
```

`check` builds one level for every set of *k* variables and compares the
simulation result with the formula: **the level is winnable exactly when the
chosen variables satisfy the formula.** That is the reduction, checked end to
end.

## Quick start

```
python3 -m trainyard.cli level --formula "a|b a|c" --k 1
python3 -m trainyard.cli level --formula "a|b a|c" --k 2 --json level.json
python3 -m trainyard.cli check --formula "a|b|c|d a|e|f c|f" --k 2
python3 -m unittest discover -s tests      # 15 tests, no dependencies
```

`--ascii` draws with plain characters, the default uses box drawing. `--json`
writes the whole level (tile by tile, plus the gadget rectangles) to a file.
`--assignment a,c` builds the level for a set you choose instead of letting the
tool search for one.

## The gadgets, and where they live in the code

| Paper (section 4.3) | In this project | Code |
| --- | --- | --- |
| *k* departure stations, one train each | one `spawn` tile at the left end of each row whose variable is true | `Reduction._rows` |
| clause matrix of *n* × *m* cells, **Cross-Ignore** / **Cross-Satisfy** | a 3×3 block per (row, column); the middle cell is a `cross` tile, or a `splitter` when the cell has to satisfy its clause | `Reduction._matrix` |
| **Terminus** per row | an `arrival` tile at the right end of every row | `Reduction._arrivals` |
| **AND** over the *m* columns | a tree of `merge` cells: two trains must enter on the same step, then they leave as one | `Reduction._and_tree` |
| **Replicator** for the *n − k* false rows | a chain of `splitter`s, one copy per false row, plus a drain station | `Reduction._replicator` |
| lanes / rocks between gadgets | plain rails, since we build the solved level (see below) | `Canvas.wire` |

The three tile types that matter are documented at the top of
`trainyard/simulator.py`:

* `cross` — two independent rails crossing, so a row train and a column train
  can share a cell without interacting;
* `splitter` — one entrance, two exits; the train that enters is duplicated.
  This is how a Cross-Satisfy cell makes the copy that goes up its column;
* `merge` — a three-way cell. One train alone cannot choose a way out, so it
  crashes; two trains entering on the same step merge and leave through the
  third side. This is the AND, and it is why the trains have to be synchronised.

## How the trains are kept in step

Two trains only merge if they are on the same cell **on the same step**, so the
reduction has to control *when* a train arrives. Two things do that here.

1. **Phase.** As the paper notes (section 4.2), a train on cell (*i*, *j*)
   flips its parity every step, so two trains that start on cells of different
   colour can never meet. We sidestep this by using a row and column pitch of 4
   and putting every departure station in the same column offset, which makes
   all trains start with the same phase.
2. **Delay.** The train of column *j* starts at the row *r(j)* that satisfies
   clause *j*, so columns start at different times. Before entering the AND,
   each column lane runs up through a band of empty rows and takes a number of
   one-cell zig-zags; each jog spends two rows and adds two steps. The number of
   jogs is chosen per column (`Reduction.build`, `delay_of_column` in the JSON
   output) so that every column train reaches the AND tree on the same step.
   Inside the tree every merge is at the midpoint of its two children, which
   makes the two paths equal by construction.

If a delay is wrong the simulation does not fail quietly: the lone train
crashes on the merge cell, and `check` reports the level as lost.

## What is simplified compared with the paper

The paper builds a *puzzle*: the player chooses the rails, so the construction
has to make every wrong choice crash. That needs painters, in-gadget arrival
stations, One-Way and One-Time-Pass gadgets and lanes of rocks. This project
builds the level with the rails **already drawn**, for a fixed set of true
variables — the witness of the "satisfiable implies solvable" direction. So:

* no painters and no colours: trains are not coloured, and the Cross-Ignore
  cell's internal arrival station is not needed;
* no One-Way / One-Time-Pass gadgets: they exist to stop the player from
  reusing a row, and here each row has exactly one input by construction;
* no rocks: rocks only exist to force the player's hand;
* the AND tree, the delay band and the exact cell coordinates are our own
  layout, not the paper's figures; the *function* of every gadget is the
  paper's.

The property the code checks (`check`, and the tests) is therefore: for every
set of *k* variables, the level built for that set is winnable if and only if
the set satisfies the formula. That is exactly the statement the NP-hardness
proof needs, minus the "no cheating player" argument that the painters and
One-Way gadgets carry in the paper.

## Project layout

```
trainyard/tiles.py        tile types, directions, drawing characters
trainyard/simulator.py    the Trainyard rules (the game, not the reduction)
trainyard/cnf.py          monotone CNF: parse, evaluate, brute force
trainyard/reduction.py    the reduction: builds the level
trainyard/cli.py          command line: level, check
examples/*.cnf            a few formulas to try
tests/                    unit tests for the rules and for the reduction
VIVA.md                   one page: how to explain this out loud
```

Reading order: `README.md` → `simulator.py` (the rules) → `reduction.py`
(`_matrix`, then `_and_tree`, then `_replicator`) → `cli.py`.

## References

* Almanza, Leucci, Panconesi, *Trainyard is NP-Hard*, TCS 748 (2018) 66-76.
* The paper's own implementation of the reduction: the "Complexity of Games"
  project, <https://www.isnphard.com/g/trainyard/>.
