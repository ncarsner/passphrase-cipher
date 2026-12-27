from math import log2

BANDS = (
    (128, "excessive"),
    (100, "very strong"),
    (77, "strong"),
    (60, "adequate"),
    (40, "weak"),
    (0, "trivial"),
)


def bits_for(sizes):
    """The surprise of one uniform, independent draw from each list, in bits.

    A draw from a list of N has probability 1/N and a surprise of -log2(1/N), which
    is log2(N). Independent probabilities multiply, so the surprises add. A draw that
    is not uniform, or that depends on another, is not priced correctly here.

    A list of one is a slot with no choice to make: probability 1, surprise zero.
    """
    return sum(log2(size) for size in sizes if size > 1)


def strength(bits):
    for floor, label in BANDS:
        if bits >= floor:
            return label
    return BANDS[-1][1]


def guesses_at(bits, rate):
    """Seconds an attacker needs on average: half the space at that rate.

    The expected time to find a secret, and the figure the CLI prints. `outlasts` is
    the time to be certain of finding it, over the whole space, and is twice this.
    """
    return 2 ** (bits - 1) / rate


SPANS = (
    (60 * 60 * 24 * 365.25, "years"),
    (60 * 60 * 24, "days"),
    (60 * 60, "hours"),
    (60, "minutes"),
    (1, "seconds"),
)


def describe(seconds):
    for size, name in SPANS:
        if seconds >= size:
            count = seconds / size
            if name == "years" and count >= 1e12:
                return "over a trillion years"
            return f"{count:,.1f} {name}" if count < 10 else f"{count:,.0f} {name}"
    return "under a second"


# Printable ASCII, 0x20 through 0x7E. The comparison every password policy is
# written against, so the shapes here are measured against it directly.
PRINTABLE = 95
CHARACTER_CLASSES = {"lowercase": 26, "uppercase": 26, "digits": 10, "symbols": 33}


def password_bits(length, alphabet=PRINTABLE):
    """Entropy of a password drawn uniformly at random. The ceiling, not the norm."""
    return bits_for([alphabet] * length)


def composition_bits(length, classes=None):
    """Entropy once a policy demands at least one character from every class.

    Forcing a class removes strings from the space, so this is always below
    `password_bits`. Counted by inclusion-exclusion over the excluded classes.

    Still a surprise: every permitted password is equally likely, so it is log2 of
    how many there are. `bits_for` cannot supply it, because a required class makes
    the characters depend on one another.
    """
    classes = CHARACTER_CLASSES if classes is None else classes
    names = tuple(classes)
    total = 0
    for dropped in range(len(names) + 1):
        for excluded in _combinations(names, dropped):
            remaining = sum(classes.values()) - sum(classes[name] for name in excluded)
            total += (-1) ** dropped * remaining ** length
    return log2(total) if total > 0 else 0.0


def _combinations(items, size):
    if size == 0:
        yield ()
        return
    for index in range(len(items)):
        for rest in _combinations(items[index + 1:], size - 1):
            yield (items[index],) + rest


def window_bits(days, rate):
    """Bits an attacker can exhaust inside a rotation window at a given rate."""
    return log2(days * 60 * 60 * 24 * rate)


def survives(bits, days, rate):
    """Whether a secret outlasts the policy that rotates it."""
    return bits > window_bits(days, rate)


def outlasts(bits, rate):
    """Seconds of guessing a secret withstands: the whole space at that rate.

    The inverse of `window_bits`, and the only non-arbitrary rotation window for
    a given secret — every shorter window leaves the attacker short, every longer
    one is time the attacker did not need. `guesses_at` is the average instead, over
    half the space.
    """
    return 2 ** bits / rate
