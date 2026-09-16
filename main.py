import argparse
import os
import sys
from datetime import datetime
from getpass import getpass

import affix
import derive
import dice
import entropy
import functions
import grammar
import verify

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
    parser.add_argument("--shape", choices=sorted(grammar.SHAPES),
                        help="use a named shape, grown to the recall budget, instead of "
                        "drawing one; see --shapes for what each is worth")
    parser.add_argument("--shapes", action="store_true",
                        help="list the named shapes with their measurements and exit")
    parser.add_argument("--lowercase", action="store_true",
                        help="draw content words in lowercase only, for a system that normalizes "
                        "text before comparing; costs one bit per content word")
    parser.add_argument("--affix", action="store_true",
                        help="append a random uppercase letter, digit and symbol, for a system "
                        f"whose composition policy rejects a phrase of words; worth "
                        f"{affix.bits():.2f} bits")
    parser.add_argument("--verify", action="store_true",
                        help="price a phrase read from stdin instead of generating one; "
                        "what it reports is a ceiling, which is grounds to reject a "
                        "phrase and never grounds to accept one")
    parser.add_argument("--quiet", action="store_true", help="print the phrase only")
    return parser.parse_args(argv)


def read_secret():
    secret = os.environ.get(SECRET_ENV)
    if secret:
        return secret
    if not sys.stdin.isatty():
        raise SystemExit(f"derived mode needs a secret in ${SECRET_ENV} or an interactive prompt")
    return getpass("master secret: ")


def read_phrase(source=None):
    """The phrase to price, off stdin.

    Never an argument. A passphrase passed on the command line is written to a shell
    history and shown to anyone reading the process table, and a phrase somebody is
    weighing up is a passphrase whether or not they have adopted it yet. Typing it is
    silent for the same reason the master secret is, and nothing is lost by that: the
    report reads every word back, so a typo shows up as a word in no list.
    """
    source = source or sys.stdin
    if source.isatty():
        return getpass("phrase: ")
    return source.readline()


# The framing this mode lives or dies by. A bits figure attached to a phrase somebody
# chose reads as a verdict, and the arithmetic behind it does not support one.
CEILING = (
    "This is a ceiling, not a measurement. Every word is priced as though it had been",
    "drawn uniformly from the list it was found in, and a phrase you thought of was",
    "not: it comes from a distribution an attacker can model and this tool cannot, by",
    "a margin nothing here bounds. Under your target the figure proves the phrase too",
    "weak. Over your target it proves nothing at all.",
)
UNREAD = "in no list"


def verify_phrase(phrase, args):
    """Report what a phrase would have been worth had this tool drawn it."""
    report = verify.read(phrase, mixed_case=not args.lowercase)
    if not report.words:
        raise SystemExit("no phrase on stdin to verify")
    if not args.quiet:
        word_column = max(len(word.word) for word in report.words)
        reading_column = max(len(word.reading or UNREAD) for word in report.words)
        for word in report.words:
            print(f"{word.word:<{word_column}}  {word.reading or UNREAD:<{reading_column}}"
                  f"{word.bits:>7.1f}")
        print("")
    span = entropy.describe(entropy.guesses_at(report.bits, GUESS_RATE))
    print(f"at most {report.bits:.1f} bits ({entropy.strength(report.bits)}); "
          f"{span} at 1e12 guesses/sec")
    if not args.lowercase:
        folded = verify.read(phrase, mixed_case=False)
        print(f"at most {folded.bits:.1f} bits ({entropy.strength(folded.bits)}) "
              f"if the receiving system normalizes text before comparing")
    print("", file=sys.stderr)
    if report.unread:
        print(f"{report.unread} of {len(report.words)} words are in no list here and are "
              f"counted as nothing, so even the ceiling is understated", file=sys.stderr)
    for line in CEILING:
        print(line, file=sys.stderr)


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


def roll_affix(prompts=None, source=None):
    """The affix comes off the table too, one roll per class."""
    prompts = prompts or sys.stderr
    source = source or sys.stdin
    return "".join(roll_choice(name, characters, prompts, source)
                   for name, characters in affix.ALPHABETS)


def roll_structure(pools, target_bits, prompts=None, source=None):
    """The shape comes off the table too, not off the clock."""
    candidates = grammar.eligible_structures(pools, target_bits)
    return roll_choice("structure", candidates, prompts or sys.stderr, source or sys.stdin)


def roll_phrase(structure, pools, prompts=None, source=None):
    prompts = prompts or sys.stderr
    source = source or sys.stdin
    words = []
    for index, slot in enumerate(structure):
        if grammar.repeats(slot):
            # An echoed slot draws no word, so there is nothing to roll for it.
            words.append(words[int(slot[1:])])
            continue
        pool = grammar.pool_for(structure, index, pools)
        words.append(roll_choice(grammar.base_slot(slot), pool, prompts, source))
    return words


def generate(structure, pools, stream):
    words = grammar.compose(structure, pools, stream)
    return grammar.render(structure, words)


def list_shapes(pools):
    print(f"{'shape':<9}{'words':>6}{'chunks':>7}{'bits':>7}  baseline")
    for name in sorted(grammar.SHAPES, key=lambda n: -grammar.structure_bits(grammar.grow(n), pools)):
        grown = grammar.grow(name)
        print(f"{name:<9}{grammar.word_count(grown):>6}{grammar.chunks(grown):>7}"
              f"{grammar.structure_bits(grown, pools):>7.1f}  {grammar.BASELINES[name]}")


def shape_for(args, pools):
    """The structure to fill, and what choosing it was worth."""
    if args.words:
        return grammar.structure_of_length(args.words), 0.0
    if args.shape:
        return grammar.grow(args.shape), 0.0
    return None, grammar.selection_bits(pools, args.bits)


def main(argv=None):
    args = parse_args(argv)
    when = datetime.fromisoformat(args.at) if args.at else datetime.now()

    pools = grammar.build_pools(mixed_case=not args.lowercase)
    if args.shapes:
        return list_shapes(pools)
    if args.verify:
        if args.shape or args.words:
            raise SystemExit("--verify reads a phrase; it does not build one")
        return verify_phrase(read_phrase(), args)
    if args.shape and args.words:
        raise SystemExit("--shape and --words both set the structure; pick one")
    key = functions.date_key(when, args.rotate) if args.mode == "derived" else None

    # The structure is drawn, not derived from the date. --words and --shape fix it
    # instead, and a fixed shape is worth nothing extra because the reader chose it.
    fixed, chosen = shape_for(args, pools)

    if args.mode == "derived":
        stream = derive.KeyStream(read_secret(), derive.context_string(key, args.label))
        structure = fixed or grammar.choose_structure(stream, pools, args.bits)
        phrases = [generate(structure, pools, stream)]
        affixes = [affix.draw(stream)] if args.affix else None
    elif args.mode == "dice":
        structure = fixed or roll_structure(pools, args.bits)
        phrases = [grammar.render(structure, roll_phrase(structure, pools))]
        affixes = [roll_affix()] if args.affix else None
    else:
        stream = derive.RandomStream()
        structure = fixed or grammar.choose_structure(stream, pools, args.bits)
        phrases = [generate(structure, pools, stream) for _ in range(max(1, args.count))]
        affixes = [affix.draw(stream) for _ in phrases] if args.affix else None

    if affixes is not None:
        phrases = [affix.attach(phrase, tail) for phrase, tail in zip(phrases, affixes)]

    bits = grammar.structure_bits(structure, pools) + chosen
    if args.affix:
        bits += affix.bits()

    for phrase in phrases:
        print(phrase)

    if not args.quiet:
        span = entropy.describe(entropy.guesses_at(bits, GUESS_RATE))
        print("", file=sys.stderr)
        if key is not None:
            # Only derived mode consults the date; for the others it would be noise.
            print(f"date key   {key}", file=sys.stderr)
        print(f"structure  {'-'.join(structure)}", file=sys.stderr)
        if chosen:
            print(f"           1 of {len(grammar.eligible_structures(pools, args.bits))} "
                  f"eligible, drawn in secret, worth {chosen:.2f} bits", file=sys.stderr)
        print(
            f"entropy    {bits:.1f} bits ({entropy.strength(bits)}); "
            f"{span} at 1e12 guesses/sec",
            file=sys.stderr,
        )
        if args.affix:
            # Folding case does not touch it: 26 uppercase letters are still 26
            # distinct letters once lowercased, and the digit and symbol are unmoved.
            print(f"affix      {affix.bits():.2f} bits of it, one draw from each of "
                  f"{', '.join(str(len(c)) for _, c in affix.ALPHABETS)}", file=sys.stderr)
        if not args.lowercase:
            folded = grammar.structure_bits(structure, grammar.build_pools(mixed_case=False))
            folded += chosen + (affix.bits() if args.affix else 0.0)
            print(f"normalized {folded:.1f} bits ({entropy.strength(folded)}) "
                  f"if the receiving system normalizes text before comparing", file=sys.stderr)


if __name__ == "__main__":
    main()
