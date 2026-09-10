from hashlib import sha256

from _adjectives import adjective
from _adverbs import adverb
from _articles import article
from _nouns import noun
from _prepositions import preposition
from _verbs import verb

import derive
import entropy

SINGULAR = "singular"
PLURAL = "plural"

# "an" is a rendering of "a", not a separate choice. Every other determiner is
# tagged with the number it forces; those that work either way appear once per
# number, so the number of a noun phrase is settled by its determiner.
SPELLING_ONLY = ("an",)
SINGULAR_ONLY = ("a", "another", "each", "every", "that", "this")
PLURAL_ONLY = ("all", "both", "few", "many", "more", "several", "these", "those")

# Verbs are stored in the base form and agree with a singular subject when
# rendered. Spelling rules cover the list; only "have" is irregular.
SIBILANT_ENDINGS = ("s", "x", "z", "ch", "sh", "o")
IRREGULAR_VERBS = {"have": "has"}

# Nouns are stored in the singular and pluralised when rendered. Spelling rules
# cover most of the list; these are the ones they get wrong.
IRREGULAR_PLURALS = {
    "cactus": "cacti", "child": "children", "dwarf": "dwarves", "echo": "echoes", "fish": "fish",
    "fresco": "frescoes", "fungus": "fungi", "goose": "geese", "half": "halves", "helix": "helices",
    "hero": "heroes", "mango": "mangoes", "millennium": "millennia", "moose": "moose", "mouse": "mice",
    "nucleus": "nuclei", "oasis": "oases", "phenomenon": "phenomena", "potato": "potatoes",
    "quail": "quail", "reindeer": "reindeer", "scarf": "scarves", "self": "selves", "series": "series",
    "sheep": "sheep", "shelf": "shelves", "species": "species", "thesis": "theses", "tomato": "tomatoes",
    "tornado": "tornadoes", "trout": "trout", "vertex": "vertices", "volcano": "volcanoes",
    "vortex": "vortices", "wharf": "wharves", "wolf": "wolves",
}
PLURAL_SIBILANTS = ("s", "x", "z", "ch", "sh")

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


def determiners():
    entries = []
    for word in sorted(set(article) - set(SPELLING_ONLY)):
        if word in SINGULAR_ONLY:
            entries.append((word, SINGULAR))
        elif word in PLURAL_ONLY:
            entries.append((word, PLURAL))
        else:
            entries.append((word, SINGULAR))
            entries.append((word, PLURAL))
    return tuple(sorted(entries))


def build_pools():
    return {
        "adjective": tuple(sorted(set(adjective))),
        "adverb": tuple(sorted(set(adverb))),
        "article": determiners(),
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


def pluralize(noun_word):
    if noun_word in IRREGULAR_PLURALS:
        return IRREGULAR_PLURALS[noun_word]
    if noun_word.endswith(PLURAL_SIBILANTS):
        return noun_word + "es"
    if noun_word.endswith("y") and len(noun_word) > 1 and noun_word[-2] not in "aeiou":
        return noun_word[:-1] + "ies"
    return noun_word + "s"


def render(structure, words):
    rendered = []
    number = SINGULAR
    subject = SINGULAR
    for slot, word in zip(structure, words):
        if slot == "article":
            word, number = word
        elif slot == "noun":
            subject = number
            if number == PLURAL:
                word = pluralize(word)
        elif slot == "verb":
            word = word if subject == PLURAL else conjugate(word)
        rendered.append(word)
    for index, word in enumerate(rendered[:-1]):
        if word == "a" and rendered[index + 1][:1] in "aeiou":
            rendered[index] = "an"
    return " ".join(rendered)
