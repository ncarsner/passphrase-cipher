# Day names: 36 entries, so two dice with no reroll.
#
#   the seven weekdays
#   the eleven federal holidays
#   four of those again, under the name people more often say
#   fourteen more that most American readers would know by name
#
# The list leans on the calendar kept in the United States, on purpose. That costs a
# reader elsewhere some familiarity and costs the entropy claim nothing: 36 names are
# 36 names.
#
# No entry carries an apostrophe, because no list holds a mark a user has to type, so
# "New Year's Eve" is stored without one. A phrase typed with it still reads back; see
# verify.split_apostrophe.
#
# These are proper nouns, so they are stored in the form English writes them, and like
# the names in _propers.py they can run to several words and are still one draw. A name
# that takes a determiner carries it, as in "the Fourth of July". The capitals are part
# of the entry and carry no bits: they are fixed by the slot rather than drawn.
weekdays = ["Friday", "Monday", "Saturday", "Sunday", "Thursday", "Tuesday", "Wednesday"]

federal = [
    "Christmas Day", "Columbus Day", "Independence Day", "Juneteenth", "Labor Day", "Martin Luther King Day",
    "Memorial Day", "New Years Day", "Presidents Day", "Thanksgiving Day", "Veterans Day"
]

alternates = ["Christmas", "MLK Day", "Thanksgiving", "the Fourth of July"]

common = [
    "April Fools Day", "Black Friday", "Christmas Eve", "Easter", "Easter Sunday", "Fathers Day", "Good Friday",
    "Halloween", "Indigenous Peoples Day", "Mothers Day", "New Years Eve", "Saint Patricks Day", "St Patricks Day",
    "Valentines Day"
]

day = weekdays + federal + alternates + common
