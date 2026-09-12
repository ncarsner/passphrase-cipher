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


def roll_choice(label, options, prompts, source):
    """Prompt for one roll and return the option it lands on, rerolling the tail."""
    count, span, accepted = dice.reach(len(options))
    while True:
        print(f"{label}: roll {count} dice > ", end="", file=prompts, flush=True)
        line = source.readline()
        if not line:
            raise SystemExit("\nno more rolls on stdin")
        try:
            roll = dice.parse_roll(line, count)
        except ValueError as complaint:
            print(f"  {complaint}", file=prompts)
            continue
        index = dice.word_index(roll, len(options))
        if index is None:
            print(f"  outside the first {accepted} of {span} outcomes, roll again", file=prompts)
            continue
        return options[index]


def roll_structure(pools, target_bits, prompts=None, source=None):
    """The shape comes off the table too, not off the clock."""
    candidates = grammar.eligible_structures(pools, target_bits)
    return roll_choice("structure", candidates, prompts or sys.stderr, source or sys.stdin)


def roll_phrase(structure, pools, prompts=None, source=None):
    prompts = prompts or sys.stderr
    source = source or sys.stdin
    words = []
    for index, slot in enumerate(structure):
        pool = grammar.pool_for(structure, index, pools)
        words.append(roll_choice(slot, pool, prompts, source))
    return words


def generate(structure, pools, stream):
    words = grammar.compose(structure, pools, stream)
    return grammar.render(structure, words)


def main(argv=None):
    args = parse_args(argv)
    when = datetime.fromisoformat(args.at) if args.at else datetime.now()

    pools = grammar.build_pools(mixed_case=not args.lowercase)
    key = functions.date_key(when, args.rotate) if args.mode == "derived" else None

    # The structure is drawn, not derived from the date. Only --words fixes it, and
    # a fixed shape is worth nothing extra because the reader chose it.
    chosen = 0.0 if args.words else grammar.selection_bits(pools, args.bits)

    if args.mode == "derived":
        stream = derive.KeyStream(read_secret(), derive.context_string(key, args.label))
        structure = (grammar.structure_of_length(args.words) if args.words
                     else grammar.choose_structure(stream, pools, args.bits))
        phrases = [generate(structure, pools, stream)]
    elif args.mode == "dice":
        structure = (grammar.structure_of_length(args.words) if args.words
                     else roll_structure(pools, args.bits))
        phrases = [grammar.render(structure, roll_phrase(structure, pools))]
    else:
        stream = derive.RandomStream()
        structure = (grammar.structure_of_length(args.words) if args.words
                     else grammar.choose_structure(stream, pools, args.bits))
        phrases = [generate(structure, pools, stream) for _ in range(max(1, args.count))]

    bits = grammar.structure_bits(structure, pools) + chosen

    for phrase in phrases:
        print(phrase)

    if not args.quiet:
        span = entropy.describe(entropy.guesses_at(bits, GUESS_RATE))
        print("", file=sys.stderr)
        if key is not None:
            # Only derived mode consults the date; for the others it would be noise.
            print(f"date key   {key}", file=sys.stderr)
            print(f"offset     {functions.get_offset(when):+d} days, from hour "
                  f"{when.hour} mod 3", file=sys.stderr)
        print(f"structure  {'-'.join(structure)}", file=sys.stderr)
        if chosen:
            print(f"           1 of {len(grammar.eligible_structures(pools, args.bits))} "
                  f"eligible, drawn in secret, worth {chosen:.2f} bits", file=sys.stderr)
        print(
            f"entropy    {bits:.1f} bits ({entropy.strength(bits)}); "
            f"{span} at 1e12 guesses/sec",
            file=sys.stderr,
        )
        if not args.lowercase:
            folded = grammar.structure_bits(structure, grammar.build_pools(mixed_case=False))
            print(f"normalised {folded + chosen:.1f} bits ({entropy.strength(folded + chosen)}) "
                  f"if the receiving system normalises text before comparing", file=sys.stderr)


if __name__ == "__main__":
    main()
