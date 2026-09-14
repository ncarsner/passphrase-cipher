
from functools import lru_cache

from _adjectives import adjective
from _adverbs import adverb
from _articles import article
from _conjunctions import conjunction
from _copulas import copula
from _mass import mass
from _nouns import noun
from _prepositions import preposition
from _pronouns import pronoun
from _propers import proper
from _subordinators import subordinator
from _verbs import verb
from _weekdays import weekday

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

# Copulas are stored as lemmas and agree with their subject. Only "be" is
# suppletive; the rest take the ordinary third-person -s in the singular.
COPULA_FORMS = {"be": ("is", "are")}
FIRST_PERSON_COPULA = {"be": "am"}
THIRD_PERSON = ("he", "it", "she")
# "i" and "you" take the same verb form as a plural subject, except for the copula.
FIRST = "first"
FIRST_PERSON_PRONOUN = "i"

# English capitalises the first-person singular pronoun wherever it lands, so the
# capital is applied when the word is rendered and the entry stays lowercase in
# the pool.
#
# Not stored capitalised, which is how PROPER_SLOTS handles the same kind of fixed
# capital, and for two reasons. Only one of the seven pronouns takes a capital, so
# sorting the pool would move "I" ahead of "he" and shift every index after it --
# and derive.choose indexes into that order, so every derived phrase drawing a
# pronoun would change. The weekdays avoided this because all seven were
# capitalised together and sorted the same either way. Storing it would also break
# the agreement lookup in render, which reads the entry by value: a stored "I"
# would miss FIRST_PERSON_COPULA, fall through to the plural branch, and print
# "I are".
ALWAYS_CAPITAL = {FIRST_PERSON_PRONOUN: "I"}

# Slots that draw from another list rather than one of their own. A bare noun
# phrase carries no determiner, which is how mass nouns, weekdays and bare
# plurals are used.
SLOT_SOURCE = {"bare_noun": "noun", "bare_plural": "noun", "imperative": "verb"}
BARE = ("mass", "weekday", "bare_noun", "bare_plural", "proper")

# BARE is a promise to the renderer, and a constraint on every structure. A
# determiner carries the number it forces and `render` pluralises the noun after
# it, so a plural determiner in front of a bare slot asks for a plural the slot
# cannot give: "many carbon", or a "these" contradicting the number a compound
# proper noun already carries. No shape places one there today, which is the only
# reason the fault has never been seen. A test over every structure the generator
# can build holds the line, so a new shape that gets it wrong fails the build
# rather than quietly rendering nonsense.

# Slots whose entries are stored capitalised. They are proper nouns, so English
# fixes the capital and the dice never choose it -- which is also why they are
# excluded from CASED below: there is no unmarked lowercase form to pair them
# with, and a drawn capital is only worth a bit when it could have been absent.
PROPER_SLOTS = ("proper", "weekday")

# A slot written "=3" repeats whatever was rendered at position 3. It draws no
# word, so it carries no entropy and adds no chunk — the reader already holds
# that word. The connective slots around it are still rolled fresh.
REPEAT = "="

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


# --- Building a phrase of an exact length -----------------------------------
#
# `--words N` asks for a sentence of exactly N words, which is a planning problem
# rather than a lookup: the same length can be spent on determiners or on content,
# and the two are not worth the same. The planner builds from constituents -- a
# whole noun phrase, a whole predicate, a whole trailing phrase -- rather than from
# loose slots, which is also what keeps BARE honest. An article only ever appears
# inside a unit that supplies its own noun, so it can never land in front of a
# bare slot however the units are arranged.

BARE_NOMINALS = (
    ("bare_plural",), ("mass",),
    ("adjective", "bare_plural"), ("adjective", "mass"),
)
DETERMINED_NOMINALS = (("article", "noun"), ("article", "adjective", "noun"))
NOMINALS = BARE_NOMINALS + DETERMINED_NOMINALS

# Only subjects take a pronoun -- the object forms are not in the list. A bare
# singular count noun and a weekday read as English only after a preposition,
# "of mother" and "on tuesday", so they appear nowhere else.
SUBJECT_UNITS = NOMINALS + (("pronoun",),)
PREPOSITION_UNITS = tuple(("preposition",) + unit
                          for unit in NOMINALS + (("bare_noun",), ("weekday",)))


def _predicate_units():
    units = [("verb",), ("verb", "adverb"), ("adverb", "verb")]
    for obj in NOMINALS:
        units.append(("verb",) + obj)
        units.append(("verb",) + obj + ("adverb",))
    for complement in (("adjective",), ("adverb", "adjective")) + NOMINALS:
        units.append(("copula",) + complement)
    return tuple(dict.fromkeys(units))


PREDICATE_UNITS = _predicate_units()

# A second clause either carries the first subject forward or names a new one:
# "and fades in college" against "if you never lost hope".
CLAUSE_UNITS = tuple(dict.fromkeys(
    tuple(("conjunction",) + predicate for predicate in PREDICATE_UNITS)
    + tuple(link + subject + predicate
            for link in (("conjunction",), ("subordinator",))
            for subject in SUBJECT_UNITS
            for predicate in PREDICATE_UNITS)))

TAIL_UNITS = PREPOSITION_UNITS + CLAUSE_UNITS
# An imperative drops the subject: "believe in the power of the signal".
HEAD_UNITS = (tuple(subject + predicate
                    for subject in SUBJECT_UNITS for predicate in PREDICATE_UNITS)
              + (("imperative",),)
              + tuple(("imperative",) + obj for obj in NOMINALS))

# Below six words there is nothing to plan: every arrangement of the length is
# either the one written here or a poorer one, so they are written out. They are
# also the reason the ceiling below starts at six -- a five-word phrase spends four
# chunks, one above the ceiling, and the alternatives at three all cost bits.
SHORTEST = {
    2: ("noun", "verb"),
    3: ("article", "noun", "verb"),
    4: ("article", "adjective", "noun", "verb"),
    5: ("article", "adjective", "noun", "verb", "adverb"),
}
MINIMUM = min(SHORTEST)
PLANNED = max(SHORTEST) + 1


def chunk_ceiling(length):
    """Chunks a planned phrase may spend: one per two words, and one more.

    Recall is what a phrase costs its reader and chunks are how that is counted,
    so the planner is held to what the length-to-template mapping it replaces
    already spent. Without the ceiling it buys bits with content words the reader
    has to carry, which is not a trade the reader agreed to.
    """
    return length // 2 + 1


# A length is asked to show one slot the richest arrangement would otherwise pass
# over. Left to itself the planner spends every word on the largest lists, and ten
# of the sixteen slots are unreachable from --words -- the fault this fixes. Each
# entry is measured: the best phrase of that length containing that slot is worth
# at least what the plain structure of that length was, so showing it is free.
SHOWS_SHORT = ("bare_noun", "bare_plural", "imperative")
SHOWS_LONG = ("mass", "pronoun", "conjunction", "copula", "subordinator")
LONG_ENOUGH = 17

# Two slots are in neither table, and in no phrase --words builds.
#
# "weekday" is priced out. Seven entries is 2.81 bits for a whole chunk, against
# 11.34 for any content slot, so it loses to every alternative at every length --
# by 4.8 bits even where it comes closest. Showing it would mean taking bits off a
# phrase to pay for it.
#
# "proper" cannot keep the promise. 852 of the 1296 entries are more than one word
# -- "Abbey Road Studios" is three -- so a slot holding one renders a phrase longer
# than the length that was asked for, and --words means exactly N words. The other
# slots draw single words and a phrase of N slots is N words.
#
# Both stay reachable through the named shapes and the default draw, which promise
# bits rather than a length, and are where a compound proper noun and a phrase
# ending "on tuesday" belong.


def shown_slot(length):
    if length < PLANNED:
        return None
    if length < LONG_ENOUGH:
        return SHOWS_SHORT[(length - PLANNED) % len(SHOWS_SHORT)]
    return SHOWS_LONG[(length - LONG_ENOUGH) % len(SHOWS_LONG)]


@lru_cache(maxsize=None)
def _measured(units, initial=False):
    """Each unit with the three numbers the planner needs, computed once."""
    pools = build_pools()
    measured = []
    for unit in units:
        sizes = []
        for index, slot in enumerate(unit):
            size = len(pools[slot])
            if initial and index == 0 and slot in CASED:
                # The sentence capital hides a drawn one, so the pool halves.
                size //= 2
            sizes.append(size)
        measured.append((unit, len(unit), chunks(unit), entropy.bits_for(sizes)))
    return tuple(measured)


@lru_cache(maxsize=None)
def _best_tail(words, budget, wanted, shown):
    """The richest tail of exactly `words` words inside `budget` chunks.

    `wanted` is the slot this length has to show; `shown` records whether the head
    already showed it. A tail that ends without it is no answer at all, which is
    what makes the requirement binding rather than a preference.
    """
    if not words:
        return (0.0, ()) if shown else None
    best = None
    for unit, size, spent, worth in _measured(TAIL_UNITS):
        if size > words or spent > budget:
            continue
        rest = _best_tail(words - size, budget - spent, wanted,
                          shown or wanted in unit)
        if rest is None:
            continue
        if best is None or worth + rest[0] > best[0]:
            best = (worth + rest[0], unit + rest[1])
    return best


def structure_of_length(length):
    """The richest sentence of exactly this many words.

    Richest by the pools, not by the wording: every arrangement of the length is
    measured and the one carrying the most bits wins, subject to the chunk ceiling
    and to the slot the length is asked to show. Measured against the mixed-case
    pools whichever way the phrase is finally drawn, so that a length names one
    structure and --lowercase changes what the words cost, never which shape holds
    them.
    """
    if length < MINIMUM:
        raise ValueError(f"a phrase needs at least {MINIMUM} words")
    if length in SHORTEST:
        return SHORTEST[length]
    wanted = shown_slot(length)
    budget = chunk_ceiling(length)
    best = None
    for unit, size, spent, worth in _measured(HEAD_UNITS, initial=True):
        if size > length or spent > budget:
            continue
        rest = _best_tail(length - size, budget - spent, wanted, wanted in unit)
        if rest is None:
            continue
        if best is None or worth + rest[0] > best[0]:
            best = (worth + rest[0], unit + rest[1])
    if best is None:
        raise ValueError(f"no sensible sentence of {length} words")
    return best[1]


# Shapes drawn from phrases people actually remember. Each mirrors a baseline.
# The phrases these shapes were taken from. Each shape is the grammar of one
# phrase a person found memorable; the wording is kept so the measurements can be
# read against the thing they measure rather than against a name.
BASELINES = {
    "signal": "believe in the power of the signal of the noise",
    "aunt": "your aunt planted silver maples in a corner of her garden on tuesday",
    "vessels": "vessels of fortune are soft-spoken and polite",
    "fiscal": "fiscal responsibility begins at youth and fades in college and returns in adulthood",
    "petty": "petty still is the watchful eye of mother",
    "camels": "crafty quiet camels kick carbon quickly",
    "answer": "the answer key is the answer is the key",
    "hope": "is a lost hope ever a lost hope if you never lost hope",
    "cayman": "we are vacationing in grand cayman",
    "smoky": "the great smoky mountains don't smell like marshmallows",
}

SHAPES = {
    "signal": ("imperative", "preposition", "article", "noun", "preposition", "article", "noun",
               "preposition", "article", "noun"),
    "aunt": ("article", "noun", "verb", "adjective", "bare_plural", "preposition", "article", "noun",
             "preposition", "article", "noun", "preposition", "weekday"),
    "vessels": ("bare_plural", "preposition", "mass", "copula", "adjective", "conjunction", "adjective"),
    "fiscal": ("adjective", "mass", "verb", "preposition", "mass", "conjunction", "verb", "preposition",
               "mass", "conjunction", "verb", "preposition", "mass"),
    "petty": ("adjective", "adverb", "copula", "article", "adjective", "noun", "preposition", "bare_noun"),
    "camels": ("adjective", "adjective", "bare_plural", "verb", "mass", "adverb"),
    "answer": ("article", "noun", "noun", "copula", "article", "=1", "copula", "article", "=2"),
    "hope": ("copula", "article", "adjective", "noun", "adverb", "article", "=2", "=3",
             "subordinator", "pronoun", "adverb", "verb", "=3"),
    "cayman": ("pronoun", "verb", "preposition", "proper"),
    "smoky": ("proper", "verb", "preposition", "mass"),
}

CHUNKED = ("noun", "verb", "adjective", "adverb", "mass", "weekday", "bare_noun", "bare_plural",
           "imperative", "proper")

# Content slots carry both cases. A list of 1296 lowercase words plus its 1296
# capitalised counterparts is 2592 entries: exactly +1 bit, and still dice-clean —
# 6**5 is 7776, which is three times 2592, so five dice map on with no reroll.
#
# The capital is drawn, not decided. A phrase reading "our Galleries" holds a bit
# precisely because the reader could not have predicted the capital, which is also
# why it is lost outright to a system that normalises text before comparing. Use
# --lowercase against such a system: the bits were never there to lose.
#
# PROPER_SLOTS are excluded. Their natural form is already capitalised and stored
# that way, so a lowercase variant would be the odd one rather than the marked one.
CASED = ("noun", "verb", "adjective", "adverb", "mass", "bare_noun", "bare_plural",
         "imperative")

# --- Clause structure -------------------------------------------------------
#
# A verb agrees with the subject of its clause, and the subject is that clause's
# FIRST nominal, not the most recent one. Three sets decide it, and a new slot has
# to be entered in the right ones or agreement goes wrong without failing anything.
#
#   NOMINAL         can be a subject: it takes the role when the role is open
#   CLOSES_SUBJECT  closes the role: whatever follows is inside a phrase, or an
#                   object, or a subject already named
#   OPENS_CLAUSE    reopens the role: the next nominal may be a new subject, and if
#                   none arrives before the verb the old subject carries forward
#
# Worked example, "vessels of fortune are soft-spoken":
#
#   vessels   nominal, role open     subject = plural, role closes
#   of        closes the role        the role stays closed
#   fortune   nominal, role closed   does not become the subject
#   are       agrees with plural     read "is" until this rule was written
#
# And "fiscal responsibility begins at youth and fades in college": "and" reopens
# the role, no nominal arrives before "fades", so the old subject carries forward.
NOMINAL = ("noun", "bare_plural", "proper", "mass", "weekday", "bare_noun")
CLOSES_SUBJECT = ("preposition", "verb", "imperative", "pronoun")
OPENS_CLAUSE = ("conjunction", "subordinator")

# Recall is bounded at roughly seven chunks. A shape is judged by what it carries
# once it has spent that budget, so each one records the phrase it grows by.
RECALL_BUDGET = 7

GROWTH = {
    "signal": ("preposition", "article", "noun"),
    "aunt": ("preposition", "article", "noun"),
    "vessels": ("conjunction", "adjective"),
    "fiscal": ("conjunction", "verb", "preposition", "mass"),
    "petty": ("preposition", "article", "adjective", "bare_noun"),
    "camels": ("adjective",),
    "answer": ("copula", "article", "=1"),
    "hope": ("conjunction", "adverb", "verb", "=3"),
    "cayman": ("conjunction", "pronoun", "verb", "proper"),
    "smoky": ("conjunction", "verb", "preposition", "mass"),
}


def upper_first(word):
    return word[:1].upper() + word[1:]


def lower_first(word):
    return word[:1].lower() + word[1:]


def is_capitalized(word):
    return word[:1].isupper()


def both_cases(words):
    """A list and its capitalised counterparts, paired by construction.

    Every entry gets its counterpart in the same pass, so a word can never enter
    the pool unpaired and the doubling is always exactly one bit.
    """
    return tuple(sorted(set(words) | {upper_first(word) for word in words}))


def initial_pool(slot, pool):
    """The pool a sentence-initial slot draws from.

    The first word of a phrase is capitalised because it starts a sentence, so a
    drawn capital would be invisible there — the reader cannot tell whether the
    dice chose it. A cased slot in first position therefore draws one case only,
    and the bit is given up openly rather than reported and not delivered.

    Every structure the CLI builds starts with a determiner, which is not a cased
    slot, so in practice the sentence capital costs nothing.
    """
    if slot not in CASED:
        return pool
    return tuple(sorted({lower_first(word) for word in pool}))


def repeats(slot):
    return slot.startswith(REPEAT)


def chunks(structure):
    return sum(1 for slot in structure if slot in CHUNKED)


def grow(name, budget=RECALL_BUDGET):
    """Repeat a shape's growth phrase until the next one would overrun the budget."""
    structure = list(SHAPES[name])
    unit = GROWTH[name]
    if not chunks(unit):
        return tuple(structure)
    while chunks(structure) + chunks(unit) <= budget:
        structure.extend(unit)
    return tuple(structure)


def marginal_bits(name, pools):
    """Bits each chunk of a shape's growth phrase buys, or None if it buys no chunk."""
    unit = GROWTH[name]
    spent = chunks(unit)
    return structure_bits(unit, pools) / spent if spent else None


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


def build_pools(mixed_case=True):
    pools = {
        "adjective": tuple(sorted(set(adjective))),
        "adverb": tuple(sorted(set(adverb))),
        "article": determiners(),
        "conjunction": tuple(sorted(set(conjunction))),
        "copula": tuple(sorted(set(copula))),
        "mass": tuple(sorted(set(mass))),
        "noun": tuple(sorted(set(noun))),
        "preposition": tuple(sorted(set(preposition))),
        "pronoun": tuple(sorted(set(pronoun))),
        "proper": tuple(sorted(set(proper))),
        "subordinator": tuple(sorted(set(subordinator))),
        "verb": tuple(sorted(set(verb))),
        "weekday": tuple(sorted(set(weekday))),
    }
    if mixed_case:
        for slot in pools:
            if slot in CASED:
                pools[slot] = both_cases(pools[slot])
    for slot, source in SLOT_SOURCE.items():
        pools[slot] = pools[source]
    return pools


def pool_for(structure, index, pools):
    slot = structure[index]
    return initial_pool(slot, pools[slot]) if index == 0 else pools[slot]


def structure_bits(structure, pools):
    sizes = [len(pool_for(structure, index, pools))
             for index, slot in enumerate(structure) if not repeats(slot)]
    return entropy.bits_for(sizes)


def candidate_structures():
    """Every shape the generator may draw.

    The thirteen plain structures, plus each named shape grown to the recall
    budget. The shapes carry the slots the plain structures never use -- mass
    nouns, copulas, conjunctions, weekdays, subordinators, pronouns, repeat frames
    and compound proper nouns -- so without them those lists are unreachable from
    the command line and only a reporting tool can see them.
    """
    return tuple(dict.fromkeys(STRUCTURES + tuple(grow(name) for name in SHAPES)))


def eligible_structures(pools, target_bits):
    candidates = candidate_structures()
    matches = tuple(s for s in candidates if structure_bits(s, pools) >= target_bits)
    return matches or candidates


def choose_structure(stream, pools, target_bits):
    """Draw the structure from the same source as the words.

    It used to be derived from the date. The date is public, so the structure was
    public, so an attacker knew which slots were in play and searched only those.
    Drawn from the secret it costs the reader nothing -- a phrase is regenerated
    from the secret or read off the page, never recalled by its shape -- and the
    attacker has to cover every eligible structure instead of one.
    """
    return derive.choose(stream, eligible_structures(pools, target_bits))


def selection_bits(pools, target_bits):
    """What choosing the structure in secret is worth: log2 of the eligible count.

    Added to the slot bits it is exactly -log2 of the probability of the phrase:
    one structure in N, then one word per slot.
    """
    return entropy.bits_for([len(eligible_structures(pools, target_bits))])


def compose(structure, pools, stream):
    words = []
    for index, slot in enumerate(structure):
        if repeats(slot):
            words.append(words[int(slot[1:])])
        else:
            words.append(derive.choose(stream, pool_for(structure, index, pools)))
    return words


def conjugate(verb):
    if is_capitalized(verb):
        return upper_first(conjugate(lower_first(verb)))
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
    if is_capitalized(noun_word):
        return upper_first(pluralize(lower_first(noun_word)))
    if noun_word in IRREGULAR_PLURALS:
        return IRREGULAR_PLURALS[noun_word]
    if noun_word.endswith(PLURAL_SIBILANTS):
        return noun_word + "es"
    if noun_word.endswith("y") and len(noun_word) > 1 and noun_word[-2] not in "aeiou":
        return noun_word[:-1] + "ies"
    return noun_word + "s"


def inflect_copula(lemma, number):
    if number == FIRST:
        return FIRST_PERSON_COPULA.get(lemma, lemma)
    if lemma in COPULA_FORMS:
        return COPULA_FORMS[lemma][0 if number == SINGULAR else 1]
    return conjugate(lemma) if number == SINGULAR else lemma


def source_slot(structure, index):
    """Follow a repeat back to the slot that actually drew a word."""
    while repeats(structure[index]):
        index = int(structure[index][1:])
    return index


def render(structure, words):
    rendered = []
    number = SINGULAR
    subject = SINGULAR
    open_subject = True  # see "Clause structure" above
    for index, slot in enumerate(structure):
        if repeats(slot):
            index = source_slot(structure, index)
            slot = structure[index]
        word = words[index]
        if slot == "article":
            word, number = word
        elif slot == "noun":
            if number == PLURAL:
                word = pluralize(word)
        elif slot == "bare_plural":
            number = PLURAL
            word = pluralize(word)
        elif slot == "proper":
            word, number = word
        elif slot in ("mass", "weekday", "bare_noun"):
            number = SINGULAR
        elif slot == "pronoun":
            # Agreement reads the stored form; the capital is applied after it.
            subject = SINGULAR if word in THIRD_PERSON else (
                FIRST if word == FIRST_PERSON_PRONOUN else PLURAL)
            word = ALWAYS_CAPITAL.get(word, word)
        elif slot == "verb":
            word = word if subject != SINGULAR else conjugate(word)
        elif slot == "copula":
            word = inflect_copula(word, subject)
        rendered.append(word)

        # Clause bookkeeping, after the word is rendered so that a verb still reads
        # the subject its own clause established. See "Clause structure" above.
        if slot in NOMINAL and open_subject:
            subject = number
        if slot in OPENS_CLAUSE:
            open_subject = True
        elif slot in NOMINAL or slot in CLOSES_SUBJECT:
            open_subject = False
    for index, word in enumerate(rendered[:-1]):
        if word == "a" and rendered[index + 1][:1].lower() in "aeiou":
            rendered[index] = "an"
    if rendered:
        rendered[0] = upper_first(rendered[0])
    return " ".join(rendered)
