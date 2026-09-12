import argparse
import os
import sys
from datetime import datetime
from getpass import getpass

import derive
import dice
import entropy
import functions
import grammar

SECRET_ENV = "PASSPHRASE_SECRET"
DEFAULT_TARGET_BITS = 77.5
GUESS_RATE = 1e12


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Generate a date-rooted passphrase by diceware-style sampling."
    )
    parser.add_argument(
        "--mode",
        choices=("random", "derived", "dice"),
        default="random",
        help="random draws fresh entropy; derived reproduces a phrase from a secret and the date; "
        "dice reads physical rolls from stdin",
    )
    parser.add_argument("--label", default="", help="context for derived mode, such as a site name")
    parser.add_argument(
        "--rotate",
        choices=functions.GRANULARITIES,
        default="day",
        help="how often the date key advances",
    )
    parser.add_argument("--bits", type=float, default=DEFAULT_TARGET_BITS, help="minimum entropy target")
    parser.add_argument("--count", type=int, default=1, help="number of phrases (random mode only)")
    parser.add_argument("--words", type=int,
                        help="build a phrase of exactly this many words, instead of letting the "
                        "date pick a shape that meets --bits")
    parser.add_argument("--at", help="ISO timestamp to generate for, instead of now")
    parser.add_argument("--lowercase", action="store_true",
                        help="draw content words in lowercase only, for a system that normalises "
                        "text before comparing; costs one bit per content word")
    parser.add_argument("--quiet", action="store_true", help="print the phrase only")
    return parser.parse_args(argv)


def read_secret():
    secret = os.environ.get(SECRET_ENV)
    if secret:
        return secret
    if not sys.stdin.isatty():
        raise SystemExit(f"derived mode needs a secret in ${SECRET_ENV} or an interactive prompt")
    return getpass("master secret: ")


def roll_phrase(structure, pools, prompts=None, source=None):
    prompts = prompts or sys.stderr
    source = source or sys.stdin
    words = []
    for index, slot in enumerate(structure):
        pool = grammar.pool_for(structure, index, pools)
        count, span, accepted = dice.reach(len(pool))
        while True:
            print(f"{slot}: roll {count} dice > ", end="", file=prompts, flush=True)
            line = source.readline()
            if not line:
                raise SystemExit("\nno more rolls on stdin")
            try:
                roll = dice.parse_roll(line, count)
            except ValueError as complaint:
                print(f"  {complaint}", file=prompts)
                continue
            index = dice.word_index(roll, len(pool))
            if index is None:
                print(f"  outside the first {accepted} of {span} outcomes, roll again", file=prompts)
                continue
            words.append(pool[index])
            break
    return words


def generate(structure, pools, stream):
    words = grammar.compose(structure, pools, stream)
    return grammar.render(structure, words)


def main(argv=None):
    args = parse_args(argv)
    when = datetime.fromisoformat(args.at) if args.at else datetime.now()

    pools = grammar.build_pools(mixed_case=not args.lowercase)
    key = functions.date_key(when, args.rotate)
    if args.words:
        structure = grammar.structure_of_length(args.words)
    else:
        structure = grammar.structure_for(key, pools, args.bits)
    bits = grammar.structure_bits(structure, pools)

    if args.mode == "derived":
        secret = read_secret()
        context = derive.context_string(key, args.label)
        phrases = [generate(structure, pools, derive.KeyStream(secret, context))]
    elif args.mode == "dice":
        phrases = [grammar.render(structure, roll_phrase(structure, pools))]
    else:
        stream = derive.RandomStream()
        phrases = [generate(structure, pools, stream) for _ in range(max(1, args.count))]

    for phrase in phrases:
        print(phrase)

    if not args.quiet:
        span = entropy.describe(entropy.guesses_at(bits, GUESS_RATE))
        print(f"\ndate key   {key}", file=sys.stderr)
        print(f"offset     {functions.get_offset(when):+d} days, from hour "
              f"{when.hour} mod 3", file=sys.stderr)
        print(f"structure  {'-'.join(structure)}", file=sys.stderr)
        print(
            f"entropy    {bits:.1f} bits ({entropy.strength(bits)}); "
            f"{span} at 1e12 guesses/sec",
            file=sys.stderr,
        )
        if not args.lowercase:
            folded = grammar.structure_bits(structure, grammar.build_pools(mixed_case=False))
            print(f"normalised {folded:.1f} bits ({entropy.strength(folded)}) if the receiving "
                  f"system normalises text before comparing", file=sys.stderr)


if __name__ == "__main__":
    main()
