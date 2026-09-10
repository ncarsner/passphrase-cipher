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


def render(words):
    rendered = []
    for index, word in enumerate(words):
        following = words[index + 1] if index + 1 < len(words) else ""
        if word == "a" and following[:1] in "aeiou":
            word = "an"
        rendered.append(word)
    return " ".join(rendered)
