"""Command line interface.

    python -m trainyard.cli level --formula "a|b|c a|b a|c" --k 2
    python -m trainyard.cli level --formula "a|b a|c" --k 1 --ascii
    python -m trainyard.cli check --formula "a|b|c b|d a|d" --k 2

``level`` builds one level, draws it, and simulates it.
``check`` builds a level for *every* set of k variables and compares the
simulation with the formula, which is the property the reduction is about.
"""

import argparse
import json
import sys

from .cnf import CNF
from .reduction import Reduction
from .tiles import char


def draw(level, ascii_only=False, title=None):
    lines = []
    if title:
        lines.append(title)
    lines.append("    " + "".join(str(c % 10) for c in range(level.width)))
    for r, row in enumerate(level.rows):
        lines.append("%3d %s" % (r, "".join(char(cell, ascii_only)
                                            for cell in row)))
    return "\n".join(lines)


def legend(ascii_only=False):
    if ascii_only:
        return ("legend: > departure station   A arrival station   - | / \\ "
                "rail   + merge or crossing   * splitter")
    return ("legend: \u25b6 departure station   A arrival station   "
            "\u2500 \u2502 \u250c... rail   \u2534 merge   + crossing   "
            "* splitter")


def level_json(level, info):
    return {
        "formula": info["formula"],
        "variables": info["variables"],
        "clauses": info["clauses"],
        "k": info["k"],
        "true_variables": info["true_variables"],
        "false_variables": info["false_variables"],
        "satisfying_row_of_clause": info["satisfying_row_of_clause"],
        "delay_of_column": {str(k): v for k, v in info["delay_of_column"].items()},
        "width": level.width,
        "height": level.height,
        "regions": info["regions"],
        "tiles": level.rows,
    }


def build_one(args):
    cnf = CNF.parse(args.formula)
    if args.assignment:
        true_vars = [v.strip() for v in args.assignment.split(",") if v.strip()]
    else:
        subset = cnf.first_solution(args.k)
        if subset is None:
            print("no set of at most %d variables satisfies %s" % (args.k, cnf))
            print("building the level for an arbitrary set of %d instead; it "
                  "will be lost, which is the point of the reduction"
                  % args.k)
            true_vars = cnf.extend([], args.k)
        else:
            true_vars = cnf.extend(subset, args.k) if len(subset) < args.k else subset
    if len(true_vars) != args.k:
        print("need exactly k = %d variables, got %d" % (args.k, len(true_vars)))
        return 1
    reduction = Reduction(cnf, true_vars)
    level, info = reduction.build(name=str(cnf))
    print(draw(level, args.ascii, title="phi = %s   k = %d   true: %s"
               % (cnf, args.k, ", ".join(true_vars))))
    print(legend(args.ascii))
    print()
    print("size        %d x %d cells" % (level.height, level.width))
    print("clauses     %d" % cnf.m)
    print("rows        %d  (%d departure stations, %d replicator outputs)"
          % (cnf.n, len(true_vars), len(info["false_variables"])))
    print("satisfying row of each clause: %s" % info["satisfying_row_of_clause"])
    if info["uncovered_clauses"]:
        print("clauses with no true variable: %s"
              % info["uncovered_clauses"])
    if args.json:
        with open(args.json, "w") as fh:
            json.dump(level_json(level, info), fh, indent=1)
        print("level written to %s" % args.json)
    if not args.no_simulate:
        result = level.run()
        print()
        print("simulation  %s after %d steps" % (
            "WON - every arrival station is full" if result.won
            else "LOST - " + result.reason, result.steps))
    return 0


def check(args):
    cnf = CNF.parse(args.formula)
    rows = []
    ok = True
    for size in range(0, args.k + 1):
        for subset in cnf.subsets(size):
            used = cnf.extend(subset, args.k)
            level, _ = Reduction(cnf, used).build()
            result = level.run()
            satisfies = cnf.satisfied_by(used)
            agree = (result.won == satisfies)
            ok = ok and agree
            rows.append((used, satisfies, result.won, result.steps, agree))
    print("formula %s, k = %d" % (cnf, args.k))
    print("%-22s %-10s %-8s %-6s %s" % ("variables set to true",
                                        "satisfies", "level", "steps", ""))
    for used, satisfies, won, steps, agree in rows:
        print("%-22s %-10s %-8s %-6d %s" % (
            ", ".join(used) or "-", "yes" if satisfies else "no",
            "won" if won else "lost", steps, "" if agree else "<-- MISMATCH"))
    print()
    print("%d levels, %d mismatches" % (len(rows), sum(1 for r in rows if not r[4])))
    return 0 if ok else 1


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Min-Mon-SAT -> Trainyard reduction "
                    "(Almanza, Leucci, Panconesi, TCS 748, 2018)")
    sub = parser.add_subparsers(dest="command")

    p1 = sub.add_parser("level", help="build and simulate one level")
    p1.add_argument("--formula", required=True,
                    help='monotone CNF, clauses separated by spaces, '
                         'literals by "|", e.g. "a|b|c a|b a|c"')
    p1.add_argument("--k", type=int, required=True,
                    help="how many variables are set to true")
    p1.add_argument("--assignment", default=None,
                    help="comma separated list of variables to set true "
                         "(default: find one that satisfies the formula)")
    p1.add_argument("--json", default=None, help="write the level to this file")
    p1.add_argument("--ascii", action="store_true", help="plain ASCII drawing")
    p1.add_argument("--no-simulate", action="store_true",
                    help="only draw the level")
    p1.set_defaults(func=build_one)

    p2 = sub.add_parser("check", help="try every set of k variables")
    p2.add_argument("--formula", required=True)
    p2.add_argument("--k", type=int, required=True)
    p2.set_defaults(func=check)

    args = parser.parse_args(argv)
    if not getattr(args, "func", None):
        parser.print_help()
        return 2
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
