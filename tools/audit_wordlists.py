import sys
from math import log2
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sentenceware import dice, grammar

DICE_SIZES = (36, 216, 1296, 7776)


def nearest_dice_target(size):
    for target in DICE_SIZES:
        if size <= target:
            return target
    return DICE_SIZES[-1]


def audit(name, words, capitalized=False, padded=True):
    """Size, entropy and the three faults a list can carry without anyone noticing.

    A capitalized list holds proper nouns, where a capital is the correct spelling
    rather than a stray and a name may run to several words. An unpadded list is one
    English decides the length of -- determiners, prepositions and the closed classes
    -- so the distance to the next dice-clean size is not a shortfall and is not
    reported. Padding those would mean inventing words nobody would pick.
    """
    duplicates = sorted({w for w in words if words.count(w) > 1})
    multiword = [] if capitalized else sorted(w for w in words if " " in w)
    uncased = [] if capitalized else sorted(w for w in words if w != w.lower())
    unique = len(set(words))
    print(f"{name}")
    print(f"  entries {len(words)}  unique {unique}  bits {log2(unique):.2f}")
    if padded:
        target = nearest_dice_target(unique)
        print(f"  dice-clean target {target} "
              f"(add {target - unique} to reach {log2(target):.2f} bits)")
    else:
        count, span, accepted = dice.reach(unique)
        print(f"  sized by English: {count} dice, {span - accepted} of {span} rerolled")
    if duplicates:
        print(f"  duplicates: {', '.join(duplicates)}")
    if multiword:
        print(f"  multiword: {', '.join(multiword)}")
    if uncased:
        print(f"  not lowercase: {', '.join(uncased)}")


def source_lists():
    """Every list as authored, including the ones the generator never draws directly.

    The pools are the wrong thing to audit: they pair each word with its capitalized
    counterpart, tag determiners for number and hand three slots a list they borrow,
    so a duplicate or a stray capital would be hidden behind work the builder did.
    These are the files.
    """
    from sentenceware._adjectives import adjective
    from sentenceware._adverbs import adverb
    from sentenceware._articles import article
    from sentenceware._conjunctions import conjunction
    from sentenceware._copulas import copula
    from sentenceware._days import day
    from sentenceware._mass import mass
    from sentenceware._nouns import noun
    from sentenceware._prepositions import preposition
    from sentenceware._pronouns import pronoun
    from sentenceware._propers import proper
    from sentenceware._subordinators import subordinator
    from sentenceware._verbs import verb

    loose = {"padded": False}
    return (
        ("adjective", adjective, {}),
        ("adverb", adverb, {}),
        ("article", article, loose),
        ("conjunction", conjunction, loose),
        ("copula", copula, loose),
        ("day", day, {"capitalized": True}),
        ("mass", mass, {}),
        ("noun", noun, {}),
        ("preposition", preposition, loose),
        ("pronoun", pronoun, loose),
        # Proper nouns are (name, number) pairs and the names carry their own case, so
        # the audit sees the names and the spelling checks are told to let them be.
        ("proper", [name for name, _ in proper], {"capitalized": True}),
        ("subordinator", subordinator, loose),
        ("verb", verb, {}),
    )


def main():
    for name, words, options in source_lists():
        audit(name, words, **options)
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
