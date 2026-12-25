"""Pricing a phrase the tool did not draw.

The generator knows what its own phrases are worth because it knows what it drew.
A phrase that arrives from outside carries no such record, so the only thing that
can be said about it is what it *would* have been worth had this tool produced it:
each word found in a list, each list priced by its size, the whole added up.

That figure is a ceiling twice over, and both reasons are load-bearing.

A word can sit in several lists -- "but" is a conjunction and a preposition, "looks"
is a copula and a verb -- so a phrase has several readings and they are not worth
the same. An attacker takes the cheapest one, so the reading here is the cheapest
one: of every way the words can be accounted for, the one adding up to the fewest
bits. A word in no list is worth nothing rather than something unmeasured, and an
auxiliary the grammar would have supplied for free is read as free even where it
could also have been drawn. Every uncertainty resolves downward, on purpose.

The second reason is the one that matters more. A phrase a person chose is not a
phrase drawn uniformly from these lists, however neatly it maps onto them. It came
from a distribution an attacker can model and this tool cannot, and no arithmetic
here bounds the gap. So the figure is good for rejecting a phrase and useless for
accepting one: under the target it proves the phrase too weak, over the target it
proves nothing at all.
"""

from collections import namedtuple
from functools import lru_cache

from . import entropy, grammar

# The readings a word can be given, which are the lists it could have been drawn
# from. The derived slots are not among them: "bare_noun" and "noun" draw from the
# same list and cost the same, so reporting one would name a grammatical role this
# has no way to establish.
READINGS = ("article", "noun", "verb", "adjective", "adverb", "mass", "proper",
            "preposition", "copula", "conjunction", "subordinator", "pronoun",
            "day")

# Words the grammar supplies rather than draws: the perfect's "have", the
# progressive's "be", the "do" that carries a negative, and "not" itself. They are
# worth nothing, which is recorded as a list of one -- `entropy.bits_for` skips a
# list that holds no choice, so the zero falls out of the same arithmetic as
# everything else instead of being special-cased.
SUPPLIED = "supplied"
FREE = 1

# A word the phrase has already used. The generator has a slot for this -- "=3"
# repeats what was rendered at position 3, draws nothing and is worth nothing -- so a
# phrase that says a word twice has to be read the same way, or a repeat would be
# priced above what the tool itself would have charged for it. That is the one
# direction this must never round in.
ECHO = "echo"

# The apostrophe, and the curly one a phone or a word processor puts in its place.
APOSTROPHE = "'"
CURLY_APOSTROPHE = "\u2019"

# Punctuation the generator never emits, stripped from the ends of a word so that a
# phrase typed with a full stop is not read as one unknown word. Hyphens are left
# alone: they occur inside entries the lists actually hold. An apostrophe never does,
# but only one at the end of a word can be dropped on sight -- a plural possessive,
# or a quotation mark. One inside a word is `split_apostrophe`'s to settle.
PUNCTUATION = ".,;:!?\"()[]" + APOSTROPHE

# What a contraction leaves of each auxiliary, and of the negative.
CLITICS = {"am": "'m", "are": "'re", "is": "'s", "has": "'s", "have": "'ve"}
NEGATIVE_CLITIC = "n't"

# An "'s" after anything but a pronoun, carried as a token of its own because it has
# two readings and the cheaper has to win. It is a mark dropped into a word ("the
# mountain's" for "the mountains") or it is a contracted auxiliary ("the snow's
# fading"). "is" stands for "has" as well: both are supplied, so both are free.
AMBIGUOUS_S = "'s"
CONTRACTED_S = "is"

Reading = namedtuple("Reading", "word reading bits entry")
Report = namedtuple("Report", "words bits unread")


def forms(reading, entry):
    """Every way an entry can appear in a rendered phrase.

    The inflections come from `grammar` rather than from a second set of rules here.
    A phrase is read back through the same functions that wrote it, so a spelling
    rule cannot be right in one direction and wrong in the other.
    """
    if reading == "article":
        word = entry[0]
        # "an" is a rendering of a drawn "a", so it is read as one.
        return {word, "an"} if word == "a" else {word}
    if reading == "proper":
        return {entry[0]}
    if reading == "noun":
        return {entry, grammar.pluralize(entry)}
    if reading == "verb":
        return {entry, grammar.conjugate(entry),
                grammar.past_participle(entry), grammar.present_participle(entry)}
    if reading == "copula":
        return {grammar.inflect_finite(entry, number)
                for number in (grammar.SINGULAR, grammar.PLURAL, grammar.FIRST)}
    if reading == "pronoun":
        return {grammar.ALWAYS_CAPITAL.get(entry, entry)}
    return {entry}


def supplied_forms():
    """The auxiliaries and the negative particle, in every form they are written in."""
    auxiliaries = (grammar.PERFECT_AUXILIARY, grammar.PROGRESSIVE_AUXILIARY,
                   grammar.DO_SUPPORT)
    numbers = (grammar.SINGULAR, grammar.PLURAL, grammar.FIRST)
    # An imperative agrees with nothing and borrows the bare form, which needs no
    # entry of its own: every English verb but "be" spells its bare form and its
    # plural finite form the same way, and "be" is not one of these three.
    written = {grammar.inflect_finite(auxiliary, number)
               for auxiliary in auxiliaries for number in numbers}
    written.add(grammar.NEGATIVE)
    return frozenset(written)


def _index(pools, initial=False, fold=False):
    """Every renderable form mapped to the readings that produce it, and what each cost.

    `initial` builds the table for the first word of a phrase, where the sentence
    capital hides a drawn one. It narrows each cased pool exactly as the generator
    does, so a phrase opening on a content word is priced at the half-list it would
    really have been drawn from, and it enters each form under both cases: the
    capital carries nothing in that position, so it is not held against a phrase
    typed without one. A proper noun is unmoved by this -- its capital is part of the
    name rather than the sentence, so only the capitalized form is ever entered.

    `fold` is the table a system that normalizes text would read against. It lowers
    every key, which is not the same as lowering every pool: the pools already
    settle what case is worth, and the proper nouns keep their capitals there
    because those were never drawn. Folding the key rather than the entry is what
    lets a normalized "quito" still find the name it flattened.
    """
    index = {}

    def enter(form, reading, size, entry):
        spellings = {form, grammar.upper_first(form)} if initial else {form}
        for spelling in spellings:
            key = spelling.lower() if fold else spelling
            index.setdefault(key, {})[reading] = (entropy.bits_for([size]), entry)

    for reading in READINGS:
        pool = pools[reading]
        if initial:
            pool = grammar.initial_pool(reading, pool)
        for entry in pool:
            for form in forms(reading, entry):
                enter(form, reading, len(pool), entry)
    for form in supplied_forms():
        # No entry: a supplied word was never drawn, so there is nothing for a later
        # word to be an echo of, and nothing it can be an echo of itself.
        enter(form, SUPPLIED, FREE, None)
    return index


@lru_cache(maxsize=None)
def tables(mixed_case=True):
    """The two lookup tables and the longest entry any of them holds, built once."""
    pools = grammar.build_pools(mixed_case=mixed_case)
    names = [name for name, _ in pools["proper"]] + list(pools["day"])
    span = max(len(name.split()) for name in names)
    fold = not mixed_case
    return _index(pools, fold=fold), _index(pools, initial=True, fold=fold), span


@lru_cache(maxsize=None)
def contractions():
    """Every contraction of a word pair the grammar can write, mapped to the pair.

    Built from `grammar` for the reason `forms` is: agreement is settled there, so
    "we're" expands and "it're" does not. A contraction the grammar has no expansion
    for -- "we'll", "she'd", "can't" -- is absent, and is read as a word in no list.
    """
    table = {}
    for pronoun in grammar.pronoun:
        number = grammar.pronoun_number(pronoun)
        for auxiliary in (grammar.PROGRESSIVE_AUXILIARY, grammar.PERFECT_AUXILIARY):
            finite = grammar.inflect_finite(auxiliary, number)
            table.setdefault(pronoun + CLITICS[finite], (pronoun, finite))
    for auxiliary in supplied_forms() - {grammar.NEGATIVE}:
        table[auxiliary + NEGATIVE_CLITIC] = (auxiliary, grammar.NEGATIVE)
    return table


def split_apostrophe(word):
    """The words a typed word stands for, once any apostrophe in it is accounted for.

    Never by deleting the mark and looking up what is left. That turns "we'll" into
    "well" and "she'd" into "shed", which are real entries and the wrong words, so
    anything not recognized here keeps its apostrophe and matches nothing. The first
    word keeps the case it was typed in, because case is worth a bit.
    """
    expansion = contractions().get(word.lower())
    if expansion:
        first, second = expansion
        return word[:len(first)], second
    if word.endswith(AMBIGUOUS_S):
        return word[:-len(AMBIGUOUS_S)], AMBIGUOUS_S
    return (word,)


def tokenize(phrase, fold=False):
    """The words of a phrase, trimmed of punctuation and optionally folded to one case.

    Contractions come back expanded, so this can return more words than were typed.
    """
    words = []
    for raw in phrase.replace(CURLY_APOSTROPHE, APOSTROPHE).split():
        word = raw.strip(PUNCTUATION)
        if word:
            words.extend(split_apostrophe(word.lower() if fold else word))
    return tuple(words)


def spell(tokens):
    """A run of tokens as the lists would spell it.

    An "'s" on its own is the auxiliary. After a word it is the letter, and the pair
    is looked up as one word.
    """
    if tokens == (AMBIGUOUS_S,):
        return CONTRACTED_S
    return " ".join(tokens).replace(" " + AMBIGUOUS_S, "s")


def echo(readings):
    """The same readings with every word the phrase has already drawn marked free.

    Matched on the entry behind the word rather than on the word, because an entry
    can come back inflected differently: the generator's "=1" repeats a drawn noun,
    and "Those zippers ... your zipper" is that noun twice however the determiners
    number it. Applied after the reading is settled, since which list a word came
    from is what says whether two words are the same word.
    """
    seen = set()
    priced = []
    for reading in readings:
        if reading.entry is not None and reading.entry in seen:
            priced.append(reading._replace(reading=ECHO, bits=0.0))
            continue
        seen.add(reading.entry)
        priced.append(reading)
    return tuple(priced)


def read(phrase, mixed_case=True):
    """The cheapest reading of a phrase: every word priced, and the total.

    Cheapest by two keys in order, and the order is what keeps the first honest.
    Bits alone would be minimized by reading every word as unknown and reporting
    nothing at all, so a reading that accounts for more of the phrase always wins
    over one that accounts for less, and only then does the smaller list win. Spans
    of up to several words are tried at each position because a compound proper noun
    is one draw: "Abu Dhabi" is a name, not an adjective and a mystery. The widest is
    tried first, so that "mountain's" is reported as "mountains" where that costs the
    same as "mountain is".
    """
    index, initial, span = tables(mixed_case)
    words = tokenize(phrase, fold=not mixed_case)

    # Solved from the back, so that the reading of each position already knows the
    # best the rest of the phrase can do.
    best = [None] * (len(words) + 1)
    best[len(words)] = (0, 0.0, ())
    for start in range(len(words) - 1, -1, -1):
        table = initial if start == 0 else index
        chosen = None
        for width in range(min(span, len(words) - start), 0, -1):
            form = spell(words[start:start + width])
            for reading, (bits, entry) in table.get(form, {}).items():
                unread, total, rest = best[start + width]
                here = (unread, bits + total,
                        (Reading(form, reading, bits, entry),) + rest)
                if chosen is None or here[:2] < chosen[:2]:
                    chosen = here
        unread, total, rest = best[start + 1]
        unknown = (unread + 1, total, (Reading(words[start], None, 0.0, None),) + rest)
        best[start] = chosen if chosen is not None and chosen[:2] <= unknown[:2] else unknown

    unread, _, readings = best[0]
    readings = echo(readings)
    return Report(readings, sum(reading.bits for reading in readings), unread)
