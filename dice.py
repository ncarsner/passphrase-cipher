FACES = 6
SEPARATORS = " \t-,."


def dice_needed(size):
    count = 1
    while FACES ** count < size:
        count += 1
    return count


def parse_roll(text, count):
    digits = [c for c in text.strip() if c not in SEPARATORS]
    if len(digits) != count:
        raise ValueError(f"expected {count} digits, got {len(digits)}")
    for digit in digits:
        if digit not in "123456":
            raise ValueError(f"{digit!r} is not a die face")
    return [int(digit) for digit in digits]


def roll_to_index(roll):
    index = 0
    for digit in roll:
        index = index * FACES + (digit - 1)
    return index


def index_to_roll(index, count):
    digits = []
    for _ in range(count):
        index, remainder = divmod(index, FACES)
        digits.append(remainder + 1)
    return list(reversed(digits))


def accepted_outcomes(size):
    span = FACES ** dice_needed(size)
    return span - span % size


def word_index(roll, size):
    outcome = roll_to_index(roll)
    if outcome >= accepted_outcomes(size):
        return None
    return outcome % size


def reach(size):
    count = dice_needed(size)
    span = FACES ** count
    return count, span, accepted_outcomes(size)
