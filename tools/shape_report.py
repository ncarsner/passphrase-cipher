"""Rank the shipped shapes the way the design question is actually posed.

Memorability is a budget, not a score: recall holds about seven chunks, where a
chunk is one content word. Security is a total, not a rate: an attacker faces
2**bits, and cares nothing for how efficiently those bits were bought. So the
ranking is total bits among the shapes that fit the budget, and bits per chunk
is reported only as a diagnostic — it is the number that says which shape is
worth growing, never the number that says which phrase to use.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import derive
import entropy
import grammar

BASELINES = {
    "signal": "believe in the power of the signal of the noise",
    "aunt": "your aunt planted silver maples in a corner of her garden on tuesday",
    "vessels": "vessels of fortune are soft-spoken and polite",
    "fiscal": "fiscal responsibility begins at youth and fades in college and returns in adulthood",
    "petty": "petty still is the watchful eye of mother",
    "camels": "crafty quiet camels kick carbon quickly",
    "answer": "the answer key is the answer is the key",
    "hope": "is a lost hope ever a lost hope if you never lost hope",
}

HEADER = f"{'shape':<9}{'words':>6}{'chunks':>7}{'bits':>7}{'b/chunk':>9}  {'strength':<12}"


def line(name, structure, bits, count, suffix=""):
    per = bits / count if count else float("inf")
    return (f"{name:<9}{len(structure):>6}{count:>7}{bits:>7.1f}{per:>9.1f}  "
            f"{entropy.strength(bits):<12}{suffix}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--budget", type=int, default=grammar.RECALL_BUDGET,
                        help="chunks a reader is expected to hold, default 7")
    args = parser.parse_args()

    pools = grammar.build_pools()
    stream = derive.RandomStream()
    shapes = {name: (grammar.structure_bits(s, pools), grammar.chunks(s))
              for name, s in grammar.SHAPES.items()}

    print(f"as written, ranked by total bits (budget {args.budget} chunks)\n")
    print(HEADER + " fits")
    for name in sorted(shapes, key=lambda n: -shapes[n][0]):
        bits, count = shapes[name]
        over = count - args.budget
        fits = "yes" if over <= 0 else f"no, +{over}"
        print(line(name, grammar.SHAPES[name], bits, count, f" {fits}"))

    print("\nwhat one more chunk costs, and buys\n")
    print(f"{'shape':<9}{'growth phrase':<42}{'bits':>7}{'chunks':>8}{'per chunk':>11}")
    for name in sorted(grammar.GROWTH, key=lambda n: -(grammar.marginal_bits(n, pools) or 0)):
        unit = grammar.GROWTH[name]
        spent = grammar.chunks(unit)
        rate = grammar.marginal_bits(name, pools)
        shown = f"{rate:>11.1f}" if rate else f"{'none':>11}"
        print(f"{name:<9}{' '.join(unit):<42}{grammar.structure_bits(unit, pools):>7.1f}"
              f"{spent:>8}{shown}")

    print(f"\ngrown until the next growth phrase would overrun {args.budget} chunks\n")
    print(HEADER)
    grown = {name: grammar.grow(name, args.budget) for name in grammar.SHAPES}
    ranked = sorted(grown, key=lambda n: -grammar.structure_bits(grown[n], pools))
    for name in ranked:
        structure = grown[name]
        count = grammar.chunks(structure)
        if count > args.budget:
            suffix = "  over budget as written"
        elif grammar.marginal_bits(name, pools) is None:
            suffix = "  its growth phrase buys no chunk"
        elif count < args.budget:
            suffix = f"  {args.budget - count} chunk(s) of headroom its growth phrase cannot fill"
        else:
            suffix = ""
        print(line(name, structure, grammar.structure_bits(structure, pools), count, suffix))

    print("\nbaseline, the shape as written, and the same shape grown\n")
    for name in ranked:
        structure = grammar.SHAPES[name]
        bits, count = shapes[name]
        print(f"  {name}  ({len(structure)} words, {count} chunks, {bits:.1f} bits)")
        print(f"    baseline   {BASELINES[name]}")
        print(f"    as written {grammar.render(structure, grammar.compose(structure, pools, stream))}")
        full = grown[name]
        if full != structure:
            print(f"    grown      "
                  f"{grammar.render(full, grammar.compose(full, pools, stream))}")
        print()


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        sys.stderr.close()
