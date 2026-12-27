import argparse
import os
import sys
from datetime import datetime
from getpass import getpass

from . import affix, derive, dice, entropy, functions, grammar, verify

SECRET_ENV = "PASSPHRASE_SECRET"
DEFAULT_TARGET_BITS = 77.5
GUESS_RATE = 1e12


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        prog="sentenceware",
        description="Generate a passphrase that reads as a sentence, and report how strong it is.",
    )
    parser.add_argument(
        "--mode",
        choices=("random", "derived", "dice"),
        default="random",
        help="random (the default) makes a new phrase every time; derived makes the same phrase "
        "again from your secret, the label and the date; dice builds one from dice you roll",
    )
    parser.add_argument("--label", metavar="NAME",
                        help="what a derived phrase is for, such as a site name; each label gives "
                        "a different phrase (derived mode only)")
    parser.add_argument("--rotate", choices=functions.GRANULARITIES,
                        help="how often a derived phrase changes; the default is day "
                        "(derived mode only)")
    parser.add_argument("--at", metavar="WHEN",
                        help="make the derived phrase for another date or time, such as "
                        "2026-09-10 or 2026-09-10T14:30 (derived mode only)")
    parser.add_argument("--bits", type=float, metavar="N",
                        help=f"the least strength to accept; the default is {DEFAULT_TARGET_BITS}, "
                        "about six diceware words")
    parser.add_argument("--count", type=int, metavar="N",
                        help="how many phrases to print (random mode only)")
    parser.add_argument("--words", type=int, metavar="N",
                        help=f"make the phrase exactly N words long, {grammar.MINIMUM} or more; "
                        "13 is a good balance of strength and memory")
    parser.add_argument("--shape", choices=sorted(grammar.SHAPES),
                        help="model the phrase on a named example; it can run longer than "
                        "the example; see --shapes")
    parser.add_argument("--shapes", action="store_true",
                        help="list the named shapes, the example each is modeled on and how "
                        "strong each is, then exit")
    parser.add_argument("--lowercase", action="store_true",
                        help="leave out the random capitals, for a site that ignores them; "
                        "costs one bit for each noun, verb, adjective and adverb")
    parser.add_argument("--affix", action="store_true",
                        help="add a random capital letter, digit and symbol to the end, for a "
                        f"site that requires them; adds {affix.bits():.2f} bits")
    parser.add_argument("--verify", action="store_true",
                        help="check a phrase of your own instead, typed or piped in; the result "
                        "can show that it is weak, never that it is strong")
    parser.add_argument("--quiet", action="store_true", help="print only the phrase")
    args = parser.parse_args(argv)
    refuse_ignored(args)
    return args


def refuse_ignored(args):
    """Stop on an option that would do nothing, rather than print a phrase as if it had.

    A label in random mode is the one that matters: the phrase looks like any other and
    cannot be made again.
    """
    if args.mode != "derived":
        for option in ("label", "rotate", "at"):
            if getattr(args, option) is not None:
                raise SystemExit(f"--{option} only works with --mode derived")
    if args.count is not None:
        if args.count < 1:
            raise SystemExit("--count must be 1 or more")
        if args.count > 1 and args.mode != "random":
            raise SystemExit(f"--count only works in random mode; --mode {args.mode} makes one phrase")
    if args.words is not None and args.words < grammar.MINIMUM:
        raise SystemExit(f"--words must be {grammar.MINIMUM} or more")


def read_moment(text):
    if text is None:
        return datetime.now()
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        raise SystemExit(f"--at does not understand {text!r}; "
                         "write it like 2026-09-10 or 2026-09-10T14:30") from None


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
    "This is an upper limit, not a measurement. It assumes every word was picked at",
    "random from a list. A phrase you thought of was not: people choose words in ways",
    "an attacker can predict, so it is easier to guess than this, by an amount this",
    "tool cannot tell. A low figure proves the phrase weak. A high one proves nothing.",
)
UNREAD = "in no list"
SPEED = "to guess at a trillion tries a second"
FOLDED = "if the site ignores capitals"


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
          f"{span} {SPEED}")
    if not args.lowercase:
        folded = verify.read(phrase, mixed_case=False)
        print(f"at most {folded.bits:.1f} bits ({entropy.strength(folded.bits)}) "
              f"{FOLDED}")
    print("", file=sys.stderr)
    if report.unread:
        print(f"{report.unread} of {len(report.words)} words are in no list here and are "
              f"counted as nothing, so the figure may be too low", file=sys.stderr)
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
    """Each shape beside its baseline. The word count is the baseline's, as a reader counts it."""
    print(f"{'shape':<9}{'words':>5}{'bits':>7}  example")
    for name in sorted(grammar.SHAPES, key=lambda n: -grammar.structure_bits(grammar.grow(n), pools)):
        grown = grammar.grow(name)
        baseline = grammar.BASELINES[name]
        print(f"{name:<9}{len(baseline.split()):>5}"
              f"{grammar.structure_bits(grown, pools):>7.1f}  {baseline}")
    print("\nbits is the strength of the phrase --shape prints, which can run longer than its example")


def shape_for(args, pools, target):
    """The structure to fill, and what choosing it was worth."""
    if args.words or args.shape:
        fixed = grammar.structure_of_length(args.words) if args.words else grammar.grow(args.shape)
        worth = grammar.structure_bits(fixed, pools) + (affix.bits() if args.affix else 0.0)
        # The default target is for choosing a shape. One the reader chose is held to a
        # target only if they gave one.
        if args.bits is not None and not worth >= args.bits:
            chosen = f"--words {args.words}" if args.words else f"--shape {args.shape}"
            raise SystemExit(f"{chosen} gives {worth:.1f} bits, less than --bits {args.bits:g}")
        return fixed, 0.0
    try:
        return None, grammar.selection_bits(pools, target)
    except ValueError as complaint:
        raise SystemExit(f"{complaint}; for a longer phrase, use --words instead") from None


def main(argv=None):
    args = parse_args(argv)
    when = read_moment(args.at)
    target = DEFAULT_TARGET_BITS if args.bits is None else args.bits

    pools = grammar.build_pools(mixed_case=not args.lowercase)
    if args.shapes:
        return list_shapes(pools)
    if args.verify:
        if args.shape or args.words:
            raise SystemExit("--verify reads a phrase; it does not build one")
        return verify_phrase(read_phrase(), args)
    if args.shape and args.words:
        raise SystemExit("--shape and --words both set the structure; pick one")
    key = functions.date_key(when, args.rotate or "day") if args.mode == "derived" else None

    # The structure is drawn, not derived from the date. --words and --shape fix it
    # instead, and a fixed shape is worth nothing extra because the reader chose it.
    fixed, chosen = shape_for(args, pools, target)

    if args.mode == "derived":
        stream = derive.KeyStream(read_secret(), derive.context_string(key, args.label or ""))
        structure = fixed or grammar.choose_structure(stream, pools, target)
        phrases = [generate(structure, pools, stream)]
        affixes = [affix.draw(stream)] if args.affix else None
    elif args.mode == "dice":
        structure = fixed or roll_structure(pools, target)
        phrases = [grammar.render(structure, roll_phrase(structure, pools))]
        affixes = [roll_affix()] if args.affix else None
    else:
        stream = derive.RandomStream()
        structure = fixed or grammar.choose_structure(stream, pools, target)
        phrases = [generate(structure, pools, stream) for _ in range(args.count or 1)]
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
            print(f"           1 of {len(grammar.eligible_structures(pools, target))} possible "
                  f"sentence shapes, which adds {chosen:.2f} bits", file=sys.stderr)
        print(
            f"entropy    {bits:.1f} bits ({entropy.strength(bits)}); "
            f"{span} {SPEED}",
            file=sys.stderr,
        )
        if not args.lowercase:
            # Folding case does not touch the affix: 26 uppercase letters are still 26
            # distinct letters once lowercased, and the digit and symbol are unmoved.
            folded = grammar.structure_bits(structure, grammar.build_pools(mixed_case=False))
            folded += chosen + (affix.bits() if args.affix else 0.0)
            print(f"           {folded:.1f} bits ({entropy.strength(folded)}) {FOLDED}",
                  file=sys.stderr)
        if args.affix:
            print(f"affix      {affix.bits():.2f} of those bits come from the letter, digit and "
                  f"symbol at the end", file=sys.stderr)
