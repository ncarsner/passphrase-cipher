from datetime import datetime

value_map = {
    0: "zero",
    1: "one",
    2: "two",
    3: "three",
    4: "four",
    5: "five",
    6: "six",
    7: "seven",
    8: "eight",
    9: "nine",
    10: "ten",
    11: "eleven",
    12: "twelve",
    13: "thirteen",
    14: "fourteen",
    15: "fifteen",
    16: "sixteen",
    17: "seventeen",
    18: "eighteen",
    19: "nineteen",
    20: "twenty",
    30: "thirty",
    40: "forty",
    50: "fifty",
    60: "sixty",
    70: "seventy",
    80: "eighty",
    90: "ninety",
}

GRANULARITIES = ("day", "hour")


def spelled_out_value(value):
    if value in value_map:
        return value_map[value]
    if 20 < value < 100:
        tens, ones = divmod(value, 10)
        return f"{value_map[tens * 10]} {value_map[ones]}"
    raise ValueError(f"value out of range: {value}")


def get_hour(when=None):
    hour = (when or datetime.now()).hour
    if hour == 0:
        return 12
    if hour > 12:
        return hour % 12
    return hour


def join_date_parts(*args):
    return " ".join(map(str, args))


def date_key(when=None, granularity="day"):
    """The key for a moment, at the granularity asked for and no finer.

    The date used to be shifted a day either way by the hour -- hour % 3 chose
    today, tomorrow or yesterday -- which meant "day" granularity produced three
    keys a day, and a phrase regenerated an hour later was a different phrase.
    The shift carried no entropy, since the hour is as public as the date, and it
    served a mnemonic scheme that no longer exists. It is gone.
    """
    if granularity not in GRANULARITIES:
        raise ValueError(f"unknown granularity: {granularity}")
    moment = when or datetime.now()
    parts = [
        moment.strftime("%A").lower(),
        moment.strftime("%B").lower(),
        spelled_out_value(moment.day),
        spelled_out_value(int(moment.strftime("%y"))),
    ]
    if granularity == "hour":
        parts.append(spelled_out_value(get_hour(moment)))
        parts.append(moment.strftime("%p").lower())
    return join_date_parts(*parts)
