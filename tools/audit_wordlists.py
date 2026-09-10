import sys
from math import log2
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import grammar

DICE_SIZES = (36, 216, 1296, 7776)


def nearest_dice_target(size):
    for target in DICE_SIZES:
        if size <= target:
            return target
    return DICE_SIZES[-1]


def audit(name, words):
    duplicates = sorted({w for w in words if words.count(w) > 1})
    multiword = sorted(w for w in words if " " in w)
    uncased = sorted(w for w in words if w != w.lower())
    unique = len(set(words))
    target = nearest_dice_target(unique)
    print(f"{name}")
    print(f"  entries {len(words)}  unique {unique}  bits {log2(unique):.2f}")
    print(f"  dice-clean target {target} (add {target - unique} to reach {log2(target):.2f} bits)")
    if duplicates:
        print(f"  duplicates: {', '.join(duplicates)}")
    if multiword:
        print(f"  multiword: {', '.join(multiword)}")
    if uncased:
        print(f"  not lowercase: {', '.join(uncased)}")


def main():
    from _adjectives import adjective
    from _adverbs import adverb
    from _articles import article
    from _nouns import noun
    from _prepositions import preposition
    from _verbs import verb

    for name, words in (
        ("adjective", adjective),
        ("adverb", adverb),
        ("article", article),
        ("noun", noun),
        ("preposition", preposition),
        ("verb", verb),
    ):
        audit(name, words)
        print()

    pools = grammar.build_pools()
    print("structures")
    for structure in grammar.STRUCTURES:
        print(f"  {grammar.structure_bits(structure, pools):6.1f} bits  {'-'.join(structure)}")


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:  # a pager or head closed the stream
        sys.stderr.close()
