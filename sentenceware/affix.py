"""A short random affix, for systems that demand character classes a phrase has none of.

A generated phrase is words and spaces. It carries no digit and no symbol, so a
standard composition policy rejects it however strong it is -- `--words 13` is 111.9
bits and still fails a rule written for eight-character passwords. This bolts on the
missing classes without pretending they are what makes the phrase strong.
"""

import string

from . import derive, entropy

# Every ASCII punctuation mark except the ones that make a password hard to carry
# around: the three quotes and the backslash, which have to be escaped almost
# everywhere a password gets pasted; the redirection pair and the shell separators;
# and the path separator and comma, which split fields in the formats passwords end
# up stored in.
#
# 22 symbols rather than the 33 in entropy.CHARACTER_CLASSES. That 33 is printable
# ASCII less the 62 alphanumerics, so it counts the space -- which no password field
# will take -- and the real ceiling is 32. Dropping ten more costs 0.54 bits and buys
# an affix that survives being pasted somewhere.
UNSAFE = "'\"`\\<>|;/,"
SYMBOLS = "".join(mark for mark in string.punctuation if mark not in UNSAFE)

# One draw from each, appended in this order. Fixed rather than shuffled: randomizing
# the order of three characters is worth log2(6) = 2.58 bits and costs the reader a
# second thing to remember about a string that is already pure noise to them.
ALPHABETS = (("uppercase", string.ascii_uppercase), ("digit", string.digits),
             ("symbol", SYMBOLS))


def bits():
    """What the affix is worth: one independent draw per class, so the sizes multiply."""
    return entropy.bits_for([len(characters) for _, characters in ALPHABETS])


def draw(stream):
    """Drawn from the same stream as the words, so derived mode reproduces it."""
    return "".join(derive.choose(stream, characters) for _, characters in ALPHABETS)


def attach(phrase, affix):
    """Appended with no separator.

    A space would make the affix a fourteenth word, and `--words N` promises N. Run
    together with the last word it is three characters on the end of a string the
    reader already reads as one thing.
    """
    return phrase + affix
