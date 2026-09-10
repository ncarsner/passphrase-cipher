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
    return sum(log2(size) for size in sizes if size > 1)


def strength(bits):
    for floor, label in BANDS:
        if bits >= floor:
            return label
    return BANDS[-1][1]


def guesses_at(bits, rate):
    return 2 ** (bits - 1) / rate
