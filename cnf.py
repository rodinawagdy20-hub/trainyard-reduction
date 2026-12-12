"""Monotone CNF formulas: parsing, checking, and brute force.

A formula is a conjunction of clauses, each clause a disjunction of variables.
Every literal is positive (monotone), which is what Min-Mon-SAT asks for.

    >>> f = CNF.parse("a|b|c  a|b  a|c")
    >>> f.variables
    ['a', 'b', 'c']
    >>> f.satisfied_by({"a"})
    False
    >>> f.satisfied_by({"a", "c"})
    True
"""

import itertools


class CNF:
    def __init__(self, clauses, variables=None):
        self.clauses = [list(c) for c in clauses]
        if variables is None:
            seen = []
            for clause in self.clauses:
                for v in clause:
                    if v not in seen:
                        seen.append(v)
            variables = sorted(seen)
        self.variables = list(variables)

    # -- construction ----------------------------------------------------
    @classmethod
    def parse(cls, text):
        text = text.strip()
        if not text:
            raise ValueError("empty formula")
        clauses = []
        for chunk in text.split():
            lits = [x for x in chunk.split("|") if x]
            if not lits:
                raise ValueError("empty clause in %r" % text)
            clauses.append(lits)
        return cls(clauses)

    # -- queries ---------------------------------------------------------
    @property
    def n(self):
        return len(self.variables)

    @property
    def m(self):
        return len(self.clauses)

    def satisfied_by(self, true_vars):
        true_vars = set(true_vars)
        return all(any(lit in true_vars for lit in clause)
                   for clause in self.clauses)

    def subsets(self, size):
        for combo in itertools.combinations(self.variables, size):
            yield list(combo)

    def first_solution(self, max_true):
        """A satisfying set of at most ``max_true`` variables, or None."""
        for size in range(0, max_true + 1):
            for subset in self.subsets(size):
                if self.satisfied_by(subset):
                    return subset
        return None

    def extend(self, subset, size):
        """Grow ``subset`` to exactly ``size`` variables.

        Every literal is positive, so adding variables to a satisfying set
        keeps it satisfying: we can always pad a small solution up to k.
        """
        out = list(subset)
        for v in self.variables:
            if len(out) == size:
                break
            if v not in out:
                out.append(v)
        if len(out) != size:
            raise ValueError("cannot pick %d variables" % size)
        return out

    def __str__(self):
        return " & ".join("(" + " | ".join(c) + ")" for c in self.clauses)

    def __repr__(self):
        return "CNF(%r)" % str(self)
