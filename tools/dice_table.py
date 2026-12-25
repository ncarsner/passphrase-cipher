import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sentenceware import dice, grammar


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Print the roll-to-word table for offline use with physical dice."
    )
    parser.add_argument("lists", nargs="*", help="which lists to print; all of them by default")
    parser.add_argument("--columns", type=int, default=4, help="columns per page of output")
    return parser.parse_args(argv)


def label(word):
    if isinstance(word, tuple):
        return f"{word[0]} ({word[1][:2]})"
    return word


def rows(name, words):
    count = dice.dice_needed(len(words))
    for index, word in enumerate(words):
        roll = "".join(str(d) for d in dice.index_to_roll(index, count))
        yield f"{roll} {label(word)}"


def main(argv=None):
    args = parse_args(argv)
    pools = grammar.build_pools()
    wanted = args.lists or sorted(pools)
    unknown = [name for name in wanted if name not in pools]
    if unknown:
        raise SystemExit(f"unknown list: {', '.join(unknown)}")

    for name in wanted:
        words = pools[name]
        count, span, accepted = dice.reach(len(words))
        print(f"{name} — {len(words)} words, {count} dice")
        if accepted < span:
            last = "".join(str(d) for d in dice.index_to_roll(accepted - 1, count))
            print(f"reroll any result past {last} ({span - accepted} of {span} outcomes)")
        print()
        entries = list(rows(name, words))
        width = max(len(e) for e in entries) + 2
        per_column = -(-len(entries) // args.columns)
        for line in range(per_column):
            cells = []
            for column in range(args.columns):
                position = column * per_column + line
                if position < len(entries):
                    cells.append(entries[position].ljust(width))
            print("".join(cells).rstrip())
        print()


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:  # a pager or head closed the stream
        sys.stderr.close()
