# One page: how to explain this in the viva

## In one sentence

The paper proves that deciding whether a Trainyard level can be won is NP-hard
by reducing Min-Mon-SAT to it; my project implements that reduction, so it takes
a formula plus *k* and produces an actual level, and a small simulator confirms
that the level can be won exactly when the formula is satisfied by those *k*
variables.

## The two problems

* **Min-Mon-SAT**: given a CNF formula with only positive literals and a number
  *k*, is there a set of at most *k* variables that satisfies every clause? It
  is NP-hard, because Minimum Dominating Set reduces to it: one variable per
  vertex, and one clause per closed neighbourhood.
* **Trainyard**: given a board with stations, rocks and empty cells, can you
  draw rails so that every train reaches an arrival station, nothing crashes,
  and every arrival station ends up exactly full?

## The reduction, in the order I would say it

1. *k* departure stations, one per variable we are allowed to set true. Each
   holds one train.
2. An *n* × *m* matrix of cells: row *i* is variable *x_i*, column *j* is
   clause *C_j*. A cell is a **Cross-Satisfy** cell if *x_i* appears in *C_j*,
   otherwise a **Cross-Ignore** cell. A train going left to right along a row
   just passes through; a train going bottom to top along a column just passes
   through. But in a Cross-Satisfy cell the row train can be *copied* upward,
   and that copy is the statement "clause *j* is satisfied by *x_i*".
3. Every row ends in a **Terminus** arrival station, so every row needs a train.
4. The *m* columns feed an **AND** gadget, which lets a train out only if all
   *m* columns delivered one, i.e. only if every clause is satisfied.
5. That single train goes into a **Replicator**, which makes *n − k* copies and
   sends one into each row of the variables we set false, so those rows also
   reach their Terminus.

Satisfiable assignment ⟹ feed the *k* trains into the true rows, copy a train
up each column at the first true variable of that clause, the AND fires, the
Replicator fills the other rows, the level is won. Not satisfiable ⟹ some
column never gets a train, the AND never fires, the rows of the false variables
stay empty, the level is lost.

## Why it is NP-hard and not in NP

NP-hard: the reduction is polynomial (the level has *O(nm)* cells), so a
polynomial algorithm for Trainyard would solve Min-Mon-SAT.

Not known to be in NP: a rail layout can be exponentially slow to simulate,
because trains can loop and double through switches. So even "here is my
solution, check it" is not obviously polynomial. Trainyard is in PSPACE, since
you only need the current board, and the number of trains is bounded by the
board size because of the merge rule.

## The questions I expect

**Why do two trains have to arrive at the same time to merge?**
Trains move one cell per step, so a cell can only hold two trains at once if
they enter it on the same step. That is also why the paper has section 4.2 on
parity: two trains that start on cells of different colour can never be on the
same cell at the same step.

**So how do you make them arrive together?**
Each column lane runs through a band of empty rows and takes a few one-cell
zig-zags before the AND. One zig-zag costs two rows and adds two steps, so I can
delay a column by any even number of steps and make all columns meet on the same
step. In the AND tree each merge cell sits at the midpoint of its two children,
so both children walk the same number of cells. The number of zig-zags per
column is printed in the JSON output as `delay_of_column`.

**What is a merge cell in the game?**
A rail piece with three connections. One train alone cannot tell which way to
go, so it crashes; two trains that enter on the same step take the two free
sides and leave as one train through the third. That is the AND.

**What does a Cross-Satisfy cell do, exactly?**
It is a cell where the horizontal rail splits into two: the row train is copied,
one copy continues right and one goes up the column. In the code it is a
`splitter` tile with entrance west and exits east and north.

**How do you know your level is right?**
`python3 -m trainyard.cli check --formula ... --k ...` builds a level for every
set of *k* variables and simulates each one. The output has to agree with the
formula on every set, and the tests do the same for seven formulas, 68 levels in
total, with zero mismatches. When a clause has no true variable the simulation
reports a crash on the AND cell, which is the failure the proof predicts.

**What did you not implement from the paper?**
The paper builds a puzzle, where the player places the rails, so it needs
painters, in-gadget arrival stations, One-Way and One-Time-Pass gadgets and
lanes of rocks to force the player's hand. I build the level with the rails
already drawn for a fixed assignment, so those forcing gadgets are not needed.
What I check is the direction the proof needs: satisfiable implies winnable, and
a set that does not satisfy the formula does not give a winnable level.

**Why is Min-Mon-SAT the right starting point?**
Because Trainyard's trains are indistinguishable: the only thing a train can
carry is "a clause is satisfied", and the only thing the level can count is how
many trains arrive. Monotone formulas match that: setting a variable true never
hurts, which is why a solution with fewer than *k* true variables can always be
padded up to exactly *k*.
