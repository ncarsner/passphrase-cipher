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

GRANULARITIES = ("week", "day", "hour")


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


def iso_week_parts(moment):
    """The ISO year and week of a moment, and the two-digit year to name it by.

    A week is the one cadence whose name cannot be read off the calendar date. Its
    days straddle two months most months of the year and two years once, so a key
    built from the month and the day of the month would change inside a week and
    repeat across years. ISO numbering settles it: a week belongs to the year holding
    its Thursday, so the last days of December can carry the next year's week one and
    the first days of January the previous year's week fifty-two or fifty-three.

    The year that comes back is therefore the ISO year, which is not always the year
    printed on the calendar, and that is the point -- the pair has to stay fixed for
    all seven days or the key is not a week key.

    Two digits of year is the horizon: a week key names a distinct week for ninety-nine
    years and repeats after a hundred. The day key lasts four times longer, because
    naming the weekday pins it to the Gregorian cycle and a weekday only returns to the
    same date every four hundred years. A week key has no weekday to name -- naming one
    would move it inside the week -- so it runs out sooner, and that is the price.
    """
    year, week, _ = moment.isocalendar()
    return week, year % 100


def join_date_parts(*args):
    return " ".join(map(str, args))


def date_key(when=None, granularity="day"):
    """The key for a moment, at the granularity asked for and no finer.

    The cadence is the flag and nothing else. A week key names its week, a day key
    its day, an hour key its hour, and no key moves for anything finer than the one
    it was asked for.

    That is a rule this learned the hard way. The date used to be shifted a day
    either way by the hour -- hour % 3 chose today, tomorrow or yesterday -- so
    "day" produced three keys a day, and a phrase regenerated an hour later was a
    different phrase. The shift carried no entropy, since the hour is as public as
    the date, and it served a mnemonic scheme that no longer exists. It is gone, and
    the cadence a caller gets is the one they can read in the flag they passed.
    """
    if granularity not in GRANULARITIES:
        raise ValueError(f"unknown granularity: {granularity}")
    moment = when or datetime.now()
    if granularity == "week":
        # A week names nothing below itself: no weekday, no month, no day of the
        # month. Any of those would move the key inside the week it is naming.
        week, year = iso_week_parts(moment)
        return join_date_parts("week", spelled_out_value(week), spelled_out_value(year))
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
