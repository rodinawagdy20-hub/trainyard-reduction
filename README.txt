Each file holds one monotone CNF formula, written the way the CLI reads it:
clauses separated by spaces, literals of a clause separated by "|".

    python -m trainyard.cli level --formula "$(cat examples/two_clauses.cnf)" --k 2
    python -m trainyard.cli check --formula "$(cat examples/four_clauses.cnf)" --k 2
