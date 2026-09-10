from hashlib import sha256

from _adjectives import adjective
from _adverbs import adverb
from _articles import article
from _nouns import noun
from _prepositions import preposition
from _verbs import verb

import derive
import entropy

# "an" is a rendering of "a", not a separate choice; plural determiners are
# dropped because every noun in the list is singular.
PLURAL_ONLY = ("an", "more", "these", "those")

# Verbs are stored in the base form and agree with a singular subject when
# rendered. Spelling rules cover the list; only "have" is irregular.
SIBILANT_ENDINGS = ("s", "x", "z", "ch", "sh", "o")
IRREGULAR_VERBS = {"have": "has"}

STRUCTURES = (
    ("article", "adjective", "noun", "verb", "preposition", "article", "adjective", "noun"),
    ("article", "noun", "verb", "adverb", "preposition", "article", "adjective", "noun"),
    ("article", "adjective", "noun", "adverb", "verb", "article", "adjective", "noun"),
    ("article", "noun", "verb", "preposition", "article", "adjective", "noun", "adverb"),
    ("article", "adjective", "noun", "adverb", "verb", "preposition", "article", "adjective", "noun"),
    ("article", "noun", "preposition", "article", "noun", "verb", "article", "adjective", "noun"),
    ("article", "adjective", "noun", "verb", "adverb", "preposition", "article", "adjective", "noun"),
    ("article", "adjective", "noun", "verb", "article", "adjective", "noun", "preposition", "article", "noun"),
    ("article", "adjective", "noun", "verb", "article", "noun", "preposition", "article", "adjective", "noun"),
    ("article", "adjective", "noun", "preposition", "article", "noun", "verb", "article", "adjective", "noun"),
    ("article", "noun", "verb", "preposition", "article", "adjective", "noun", "preposition", "article", "adjective", "noun"),
    ("article", "adjective", "noun", "adverb", "verb", "article", "adjective", "noun", "preposition", "article", "noun"),
    ("article", "adjective", "noun", "verb", "adverb", "preposition", "article", "adjective", "noun", "preposition", "article", "noun"),
)


def build_pools():
    return {
        "adjective": tuple(sorted(set(adjective))),
        "adverb": tuple(sorted(set(adverb))),
        "article": tuple(sorted(set(article) - set(PLURAL_ONLY))),
        "noun": tuple(sorted(set(noun))),
        "preposition": tuple(sorted(set(preposition))),
        "verb": tuple(sorted(set(verb))),
    }


def structure_bits(structure, pools):
    return entropy.bits_for([len(pools[slot]) for slot in structure])


def eligible_structures(pools, target_bits):
    matches = tuple(s for s in STRUCTURES if structure_bits(s, pools) >= target_bits)
    return matches or STRUCTURES


def structure_for(date_key, pools, target_bits):
    candidates = eligible_structures(pools, target_bits)
    digest = sha256(f"structure|{date_key}".encode("utf-8")).digest()
    return candidates[int.from_bytes(digest, "big") % len(candidates)]


def compose(structure, pools, stream):
    return [derive.choose(stream, pools[slot]) for slot in structure]


def conjugate(verb):
    head, separator, tail = verb.partition(" ")
    if separator:
        return f"{conjugate(head)}{separator}{tail}"
    if head in IRREGULAR_VERBS:
        return IRREGULAR_VERBS[head]
    if head.endswith(SIBILANT_ENDINGS):
        return head + "es"
    if head.endswith("y") and len(head) > 1 and head[-2] not in "aeiou":
        return head[:-1] + "ies"
    return head + "s"


def render(structure, words):
    rendered = [conjugate(w) if slot == "verb" else w for slot, w in zip(structure, words)]
    for index, word in enumerate(rendered[:-1]):
        if word == "a" and rendered[index + 1][:1] in "aeiou":
            rendered[index] = "an"
    return " ".join(rendered)
