from datetime import datetime, timedelta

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


def get_offset(when=None):
    hour = (when or datetime.now()).hour
    remainder = hour % 3
    if remainder == 0:
        return 0
    if remainder == 1:
        return 1
    return -1


def get_offset_date(when=None):
    when = when or datetime.now()
    return when + timedelta(days=get_offset(when))


def join_date_parts(*args):
    return " ".join(map(str, args))


def date_key(when=None, granularity="day"):
    if granularity not in GRANULARITIES:
        raise ValueError(f"unknown granularity: {granularity}")
    moment = get_offset_date(when)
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
