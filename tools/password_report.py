"""Measure the shapes here against the passwords a policy usually asks for.

An 8- or 16-character password drawn from printable ASCII is the standard the
rest of the world is written against, and a rotation policy is the standard way
of compensating for it. Both are arithmetic, so both can be checked rather than
asserted.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import entropy
import grammar

RATES = ((100, "online, 100/s"), (1e10, "GPU, 1e10/s"), (1e12, "offline, 1e12/s"))
# Rotation windows a policy actually sets, in days.
WINDOWS = ((90, "90d"), (365, "365d"), (730, "2y"), (1826, "5y"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rate", type=float, default=1e12, help="guesses per second")
    parser.add_argument("--expiry", type=int, default=90, help="rotation window in days")
    args = parser.parse_args()

    pools = grammar.build_pools()

    print(f"printable ASCII is {entropy.PRINTABLE} characters, "
          f"{entropy.bits_for([entropy.PRINTABLE]):.4f} bits each\n")

    print(f"{'password':<26}{'bits':>7}  {'strength':<12}")
    for length in (8, 12, 16, 20):
        free = entropy.password_bits(length)
        forced = entropy.composition_bits(length)
        print(f"{f'{length} chars, uniform':<26}{free:>7.1f}  {entropy.strength(free):<12}")
        print(f"{f'{length} chars, all 4 classes':<26}{forced:>7.1f}  {entropy.strength(forced):<12}"
              f"  a composition rule removes strings: -{free - forced:.2f}")

    print(f"\n{'phrase':<26}{'bits':>7}  {'strength':<12}  equivalent")
    for words in (6, 8, 10, 12, 13, 16):
        structure = grammar.structure_of_length(words)
        bits = grammar.structure_bits(structure, pools)
        chars = bits / entropy.bits_for([entropy.PRINTABLE])
        print(f"{f'--words {words}':<26}{bits:>7.1f}  {entropy.strength(bits):<12}"
              f"  {chars:.1f} random characters, {grammar.chunks(structure)} chunks")

    print(f"\nwhat a {args.expiry}-day rotation window is worth\n")
    print(f"{'rate':<20}{'reaches':>10}  exhausts")
    for rate, label in RATES:
        reach = entropy.window_bits(args.expiry, rate)
        print(f"{label:<20}{f'2^{reach:.1f}':>10}  every secret below {reach:.1f} bits")

    print(f"\n{'secret':<26}{'bits':>7}  survives {args.expiry}d at "
          f"{args.rate:.0e}/s?   time to exhaust")
    phrase = lambda n: grammar.structure_bits(grammar.structure_of_length(n), pools)
    subjects = [("8 chars, uniform", entropy.password_bits(8)),
                ("8 chars, all 4 classes", entropy.composition_bits(8)),
                ("16 chars, uniform", entropy.password_bits(16)),
                ("16 chars, all 4 classes", entropy.composition_bits(16)),
                ("--words 8", phrase(8)),
                ("--words 10", phrase(10)),
                ("--words 13", phrase(13))]
    for name, bits in subjects:
        verdict = "yes" if entropy.survives(bits, args.expiry, args.rate) else "NO"
        span = entropy.describe(entropy.guesses_at(bits, args.rate))
        print(f"{name:<26}{bits:>7.1f}  {verdict:<27} {span}")

    print(f"\nrotation windows, against an {args.rate:.0e}/s attacker\n")
    print(f"{'window':<26}" + "".join(f"{label:>9}" for _, label in WINDOWS))
    print(f"{'reaches':<26}"
          + "".join(f"{f'2^{entropy.window_bits(d, args.rate):.1f}':>9}" for d, _ in WINDOWS))
    print()
    print(f"{'secret':<26}" + "".join(f"{label:>9}" for _, label in WINDOWS))
    for name, bits in subjects:
        marks = "".join(f"{'ok' if entropy.survives(bits, d, args.rate) else 'gone':>9}"
                        for d, _ in WINDOWS)
        print(f"{name:<26}{marks}")


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        sys.stderr.close()
