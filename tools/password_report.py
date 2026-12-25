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

from sentenceware import entropy, grammar

RATES = ((100, "online, 100/s"), (1e10, "GPU, 1e10/s"), (1e12, "offline, 1e12/s"))
# Windows chosen to bracket the lengths where rows change state, not to match any
# policy calendar. Each one flips at least one row in the grid below.
WINDOWS = ((1 / 24, "1 hour"), (1, "1 day"), (7, "1 week"), (30, "30 days"),
           (90, "90 days"), (365, "1 year"), (3653, "10 years"))

# A verdict inside this margin is too close to assert either way.
EDGE = 0.5

CHARACTERS = (8, 9, 10, 11, 12)
PHRASES = (6, 7, 8, 9, 10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rate", type=float, default=1e12, help="guesses per second")
    parser.add_argument("--expiry", type=int, default=90, help="rotation window in days")
    args = parser.parse_args()

    pools = grammar.build_pools(mixed_case=False)  # the normalized floor

    def phrase(words):
        return grammar.structure_bits(grammar.structure_of_length(words), pools)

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

    mixed = grammar.build_pools()
    st = grammar.structure_of_length(13)
    print(f"\nmixed case, above the floor\n")
    print(f"  --words 13 lowercase only   {phrase(13):>6.1f} bits")
    print(f"  --words 13 both cases       {grammar.structure_bits(st, mixed):>6.1f} bits"
          f"   (+{grammar.chunks(st)}, one per content word)")
    print(f"  every figure below is the lowercase floor: what survives a system that "
          f"normalizes text.")

    print(f"\nthe longest window each secret outlasts, at {args.rate:.0e} guesses per second\n")
    print(f"{'secret':<26}{'bits':>7}  outlasts")
    subjects = [(f"{n} characters", entropy.password_bits(n)) for n in CHARACTERS]
    subjects += [(f"--words {n}", phrase(n)) for n in PHRASES]
    for name, bits in subjects:
        print(f"{name:<26}{bits:>7.1f}  {entropy.describe(entropy.outlasts(bits, args.rate))}")

    print(f"\nrotation windows, against an {args.rate:.0e}/s attacker\n")
    print(f"{'window':<26}" + "".join(f"{label:>10}" for _, label in WINDOWS))
    print(f"{'attacker reaches':<26}"
          + "".join(f"{f'2^{entropy.window_bits(d, args.rate):.1f}':>10}" for d, _ in WINDOWS))
    print()
    for name, bits in subjects:
        cells = ""
        for days, _ in WINDOWS:
            margin = bits - entropy.window_bits(days, args.rate)
            cells += f"{('edge' if abs(margin) < EDGE else 'holds' if margin > 0 else 'gone'):>10}"
        print(f"{name:<26}{cells}")
    print(f"\n'edge' is a verdict within {EDGE} bits of the window: too close to assert.")

    print(f"\nwhere a length stops mattering\n")
    for label, lengths, bits_of in (("character", CHARACTERS, entropy.password_bits),
                                    ("word", PHRASES, phrase)):
        previous = None
        for length in lengths:
            span = entropy.describe(entropy.outlasts(bits_of(length), args.rate))
            gain = "" if previous is None else f"  ({bits_of(length) - previous:+.1f} bits)"
            print(f"  {length:>2} {label}s  {span}{gain}")
            previous = bits_of(length)
        print()


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        sys.stderr.close()
