
from functools import lru_cache

from ._adjectives import adjective
from ._adverbs import adverb
from ._articles import article
from ._conjunctions import conjunction
from ._copulas import copula
from ._days import day
from ._mass import mass
from ._nouns import noun
from ._prepositions import preposition
from ._pronouns import pronoun
from ._propers import proper
from ._subordinators import subordinator
from ._verbs import verb

from . import derive, entropy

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

# A participle is a spelling of a verb already drawn, so it is worth nothing and costs
# nothing -- the same kind of rule as "a"/"an". Two are needed: the past participle for
# the perfect ("has faded") and the present participle for the progressive ("are
# vacationing"). The past participle is the one English keeps a table for.
IRREGULAR_PARTICIPLES = {
    "arise": "arisen", "bear": "borne", "beat": "beaten", "become": "become",
    "begin": "begun", "behold": "beheld", "bend": "bent", "bet": "bet", "bid": "bid",
    "bind": "bound", "bite": "bitten", "bleed": "bled", "blow": "blown",
    "break": "broken", "breed": "bred", "bring": "brought", "broadcast": "broadcast",
    "build": "built", "catch": "caught", "choose": "chosen", "cling": "clung",
    "come": "come", "creep": "crept", "crossbreed": "crossbred", "cut": "cut",
    "deal": "dealt", "do": "done", "draw": "drawn", "drink": "drunk", "drive": "driven",
    "eat": "eaten", "feed": "fed", "feel": "felt", "fight": "fought", "find": "found",
    "fly": "flown", "forecast": "forecast", "forget": "forgotten",
    "forgive": "forgiven", "freeze": "frozen", "get": "gotten", "give": "given",
    "go": "gone", "grow": "grown", "hang": "hung", "have": "had", "hear": "heard",
    "hide": "hidden", "hold": "held", "keep": "kept", "kneel": "knelt", "know": "known",
    "lay": "laid", "lead": "led", "leave": "left", "let": "let", "lie": "lain",
    "light": "lit", "lose": "lost", "make": "made", "meet": "met",
    "outgrow": "outgrown", "outshine": "outshone", "pay": "paid", "prove": "proven",
    "put": "put", "read": "read", "rebuild": "rebuilt", "rethink": "rethought",
    "rewind": "rewound", "ride": "ridden", "run": "run", "see": "seen", "seek": "sought",
    "sell": "sold", "shake": "shaken", "shed": "shed", "show": "shown",
    "shrink": "shrunk", "sing": "sung", "sit": "sat", "sow": "sown", "speak": "spoken",
    "spend": "spent", "spin": "spun", "split": "split", "spread": "spread",
    "stick": "stuck", "strike": "struck", "swell": "swollen", "swim": "swum",
    "take": "taken", "teach": "taught", "tear": "torn", "tell": "told",
    "think": "thought", "throw": "thrown", "tread": "trodden",
    "understand": "understood", "weave": "woven", "weep": "wept", "win": "won",
    "withdraw": "withdrawn", "write": "written",
}

VOWELS = "aeiou"
# "y" spells a vowel in the middle of a word, and only in the middle does it matter
# here: it is what keeps "kayak" from doubling its k the way "trek" doubles its.
VOWELS_WITH_Y = VOWELS + "y"

# The last consonant doubles before -ed and -ing when the syllable carrying it is
# stressed, and nothing in the spelling of an English word records where the stress
# falls. A one-syllable verb is stressed on its only syllable, so those are read off
# the shape of the word; the longer ones that take the stress at the end are listed,
# and this is all of them in the verb list.
FINAL_STRESS = ("admit", "allot", "begin", "commit", "corral", "debug", "defer",
                "deter", "emit", "equip", "forget", "format", "occur", "permit",
                "prefer", "program", "propel", "refer", "regret", "submit")

# Nouns are stored in the singular and pluralized when rendered. Spelling rules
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

# The auxiliaries the constructions supply, none of them drawn, and the particle
# they carry. See verb_phrase.
PROGRESSIVE_AUXILIARY = "be"
PERFECT_AUXILIARY = "have"
DO_SUPPORT = "do"
NEGATIVE = "not"

THIRD_PERSON = ("he", "it", "she")
# "i" and "you" take the same verb form as a plural subject, except for the copula.
FIRST = "first"
FIRST_PERSON_PRONOUN = "i"

# English capitalizes the first-person singular pronoun wherever it lands, so the
# capital is applied when the word is rendered and the entry stays lowercase in
# the pool.
#
# Not stored capitalized, which is how PROPER_SLOTS handles the same kind of fixed
# capital, and for two reasons. Only one of the seven pronouns takes a capital, so
# sorting the pool would move "I" ahead of "he" and shift every index after it --
# and derive.choose indexes into that order, so every derived phrase drawing a
# pronoun would change. The day names avoided this because all of them were
# capitalized together and sorted the same either way. Storing it would also break
# the agreement lookup in render, which reads the entry by value: a stored "I"
# would miss FIRST_PERSON_COPULA, fall through to the plural branch, and print
# "I are".
ALWAYS_CAPITAL = {FIRST_PERSON_PRONOUN: "I"}

# Slots that draw from another list rather than one of their own. A bare noun
# phrase carries no determiner, which is how mass nouns, day names and bare
# plurals are used.
SLOT_SOURCE = {"bare_noun": "noun", "bare_plural": "noun", "imperative": "verb",
               "perfect": "verb", "progressive": "verb"}
BARE = ("mass", "day", "bare_noun", "bare_plural", "proper")

# BARE is a promise to the renderer, and a constraint on every structure. A
# determiner carries the number it forces and `render` pluralizes the noun after
# it, so a plural determiner in front of a bare slot asks for a plural the slot
# cannot give: "many carbon", or a "these" contradicting the number a compound
# proper noun already carries. No shape places one there today, which is the only
# reason the fault has never been seen. A test over every structure the generator
# can build holds the line, so a new shape that gets it wrong fails the build
# rather than quietly rendering nonsense.

# Slots whose entries are stored capitalized. They are proper nouns, so English
# fixes the capital and the dice never choose it -- which is also why they are
# excluded from CASED below: there is no unmarked lowercase form to pair them
# with, and a drawn capital is only worth a bit when it could have been absent.
PROPER_SLOTS = ("proper", "day")

# A slot written "=3" repeats whatever was rendered at position 3. It draws no
# word, so it carries no entropy and adds no chunk — the reader already holds
# that word. The connective slots around it are still rolled fresh.
REPEAT = "="

# A slot written "proper*2" draws only the proper nouns that render as two words.
# The list is one draw whatever the width -- "Abu Dhabi" is one name, not two -- but
# --words promises a count, and a phrase cannot be planned to a length without
# knowing how many words the name in it will take. Fixing the width makes that
# knowable, and gives up nothing that was there: the phrase still draws one proper
# noun, from the part of the list that fits the count it was asked for.
WIDTH = "*"

# Widths worth planning with, which is one of them. A name is worth what its part of
# the list is worth, and that part has to pay for every word it spends: 444 one-word
# names are 8.79 bits for one word, while the 655 two-word names are 9.36 bits for
# two, and a content word is 11.34 for one. So every wider name is a worse trade than
# the width below it at the same length, and the planner would never take one. The
# compound names stay reachable through the named shapes and the default draw, which
# promise bits rather than a count and can spend a word on "Abu Dhabi" freely.
#
# A day name is planned at one word for the same reason: "day*1" draws the weekdays and
# the five holidays that are a single word, and the named shapes draw from all of them.
PROPER_WIDTHS = (1,)

# A slot written "verb!" renders its verb phrase in the negative. Polarity is settled
# by the shape rather than drawn, so the attacker knows it the moment the shape is
# public and it is worth no bits -- and that is the point. A drawn polarity would be
# one bit at no chunk cost, but it would leave the reader unable to predict whether the
# phrase they are memorizing says a thing or its opposite, which is the one thing the
# shapes exist to protect.
NEGATION = "!"

# What a construction adds to the single word a slot draws. A perfect or a progressive
# brings its own auxiliary; negating adds "not", and adds "do" with it where there is
# no auxiliary to hang it on. Either way the slot is still one draw and one chunk.
AUXILIARY_WORDS = {"perfect": 1, "progressive": 1}
NEGATIVE_WORDS = {"copula": 1, "perfect": 1, "progressive": 1, "verb": 2, "imperative": 2}


def base_slot(slot):
    """The list a slot draws from, whatever width or polarity it was marked with."""
    return slot.split(WIDTH)[0].rstrip(NEGATION)


def negated(slot):
    """Whether a slot renders its verb phrase in the negative."""
    return slot.endswith(NEGATION)


def slot_width(slot):
    """How many words a slot renders as. One, unless it says otherwise."""
    _, marked, width = slot.partition(WIDTH)
    if marked:
        return int(width)
    base = base_slot(slot)
    return (1 + AUXILIARY_WORDS.get(base, 0)
            + (NEGATIVE_WORDS[base] if negated(slot) else 0))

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
) + tuple((f"proper{WIDTH}{width}",) for width in PROPER_WIDTHS)
DETERMINED_NOMINALS = (("article", "noun"), ("article", "adjective", "noun"))
NOMINALS = BARE_NOMINALS + DETERMINED_NOMINALS

# Only subjects take a pronoun -- the object forms are not in the list. A bare
# singular count noun and a day name read as English only after a preposition,
# "of mother" and "on tuesday", so they appear nowhere else.
SUBJECT_UNITS = NOMINALS + (("pronoun",),)
PREPOSITION_UNITS = tuple(("preposition",) + unit
                          for unit in NOMINALS + (("bare_noun",), (f"day{WIDTH}1",)))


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

    One length is allowed a chunk more, and it is the only one. See DAY_LENGTH.
    """
    return length // 2 + 1 + (1 if length == DAY_LENGTH else 0)


# A length is asked to show one slot the richest arrangement would otherwise pass
# over. Left to itself the planner spends every word on the largest lists, and ten
# of the sixteen slots are unreachable from --words -- the fault this fixes.
#
# Every entry is measured rather than chosen for symmetry: the best phrase of that
# length containing that slot is worth at least what the plain structure of the same
# length was, so showing it costs the phrase nothing. That is why the cheap slots sit
# at the long lengths. A copula or a conjunction is three bits where a content word
# is eleven, and only a long phrase has the slack to seat one and still come out
# ahead.
SHOWS = {
    6: "bare_noun", 7: "bare_plural", 8: "imperative", 9: "bare_noun",
    10: "bare_plural", 11: "imperative", 12: "bare_noun", 13: "bare_plural",
    14: "proper", 15: "imperative", 16: "proper", 17: "mass", 18: "pronoun",
    19: "conjunction", 20: "copula", 21: "subordinator", 22: "proper", 23: "mass",
    24: "day",
}

# The day name is the one slot that cannot pay its way. Twelve of them are one
# word, which is 3.58 bits, and it spends a whole chunk to carry them against 11.34 for any
# content slot, so at the ceiling every length is better off without one, by 7.8 bits.
# It would take 2592 one-word day names to break even, so a longer list is not a way
# out of the exception below. Given one chunk more than the ceiling it turns positive, because the freed
# word buys a content slot worth more than the day name gave up.
#
# So exactly one length spends that chunk, and it is the longest --words builds. The
# phrase still comes out ahead of what the old mapping built at that length, and
# every other length keeps the recall cost it always had. A day name belongs
# after a preposition, as in "on Tuesday", and at twenty-four words there is room
# for one.
DAY_LENGTH = max(SHOWS)

# Past the table the planner is left to itself. Nothing is unreachable up there that
# is not reachable below, so a requirement would only cost bits.
def shown_slot(length):
    return SHOWS.get(length)


@lru_cache(maxsize=None)
def _measured(units, initial=False):
    """Each unit with the three numbers the planner needs, computed once."""
    pools = build_pools()
    measured = []
    for unit in units:
        sizes = []
        for index, slot in enumerate(unit):
            size = len(drawn_from(slot, pools))
            if initial and index == 0 and base_slot(slot) in CASED:
                # The sentence capital hides a drawn one, so the pool halves.
                size //= 2
            sizes.append(size)
        measured.append((unit, sum(slot_width(slot) for slot in unit), chunks(unit),
                         entropy.bits_for(sizes), frozenset(base_slot(s) for s in unit)))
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
    for unit, size, spent, worth, shows in _measured(TAIL_UNITS):
        if size > words or spent > budget:
            continue
        rest = _best_tail(words - size, budget - spent, wanted,
                          shown or wanted in shows)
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
    for unit, size, spent, worth, shows in _measured(HEAD_UNITS, initial=True):
        if size > length or spent > budget:
            continue
        rest = _best_tail(length - size, budget - spent, wanted,
                          wanted is None or wanted in shows)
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
    "fiscal": "fiscal responsibility begins at youth is lost in college and returns in adulthood",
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
             "preposition", "article", "noun", "preposition", "day"),
    "vessels": ("bare_plural", "preposition", "mass", "copula", "adjective", "conjunction", "adjective"),
    "fiscal": ("adjective", "mass", "verb", "preposition", "mass", "perfect", "preposition",
               "mass", "conjunction", "verb", "preposition", "mass"),
    "petty": ("adjective", "adverb", "copula", "article", "adjective", "noun", "preposition", "bare_noun"),
    "camels": ("adjective", "adjective", "bare_plural", "verb", "mass", "adverb"),
    "answer": ("article", "noun", "noun", "copula", "article", "=1", "copula", "article", "=2"),
    "hope": ("copula", "article", "adjective", "noun", "adverb", "article", "=2", "=3",
             "subordinator", "pronoun", "adverb", "verb", "=3"),
    "cayman": ("pronoun", "progressive", "preposition", "proper"),
    "smoky": ("proper", "verb!", "preposition", "mass"),
}

CHUNKED = ("noun", "verb", "adjective", "adverb", "mass", "day", "bare_noun", "bare_plural",
           "imperative", "proper", "perfect", "progressive")

# Content slots carry both cases. A list of 1296 lowercase words plus its 1296
# capitalized counterparts is 2592 entries: exactly +1 bit, and still dice-clean —
# 6**5 is 7776, which is three times 2592, so five dice map on with no reroll.
#
# The capital is drawn, not decided. A phrase reading "our Galleries" holds a bit
# precisely because the reader could not have predicted the capital, which is also
# why it is lost outright to a system that normalizes text before comparing. Use
# --lowercase against such a system: the bits were never there to lose.
#
# PROPER_SLOTS are excluded. Their natural form is already capitalized and stored
# that way, so a lowercase variant would be the odd one rather than the marked one.
CASED = ("noun", "verb", "adjective", "adverb", "mass", "bare_noun", "bare_plural",
         "imperative", "perfect", "progressive")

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
# And "fiscal responsibility begins at youth has faded in college and returns in
# adulthood", which carries one subject across three clauses by both routes. The "and"
# reopens the role and no nominal arrives before "returns", so the old subject carries
# forward. The clause before it has no "and" to reopen anything, so the role simply
# stays closed: "college" cannot take it and "has" still reads "responsibility".
NOMINAL = ("noun", "bare_plural", "proper", "mass", "day", "bare_noun")
# Slots that render a verb phrase, and so read the subject rather than just the word.
VERBAL = ("verb", "imperative", "copula", "perfect", "progressive")
CLOSES_SUBJECT = ("preposition", "verb", "imperative", "pronoun", "perfect", "progressive")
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
    "cayman": ("conjunction", "pronoun", "progressive", "proper"),
    "smoky": ("conjunction", "verb!", "preposition", "mass"),
}


def upper_first(word):
    return word[:1].upper() + word[1:]


def lower_first(word):
    return word[:1].lower() + word[1:]


def is_capitalized(word):
    return word[:1].isupper()


def both_cases(words):
    """A list and its capitalized counterparts, paired by construction.

    Every entry gets its counterpart in the same pass, so a word can never enter
    the pool unpaired and the doubling is always exactly one bit.
    """
    return tuple(sorted(set(words) | {upper_first(word) for word in words}))


def initial_pool(slot, pool):
    """The pool a sentence-initial slot draws from.

    The first word of a phrase is capitalized because it starts a sentence, so a
    drawn capital would be invisible there — the reader cannot tell whether the
    dice chose it. A cased slot in first position therefore draws one case only,
    and the bit is given up openly rather than reported and not delivered.

    The plain structures start with a determiner, which is not a cased slot, so they
    give up nothing. A named shape or a planned length that leads with a content word
    does give up the bit, and `structure_bits` prices it that way.
    """
    if base_slot(slot) not in CASED:
        return pool
    return tuple(sorted({lower_first(word) for word in pool}))


def repeats(slot):
    return slot.startswith(REPEAT)


@lru_cache(maxsize=None)
def _of_width(pool, width):
    """The entries of a pool that render as exactly `width` words.

    Only the proper nouns and the day names are ever asked: every other list holds
    single words. A proper noun is a (name, number) pair, so the name is what gets
    counted.
    """
    return tuple(entry for entry in pool
                 if len((entry if isinstance(entry, str) else entry[0]).split()) == width)


def drawn_from(slot, pools):
    """The list a slot draws from, narrowed to its width when it names one."""
    pool = pools[base_slot(slot)]
    return _of_width(pool, slot_width(slot)) if WIDTH in slot else pool


def chunks(structure):
    return sum(1 for slot in structure if base_slot(slot) in CHUNKED)


def word_count(structure):
    """Words a structure renders as, which is its length only if every slot is one."""
    return sum(slot_width(slot) for slot in structure)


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
        "day": tuple(sorted(set(day))),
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
    pool = drawn_from(slot, pools)
    return initial_pool(slot, pool) if index == 0 else pool


def structure_bits(structure, pools):
    sizes = [len(pool_for(structure, index, pools))
             for index, slot in enumerate(structure) if not repeats(slot)]
    return entropy.bits_for(sizes)


def candidate_structures():
    """Every shape the generator may draw.

    The thirteen plain structures, plus each named shape grown to the recall
    budget. The shapes carry the slots the plain structures never use -- mass
    nouns, copulas, conjunctions, day names, subordinators, pronouns, repeat frames
    and compound proper nouns -- so without them those lists are unreachable from
    the command line and only a reporting tool can see them.
    """
    return tuple(dict.fromkeys(STRUCTURES + tuple(grow(name) for name in SHAPES)))


def eligible_structures(pools, target_bits):
    """The structures worth the target, or an error: never a weaker one in silence."""
    candidates = candidate_structures()
    matches = tuple(s for s in candidates if structure_bits(s, pools) >= target_bits)
    if not matches:
        strongest = max(structure_bits(s, pools) for s in candidates)
        raise ValueError(f"no sentence shape reaches {target_bits:g} bits; "
                         f"the strongest gives {strongest:.1f}")
    return matches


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

    Added to the slot bits it is exactly -log2 of the probability of the draws: one
    structure in N, then one word per slot. See `entropy.bits_for`.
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
    if head.endswith("y") and len(head) > 1 and head[-2] not in VOWELS:
        return head[:-1] + "ies"
    return head + "s"


def syllables(stem):
    """Vowel groups, which is as close to syllables as the doubling rule needs."""
    return sum(1 for index, letter in enumerate(stem)
               if letter in VOWELS_WITH_Y
               and (index == 0 or stem[index - 1] not in VOWELS_WITH_Y))


def doubles_final_consonant(stem):
    """Whether -ed and -ing double the last letter: "trip" to "tripped", "tripping"."""
    if len(stem) < 3 or stem[-1] in VOWELS + "wxy" or stem[-2] not in VOWELS:
        return False
    # "qu" is a consonant cluster English spells with a vowel letter, so the tail of
    # "equip" is the same shape as "trip" and doubles the same way.
    if stem[-3] in VOWELS_WITH_Y and stem[-4:-2] != "qu":
        return False
    return stem in FINAL_STRESS or syllables(stem) == 1


def past_participle(verb_word):
    """The form the perfect takes: "fade" to "faded", "lose" to "lost"."""
    if is_capitalized(verb_word):
        return upper_first(past_participle(lower_first(verb_word)))
    head, separator, tail = verb_word.partition(" ")
    if separator:
        return f"{past_participle(head)}{separator}{tail}"
    if head in IRREGULAR_PARTICIPLES:
        return IRREGULAR_PARTICIPLES[head]
    if head.endswith("c"):
        # The c keeps its hard sound only if a k is written in: "mimicked".
        return head + "ked"
    if head.endswith("e"):
        return head + "d"
    if head.endswith("y") and len(head) > 1 and head[-2] not in VOWELS:
        return head[:-1] + "ied"
    if doubles_final_consonant(head):
        return head + head[-1] + "ed"
    return head + "ed"


def present_participle(verb_word):
    """The form the progressive takes: "vacation" to "vacationing".

    No table: the irregular past participles are irregular in their stem, and -ing
    leaves the stem alone. What is left is spelling, and the same three rules the past
    participle uses -- the doubled consonant, the c that needs a k, the dropped e --
    with one more for the i that cannot stand before another i.
    """
    if is_capitalized(verb_word):
        return upper_first(present_participle(lower_first(verb_word)))
    head, separator, tail = verb_word.partition(" ")
    if separator:
        return f"{present_participle(head)}{separator}{tail}"
    if head.endswith("ie"):
        return head[:-2] + "ying"
    if head.endswith("c"):
        return head + "king"
    if head.endswith("e") and not head.endswith("ee"):
        return head[:-1] + "ing"
    if doubles_final_consonant(head):
        return head + head[-1] + "ing"
    return head + "ing"


def pluralize(noun_word):
    if is_capitalized(noun_word):
        return upper_first(pluralize(lower_first(noun_word)))
    if noun_word in IRREGULAR_PLURALS:
        return IRREGULAR_PLURALS[noun_word]
    if noun_word.endswith(PLURAL_SIBILANTS):
        return noun_word + "es"
    if noun_word.endswith("y") and len(noun_word) > 1 and noun_word[-2] not in VOWELS:
        return noun_word[:-1] + "ies"
    return noun_word + "s"


def pronoun_number(word):
    """The number a pronoun gives its verb, read off the stored lowercase form."""
    if word == FIRST_PERSON_PRONOUN:
        return FIRST
    return SINGULAR if word in THIRD_PERSON else PLURAL


def inflect_finite(lemma, number):
    """The finite form of a lemma for its subject.

    One rule for every word that can head a verb phrase: a drawn copula, and the "be",
    "have" and "do" the constructions below supply. They agree the same way, and only
    "be" is suppletive, which the table already holds.
    """
    if number == FIRST:
        return FIRST_PERSON_COPULA.get(lemma, lemma)
    if lemma in COPULA_FORMS:
        return COPULA_FORMS[lemma][0 if number == SINGULAR else 1]
    return conjugate(lemma) if number == SINGULAR else lemma


def verb_phrase(slot, word, number, negative):
    """A verbal slot rendered whole: auxiliary, negative and main verb.

    The auxiliary is fixed by the construction rather than drawn. Only "be" forms a
    progressive and only "have" a perfect, so drawing one from the copula list would
    give "we seem vacationing"; each costs a word and is worth no bits, which is the
    bargain the "a"/"an" rule strikes too.

    The negative goes after the first auxiliary, which is where English puts it. A
    copula is its own and the other two constructions bring one, so "not" simply
    follows. A bare finite verb has none, so "do" is supplied and takes the agreement
    the main verb then gives up: "does not smell", never "does not smells". An
    imperative agrees with nothing and borrows the bare "do".
    """
    if slot == "copula":
        auxiliary, main = inflect_finite(word, number), ""
    elif slot == "progressive":
        auxiliary, main = inflect_finite(PROGRESSIVE_AUXILIARY, number), present_participle(word)
    elif slot == "perfect":
        auxiliary, main = inflect_finite(PERFECT_AUXILIARY, number), past_participle(word)
    elif slot == "imperative":
        auxiliary, main = (DO_SUPPORT if negative else ""), word
    elif negative:
        # A bare finite verb, which has no auxiliary of its own to negate.
        auxiliary, main = inflect_finite(DO_SUPPORT, number), word
    else:
        auxiliary, main = "", (conjugate(word) if number == SINGULAR else word)
    parts = (auxiliary, NEGATIVE, main) if negative else (auxiliary, main)
    return " ".join(part for part in parts if part)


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
        # A width is a promise about the draw, not about the grammar, so everything
        # below reads the list the slot draws from rather than how it was spelled.
        # Polarity is the exception: it is grammar, and the shape is where it is set.
        negative = negated(slot)
        slot = base_slot(slot)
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
        elif slot in ("mass", "day", "bare_noun"):
            number = SINGULAR
        elif slot == "pronoun":
            # Agreement reads the stored form; the capital is applied after it.
            subject = pronoun_number(word)
            word = ALWAYS_CAPITAL.get(word, word)
        elif slot in VERBAL:
            word = verb_phrase(slot, word, subject, negative)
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
