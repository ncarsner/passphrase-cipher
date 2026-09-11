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


def main():
    pools = grammar.build_pools()
    stream = derive.RandomStream()
    rows = []
    for name, structure in grammar.SHAPES.items():
        bits = grammar.structure_bits(structure, pools)
        count = grammar.chunks(structure)
        sample = grammar.render(structure, grammar.compose(structure, pools, stream))
        rows.append((name, len(structure), count, bits, bits / count, sample))

    print(f"{'shape':<9} {'words':>5} {'chunks':>6} {'bits':>6} {'b/chunk':>8} {'strength':<10}")
    for name, words, count, bits, per, _ in sorted(rows, key=lambda r: -r[4]):
        print(f"{name:<9} {words:>5} {count:>6} {bits:>6.1f} {per:>8.1f} {entropy.strength(bits):<10}")

    print("\nbaseline, then a phrase the generator produced in that shape:\n")
    for name, words, count, bits, per, sample in sorted(rows, key=lambda r: -r[4]):
        print(f"  {name}  ({words} words, {count} chunks, {bits:.1f} bits)")
        print(f"    baseline   {BASELINES[name]}")
        print(f"    generated  {sample}\n")


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        sys.stderr.close()
