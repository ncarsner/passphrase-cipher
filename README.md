# sentenceware
#### an experiment in generating access protocols rooted in time and oriented around language.

Passphrases are assembled from part-of-speech word lists by uniform, diceware-style
sampling. The shape of the sentence and the words in it are both drawn in secret; the
date decides only how often a derived phrase rotates.

## Usage

```
uvx sentenceware
```

`uvx` runs it without installing anything. To keep the command, use
`uv tool install sentenceware`, `pipx install sentenceware` or
`pip install sentenceware`, and drop the `uvx` from what follows. It needs Python 3.11
or later and nothing outside the standard library.

With no options it draws fresh entropy and prints a phrase, with the sentence
structure and entropy estimate on stderr. Only derived mode consults the date, and
only it prints a key.

```
PASSPHRASE_SECRET=... uvx sentenceware --mode derived --label mail
```

Derived mode reproduces the same phrase for the same secret, label and date, so a
phrase can be regenerated instead of stored. Without the environment variable the
secret is prompted for.

The word lists and the sentence shapes are part of what a phrase is derived from, so a
release that changes either can change every derived phrase. Pin the version for a
phrase you depend on: `uvx sentenceware@0.2.0`.

```
uvx sentenceware --mode dice
```

Dice mode reads physical rolls from stdin, prompting for the structure and then for
each slot. Nothing is generated and nothing is read off the clock: the shape and the
words both come from the dice on the table.

```
structure: roll 2 dice > 11
article: roll 2 dice > 11
adjective: roll 5 dice > 11111
...
```

Options:

- `--words N` — make the phrase exactly N words long, two or more; 13 is a good balance
  of strength and memory
- `--bits N` — the least strength to accept; the default is 77.5, about six diceware words
- `--count N` — how many phrases to print; random mode only
- `--shape NAME` — model the phrase on a named example; it can run longer than the example
- `--shapes` — list the named shapes, the example each is modeled on and how strong each is
- `--lowercase` — leave out the random capitals, for a site that ignores them; costs one
  bit for each noun, verb, adjective and adverb
- `--affix` — add a random capital letter, digit and symbol to the end, for a site that
  requires them; adds 12.48 bits
- `--verify` — check a phrase of your own instead, typed or piped in; the result can show
  that it is weak, never that it is strong
- `--quiet` — print only the phrase

Three more work only with `--mode derived`:

- `--label NAME` — what the phrase is for, such as a site name; each label gives a
  different phrase
- `--rotate week|day|hour` — how often the phrase changes; the default is `day`
- `--at WHEN` — make the phrase for another date or time, such as `2026-09-10` or
  `2026-09-10T14:30`

An option that would have no effect is an error rather than ignored, and so is a `--bits`
that nothing can reach.

## How long a phrase should be

Length is bounded by recall, not by entropy. Recall holds about seven chunks, where a
chunk is one content word; determiners and prepositions ride along nearly free. So
the useful setting is the longest phrase that still fits seven chunks, not the
longest phrase you can bear to type.

| `--words` | chunks | bits | strength | |
|---|---|---|---|---|
| 8 | 5 | 69.4 | adequate | short of diceware parity |
| 10 | 6 | 84.9 | strong | |
| 12 | 7 | 101.2 | very strong | budget reached |
| **13** | **7** | **107.1** | **very strong** | **budget spent, recommended** |
| 14 | 8 | 118.2 | very strong | over budget for most readers |
| 17 | 9 | 137.0 | excessive | the outer edge of seven plus two |

`--words 13` is the setting to reach for. It is the longest phrase that still costs
seven chunks, and the fourteenth word is where the cost starts being paid in memory
rather than in connective tissue. Below eight words the phrase is not worth
memorizing; above seventeen nobody will.

### How a length is planned

`--words N` used to map a length to one arrangement, built from a determiner, a
subject, a verb and as many prepositional phrases as the length allowed. That
mapping knew six of the sixteen slots, so a phrase of an exact length could never
hold a mass noun, a copula or an imperative, however long it ran.

It is a planner now. The same length can be spent on determiners or on content, and
the two are not worth the same: a determiner is 5.17 bits and a content word 11.34,
so a bare noun phrase that carries no determiner frees a word for something worth
twice as much. The planner builds from whole constituents — a noun phrase, a
predicate, a trailing phrase — measures every arrangement of the length, and keeps
the richest. Building from constituents is also what keeps a determiner away from a
bare slot: an article only ever appears inside a unit that supplies its own noun.

Two rules bound it. Chunks may not exceed one per two words plus one, which is what
the old mapping spent, so no length is harder to remember than it was — with one
exception at the far end, below. And each length is asked to show one slot the
richest arrangement would otherwise pass over: a bare noun, an imperative, a mass
noun, a pronoun, a proper noun, a clause opened by a conjunction or a subordinator.
Every one of those is free at the length it is asked for, which is measured rather
than assumed — the best phrase of that length containing it is still worth at least
what the old mapping built. That is why the cheap slots sit at the long lengths: a
copula is three bits where a content word is eleven, and only a long phrase has the
slack to seat one and still come out ahead.

The result is more bits at every length, and the same recall cost at all but one:

| `--words` | was | now | chunks | |
|---|---|---|---|---|
| 6 | 55.7 | 56.4 | 4 | |
| 8 | 73.0 | 73.4 | 5 | |
| 10 | 89.5 | 90.9 | 6 | |
| 13 | 111.9 | 114.1 | 7 | recommended |
| 16 | 140.5 | 140.9 | 9 | |
| 20 | 174.2 | 174.3 | 11 | |
| 24 | 208.0 | 209.3 | 14 | one chunk more than before |

All sixteen slots are reachable from some `--words N`. Two of them needed more than
the planner to get there, and both are worth explaining.

A **proper noun** cannot be counted on sight. 852 of the 1296 entries are more than
one word — `the Democratic Republic of the Congo` is six — so a phrase cannot be
planned to a length without knowing which kind it will draw. A slot written
`proper*1` draws only the 444 names that render as one word, which makes the count
knowable, and gives up nothing that was there: the phrase still draws one name, from
the part of the list that fits. Wider names are not offered because they could never
win — 655 two-word names are 9.36 bits for two words, against 8.79 for one and 11.34
for any content word, so every extra word of a name is a worse trade than the word it
displaces. The compound names stay reachable through the named shapes and the default
draw, which promise bits rather than a count and can spend three words on a name
freely.

A **day name** has the same problem, and the same answer: `day*1` draws the twelve
that are one word. It also cannot pay its way. Twelve entries is 3.58 bits and it spends a
whole chunk to carry them, where a content word carries 11.34, so at the ceiling every
length is better off without one, by 7.8 bits. A longer list is no way out: it would
take 2592 one-word day names to break even. Given one chunk more it turns positive: the
word a bare day name frees buys a content slot worth more than the day name gave up. So
exactly one length spends that chunk — the longest `--words` builds — and it still
comes out ahead of what the old mapping built there. Every other length keeps the
recall cost it always had. A day name belongs after a preposition, as in `on Tuesday`,
and at twenty-four words there is room for one.


## Rotation

`--rotate week` gives one phrase per week, `--rotate day` one per day, `--rotate
hour` one per hour. The key names the period it was made in and nothing finer, so
nothing below the cadence moves it.

A week key is the one that cannot be read off the calendar date. The days of a week
straddle two months most months of the year and two years once, so a key built from
the month and the day of the month would change inside the week it was naming. It is
built from the ISO week and the ISO year instead, and a week belongs to the year
holding its Thursday:

| date | day key names | week key names |
|---|---|---|
| Mon 28 Dec 2026 | december, twenty eight, twenty six | week fifty three twenty six |
| Fri 1 Jan 2027 | january, one, twenty seven | week fifty three twenty six |
| Mon 4 Jan 2027 | january, four, twenty seven | week one twenty seven |

New Year's Day falls in the last week of the year before it, and the key says so.

Two digits of year sets the horizon. A week key names a distinct week for ninety-nine
years and repeats after a hundred; a day key lasts four hundred, because naming the
weekday pins it to the Gregorian cycle. A week key has no weekday to name — naming one
would move it inside the week it is naming — so it runs out sooner. Both horizons are
asserted rather than assumed, and the test scans forward from the day it runs.

That is a change. The date used to be shifted a day either way by the hour — `hour %
3` selected today, tomorrow or yesterday — so `--rotate day` produced **three**
phrases a day, and a phrase regenerated an hour later was a different phrase. The
shift carried no entropy, since the hour is as public as the date, and it served a
mnemonic scheme that no longer exists.

`derive.context_string` carries a version, now `2`, which records the break. Every
phrase derived under version 1 is unreachable from here. That is a marker, not a way
back across it: reproducing an old phrase would need the old key logic, which is
gone.

Rotation is what the date is for, and the only thing it is for. It carries no entropy
in any mode — see the next section — and only derived mode consults it at all.

## Where the entropy comes from

The date is public. Anything derived from it is known to an attacker, so it carries
no entropy and is not counted. It is used in one place only: as rotation input to the
key in derived mode, so that one memorized secret yields a different phrase each
period. Random and dice mode do not consult it at all.

What is counted is **surprise**: `-log2` of the probability of the draws behind a
phrase, in bits. One word drawn uniformly from a list of N has probability `1/N`, so
its surprise is `log2(N)`. Probabilities of independent draws multiply, so their
surprises add, and a phrase is worth the sum of `log2(list size)` over its draws.
The figure printed for a generated phrase is that sum, and it holds on two conditions:

- **Each draw is uniform.** Every entry in a list is equally likely, which is what
  rejection sampling is for; see [Rolling by hand](#rolling-by-hand).
- **Each draw is independent.** The structure settles which lists are used, and after
  that no word affects which entry another slot draws.

**A slot with no choice to make is worth nothing.** It has one possible outcome, with
probability 1 and a surprise of zero. That one rule covers everything in a phrase that
comes free: an auxiliary the grammar supplies, a word that echoes an earlier one, the
inflection of a word already drawn, and a capital that a rule put there.

The sentence structure used to be derived from the date, which made it public too —
an attacker knew which slots were in play and searched only those. It is now drawn
like any other slot, from the same source as the words. That adds `log2` of the eligible
count, at no cost to the reader — a phrase is regenerated from
the secret or read off the page, never recalled by its shape. Eighteen structures
clear the default target, so the draw is worth **4.17 bits**. The CLI reports the
count so the figure is visible:

```
structure  article-noun-verb-preposition-article-adjective-noun-preposition-article-noun
           1 of 18 possible sentence shapes, which adds 4.17 bits
```

`--words N` fixes the shape, so there is no choice to draw and no bits to add.

Every word is then drawn uniformly from its list by rejection sampling over `secrets`
(random mode) or an HMAC-SHA256 stream keyed by the secret (derived mode). The
candidate structures run from 44.2 to 144.8 bits, or 42.2 to 138.8 at the normalized floor,
and `--words` builds one of any length on the same terms. Every slot keeps its full
list, so a phrase of N words is worth what those N slots carry. A content word in
first position draws one case only, which is one bit less; see
[The sentence capital](#the-sentence-capital).

Nouns and verbs are stored in one form and inflected when rendered: `a` becomes `an`
before a vowel, a noun takes its plural when its determiner is plural, and a verb
agrees with the number of its subject. These are spelling rules applied to a word
already chosen, not choices of their own, so they are worth nothing.

Number comes from the determiner. The article list holds 26 words, but `an` is a
spelling of `a` rather than a choice, so 25 are drawn. Each is tagged with the number
it forces — `a` and `every` are singular, `these` and `many` are plural, and the
eleven that work either way appear once for each. That makes 36 entries in the
article slot: two dice, no rerolls, 5.17 bits.

## Rolling by hand

Each slot names how many dice to roll, and most lists are sized so that no roll is
wasted:

| slot | entries | dice | rerolled |
|---|---|---|---|
| noun, verb, adjective, adverb | 2592 | 5 | none |
| proper | 1296 | 4 | none |
| mass | 432 | 4 | none |
| article | 36 | 2 | none |
| day | 36 | 2 | none |
| preposition | 60 | 3 | 36 of 216 |
| conjunction, copula, subordinator | 8 | 2 | 4 of 36 |
| pronoun | 7 | 2 | 1 of 36 |

A list shorter than a power of six cannot map evenly, so the leftover outcomes are
rejected and rolled again. That is what keeps every word equally likely: folding the
tail onto the list instead would make some words twice as likely as others and the
entropy claim false. Prepositions are the only content-bearing list that pays it —
English does not supply 216 worth using.

`tools/dice_table.py` prints the roll-to-word table for a list, or for all of them,
in columns meant for paper. The scripts in `tools/` come with the source, not with the
installed package, and run from its root:

```
python tools/dice_table.py article
python tools/dice_table.py noun --columns 6 > nouns.txt
```

## The baseline phrases

The shapes shipped here are not invented. Each one is the skeleton of a phrase that
a person actually found memorable, contributed as a baseline to measure against. The
phrases are the whole premise of the design, so they are written out in full rather
than referred to by name:

| shape | baseline phrase |
|---|---|
| signal | believe in the power of the signal of the noise |
| aunt | your aunt planted silver maples in a corner of her garden on tuesday |
| vessels | vessels of fortune are soft-spoken and polite |
| fiscal | fiscal responsibility begins at youth is lost in college and returns in adulthood |
| petty | petty still is the watchful eye of mother |
| camels | crafty quiet camels kick carbon quickly |
| answer | the answer key is the answer is the key |
| hope | is a lost hope ever a lost hope if you never lost hope |
| cayman | we are vacationing in grand cayman |
| smoky | the great smoky mountains don't smell like marshmallows |

Each was parsed into a part-of-speech structure, and that structure becomes a shape
the generator can fill from the word lists. What the phrase is *about* is discarded —
only its grammar survives, because meaning is what an attacker can guess and grammar
is not.

### What is measured

Four numbers, computed the same way for every phrase, by `tools/shape_report.py`:

- **words** — tokens in the phrase. The cost of typing it.
- **chunks** — content words only: nouns, verbs, adjectives, adverbs. Determiners,
  prepositions, conjunctions, copulas and pronouns are not counted. This is the cost
  of *remembering* it.
- **bits** — `sum(log2(list size))` over every slot that draws a word. A slot that
  echoes an earlier one draws nothing and contributes nothing.
- **strength** — the band the bits fall in: trivial, weak, adequate (60), strong (77),
  very strong (100), excessive (128).

### How they rank

**Total bits, among the phrases that fit the chunk budget.** Nothing else. Bits are
what an attacker faces; chunks are what the reader can hold. A phrase that overruns
the budget is disqualified rather than discounted, and among those that fit, more
bits is simply better.

| shape | baseline | words | chunks | bits | strength |
|---|---|---|---|---|---|
| aunt | your aunt planted silver maples in a corner of her garden on tuesday | 13 | 7 | 100.4 | very strong |
| fiscal | fiscal responsibility begins at youth is lost in college and returns in adulthood | 13 | 8 | 93.1 | strong |
| signal | believe in the power of the signal of the noise | 10 | 4 | 74.6 | adequate |
| hope | is a lost hope ever a lost hope if you never lost hope | 13 | 5 | 70.8 | adequate |
| petty | petty still is the watchful eye of mother | 8 | 5 | 65.8 | adequate |
| camels | crafty quiet camels kick carbon quickly | 6 | 6 | 59.5 | weak |
| vessels | vessels of fortune are soft-spoken and polite | 7 | 4 | 50.7 | weak |
| answer | the answer key is the answer is the key | 9 | 2 | 42.2 | weak |

`fiscal` is the only baseline that overruns seven chunks, and only by one.

## Shapes people remember

Recall is bounded at roughly seven chunks, plus or minus two, where a chunk is one
content word. Determiners, prepositions, conjunctions and copulas are connective
tissue: nearly free to remember, and not free at all in entropy.

That makes memorability a **budget** and security a **total**. The two are not
measured the same way. An attacker faces `2**bits` and cares nothing for how
efficiently those bits were bought, so the question is never *which shape carries the
most bits per chunk* — it is *which shape carries the most bits without overrunning
the budget*.

Bits per chunk is total bits divided by chunks. Compared at a fixed budget the
divisor is constant and the rate says nothing the total does not. Compared across
different chunk counts it rewards a shape for **not spending the budget**, which is
backwards: the shape that leaves five of seven chunks unused is not thrifty, it is
short of entropy it could have had for free. Ranked on the rate, `the answer key is
the answer is the key` came first at 21.1 bits per chunk — and it is the weakest
phrase in the table at 42.2 bits.

That is why the ranking above is on total bits, filtered by the budget.

### What a chunk is worth

The rate does have a job, but it is a marginal one: not the average over a finished
phrase, but the cost of the next chunk. Each shape records the phrase it grows by,
and the rate of that phrase is what says which shape is worth extending.

| shape | growth phrase | bits | chunks | per chunk |
|---|---|---|---|---|
| signal | preposition article noun | 21.4 | 1 | 21.4 |
| aunt | preposition article noun | 21.4 | 1 | 21.4 |
| petty | preposition article adjective bare_noun | 31.8 | 2 | 15.9 |
| fiscal | conjunction verb preposition mass | 27.0 | 2 | 13.5 |
| vessels | conjunction adjective | 13.3 | 1 | 13.3 |
| hope | conjunction adverb verb =3 | 23.7 | 2 | 11.8 |
| camels | adjective | 10.3 | 1 | 10.3 |
| answer | copula article =1 | 8.2 | 0 | none |

`of the ___` is the best trade in the language available here: one chunk, 21.4 bits.
A bare adjective is the worst: one chunk, 10.3 bits, because it brings no determiner
and no preposition with it.

### Spend the budget, then decorate

Grown until one more growth phrase would overrun seven chunks, the order settles:

| shape | words | chunks | bits | strength |
|---|---|---|---|---|
| signal | 19 | 7 | 138.8 | excessive |
| aunt | 13 | 7 | 100.4 | very strong |
| petty | 12 | 7 | 97.5 | strong |
| hope | 17 | 7 | 94.5 | strong |
| fiscal | 13 | 8 | 93.1 | strong |
| vessels | 13 | 7 | 90.7 | strong |
| camels | 7 | 7 | 69.8 | adequate |
| answer | 9 | 2 | 42.2 | weak |

`answer` is the shape that cannot spend its budget. A slot written `=3` echoes
whatever was rendered at position 3 — it draws no word, so it carries no entropy and
adds no chunk, and a frame of `is the ___` around it adds 8.2 bits the reader holds
for free. But a frame that buys no chunk can never consume the budget either. Extend
it and the bits crawl while the rate climbs to nonsense:

```
 9 words  2 chunks  42.2 bits  weak
15 words  2 chunks  58.5 bits  weak
21 words  2 chunks  74.9 bits  adequate
24 words  2 chunks  83.0 bits  strong   (41.5 bits per chunk)
```

Twenty-four words to reach what `signal` clears in nineteen, and `petty` in twelve.
The rate doubles on the way; the phrase never stops being the weakest option. That is
the whole case against ranking on it.

The order of operations follows: **spend the seven chunks first, on the richest
growth phrase available, and only then add repeat frames.** A repeat frame is a good
decoration and a bad foundation — worth 8.2 bits once the budget is gone, worth
skipping while a chunk is still unspent and a prepositional phrase would buy 21.4.

Duplicates are never suppressed. Independent draws are the baseline; forbidding a
repeat would sample without replacement and carry marginally fewer bits, not more.
A repeated word re-inflects to its own determiner, so an echo of `moth` reads `many
moths` where the frame is plural.

Punctuation is real entropy and the poorest of the levers. A comma or nothing at five
breaks is 5.0 bits; six marks at five breaks is 12.9. Both ask the reader to recall
and type exact marks that most systems fold or reject, for less than two repeat
frames that ask nothing. Capitalization is the same trade and worse: one bit per
word, every one riding on an exact keystroke.

`tools/shape_report.py` prints all three tables, plus each baseline phrase beside a
phrase the generator produced in its shape:

```
python tools/shape_report.py
python tools/shape_report.py --budget 9
```

These shapes are drawn like any other structure. Each one grown to the recall budget
joins the thirteen plain structures in the candidate pool, so a phrase off the default
path may be a proper-noun sentence or a repeat frame as readily as a plain one:

```
$ uvx sentenceware --quiet
Fortunes on Oxygen seem true but Faint yet uncovered or Faraway yet Rough
Dante Alighieri Advances past loyalty and Sands onto Irony or Grooves onto wool
```

`--shape NAME` picks one outright, and `--shapes` lists them with what each is worth:

```
shape    words   bits  example
signal      10  144.8  believe in the power of the signal of the noise
aunt        13  106.4  your aunt planted silver maples in a corner of her garden on tuesday
petty        8  103.5  petty still is the watchful eye of mother
...
answer       9   44.2  the answer key is the answer is the key

bits is the strength of the phrase --shape prints, which can run longer than its example
```

A named shape adds no selection bits, because the reader chose it rather than drawing
it. `camels` and `answer` fall short of the default target and are reachable only that
way.

Five lists serve these shapes beyond the four content lists: 216 mass nouns (432 once
cased), 8 conjunctions, 8 copulas, 36 day names and 1296 compound proper nouns. Mass
nouns are never pluralized and never take a determiner; copulas are stored as lemmas
and agree with their subject, including `i am`; an imperative verb keeps its base
form; a proper noun carries its own determiner and number.

## Verifying a phrase you chose

The generator knows what its phrases are worth because it knows what it drew. A
phrase from anywhere else carries no such record, and `--verify` prices one anyway,
by reading each word back into a list it could have come from and adding up what
those draws would have been worth.

```
$ echo "crafty quiet camels kick carbon quickly" | uvx sentenceware --verify
crafty   adjective   10.3
quiet    adjective   11.3
camels   noun        11.3
kick     verb        11.3
carbon   mass         8.8
quickly  adverb      11.3

at most 64.5 bits (adequate); 146 days to guess at a trillion tries a second
at most 59.5 bits (weak) if the site ignores capitals
```

The phrase is read from stdin and never taken as an argument. A passphrase on the
command line lands in a shell history and in the process table, and a phrase somebody
is weighing up is a passphrase whether or not they have adopted it yet. At a terminal
it is typed silently, which costs nothing: the report reads every word back, so a
typo shows up as a word in no list.

### Every ambiguity resolves downward

A word rarely belongs to one list. `but` is a conjunction and a preposition, `looks`
is a copula and a verb, and the readings are not worth the same — eight entries
against 2592. So a phrase has many readings, and the one reported is the cheapest,
because the cheapest is the one an attacker takes. Four rules follow:

| what | how it is read | why |
|---|---|---|
| a word in several lists | the smallest of them | that is the space searched first |
| a word in no list | nothing | this prices what it can find and says how much it could not |
| `has`, `is`, `does`, `not` | nothing | the grammar supplies them, so they were never drawn |
| a word the phrase already used | nothing | the generator repeats a word for free too |

The last of those is the one with teeth. A slot written `=3` repeats what was
rendered at position 3, draws nothing and carries no bits, so a phrase that says a
word twice has to be priced at what it said once — otherwise the report would charge
more for a phrase than the tool that built it charges, which is the one direction a
ceiling may not move in. An echo is matched on the entry rather than on the spelling,
because the same entry can come back inflected differently: in `those zippers sound
your zipper` the noun is drawn once and numbered twice.

A content word in first position is priced at one case only, half its list, exactly
as the generator draws it; see [The sentence capital](#the-sentence-capital). For the
same reason the capital is not required: a phrase typed without it reads exactly as
the one typed with it.

### Apostrophes

Nothing the generator emits carries an apostrophe, and people type them anyway. The
mark is accepted, straight or curly, and is worth nothing. How it is read depends on
where it falls:

| typed | read as | why |
|---|---|---|
| `don't`, `we're`, `it's` | `do not`, `we are`, `it is` | a contraction of two words the grammar writes |
| `mountain's` | `mountains` | a mark dropped into a word |
| `snow's` | `snow is` | cheaper than `snows`, and the cheapest reading wins |
| `camels'` | `camels` | a mark on the end of a word |
| `we'll`, `she'd`, `can't` | a word in no list | the grammar has no `will`, `would` or `can` |

Deleting the mark and looking up what is left would be simpler and wrong. `it's`
becomes `its`, `we'll` becomes `well` and `she'd` becomes `shed`: each is a real entry,
so the report would price a word nobody typed. A contraction is expanded from a table
built out of the grammar's own pronouns and auxiliaries, and one the table does not
hold keeps its apostrophe and matches nothing.

A contraction is counted as the words it expands to, so the report can hold more rows
than the phrase has words. An `'s` that contracts `has` is reported as `is`; the
grammar supplies both, so neither is worth anything.

### What the baselines are worth

The ten baselines are phrases real people found memorable, which makes them the right
things to point this at. Each row is the phrase's own ceiling against what the shape
drawn from it carries once grown to the recall budget:

| shape | ceiling | drawn | words in no list |
|---|---|---|---|
| aunt | 98.7 | 106.4 | 1 |
| fiscal | 90.6 | 100.1 | 1 |
| petty | 66.8 | 103.5 | 0 |
| camels | 64.5 | 75.8 | 0 |
| hope | 56.3 | 101.5 | 0 |
| vessels | 53.3 | 96.7 | 0 |
| signal | 50.0 | 144.8 | 1 |
| smoky | 45.1 | 94.3 | 2 |
| answer | 27.8 | 44.2 | 0 |
| cayman | 20.1 | 85.4 | 2 |

Every phrase is worth less than its own skeleton, and most are worth much less. Some
of the gap is vocabulary — `marshmallows` and `adulthood` are in no list here — but
most of it is that a person writing a sentence spends words on connective tissue and on repetition where the generator
spends them on draws. `answer` says three distinct words in nine; `signal` reaches
fifty bits where its shape reaches a hundred and forty-four.

### The figure is a ceiling, and the ceiling is generous

Two things sit between this number and the truth, and they point the same way.

The first is the reading above. Every ambiguity is settled in the attacker's favor,
so the figure is already the lowest this model can make the phrase.

The second is larger and cannot be measured here at all. A phrase this tool draws is
worth its bits because every entry was equally likely. A phrase a person thought of
was not drawn: it came from a distribution shaped by what that person reads, says and
finds funny, and an attacker who models that distribution searches something far
smaller than these lists. `crafty quiet camels kick carbon quickly` prices at 64.5
bits and is alliterative, which is a correlation among six choices and therefore not
six choices.

So the number is grounds to reject a phrase and never grounds to accept one. Under
your target it proves the phrase too weak. Over your target it proves nothing. The
figure is printed as `at most` so that it cannot be quoted without its bound, the
caveat prints on stderr on every run including `--quiet`, and a phrase holding words
in no list says so as well, because there the ceiling is understated too.

### What it does not read

Contractions of words the grammar never writes, such as `we'll` and `can't`. An affix
appended by `--affix`, which reads as one word in no list and so gives up the 12.48
bits it is worth. And any word outside the thirteen lists,
which is most of English: this measures a phrase against this vocabulary, and a
phrase built from another one is not weak merely because these lists have never heard
of it.

## Against a random password

Printable ASCII is 95 characters, `log2(95)` = 6.5699 bits each. That is the ceiling
for a password of a given length, reached only if every character is drawn uniformly
at random — which is what a password manager does and what a person does not.

Every phrase figure in this section and the next is the **normalized floor**: the
entropy that survives a system which folds case before comparing. Mixed case adds one
bit per content word on top, and is never counted here.

| password | bits | strength |
|---|---|---|
| 8 characters, uniform | 52.6 | weak |
| 8 characters, all four classes required | 51.4 | weak |
| 12 characters, uniform | 78.8 | strong |
| 16 characters, uniform | 105.1 | very strong |
| 16 characters, all four classes required | 104.8 | very strong |

A composition rule — one upper, one lower, one digit, one symbol — **removes**
strings from the space rather than adding them, so it costs entropy rather than
buying it: 1.13 bits at length 8, 0.29 at length 16. Small, but the sign is the point.
The rule exists to stop people choosing `password`, and it does that by narrowing the
space, not by widening it. These rows are the same quantity as every other figure
here: each permitted password is equally likely, so its surprise is `log2` of how many
are permitted. Only the counting differs. The characters are no longer independent, so
the count is taken over whole passwords instead of multiplied up position by position.

### Where the phrases land

| setting | bits | chunks | equivalent |
|---|---|---|---|
| `--words 6` | 52.4 | 4 | 8.0 random characters |
| `--words 8` | 69.4 | 5 | 10.6 random characters |
| `--words 10` | 84.9 | 6 | 12.9 random characters |
| `--words 12` | 101.2 | 7 | 15.4 random characters |
| **`--words 13`** | **107.1** | **7** | **16.3 random characters** |
| `--words 16` | 133.7 | 9 | 20.3 random characters |

`--words 13` clears a 16-character uniformly random password by two bits, and it is a
sentence rather than sixteen characters of line noise. That is the whole claim of the
system, stated as a number: **more entropy, at seven chunks of memory instead of
sixteen unrelated symbols.**

### Rotation windows

A secret has exactly one non-arbitrary rotation window: the longest one it outlasts.
Anything shorter leaves the attacker short of the space; anything longer is time the
attacker never needed. At 10^12 guesses per second that window is `2**bits / rate`,
and it is a property of the secret, not of the calendar.

That is the time to search the **whole** space, which is when an attacker is certain
to have the secret. The CLI prints a different figure beside each phrase:
`2**(bits - 1) / rate`, the time to search **half** of it, which is how long a search
takes on average. The CLI's figure is therefore always half the window given here for
the same number of bits.

| length | bits | outlasts |
|---|---|---|
| 8 characters | 52.6 | 1.8 hours |
| 9 characters | 59.1 | 7.3 days |
| 10 characters | 65.7 | 1.9 years |
| 11 characters | 72.3 | 180 years |
| 12 characters | 78.8 | 17,123 years |

| length | bits | chunks | outlasts |
|---|---|---|---|
| `--words 6` | 52.4 | 4 | 1.7 hours |
| `--words 7` | 58.3 | 4 | 4.2 days |
| `--words 8` | 69.4 | 5 | 25 years |
| `--words 9` | 74.6 | 5 | 901 years |
| `--words 10` | 84.9 | 6 | 1,167,568 years |

One character is 6.57 bits, so it multiplies the window by 95. One word is worth
between 3.3 and 11.1 bits depending on whether the slot it lands in is a content
word or connective tissue. Either way the window moves by orders of magnitude per
increment, which is why so few lengths sit anywhere near a policy calendar.

### Where the increments land

Windows chosen to bracket the transitions rather than to match a policy calendar:

| secret | 1 hour | 1 day | 1 week | 30 days | 90 days | 1 year | 10 years |
|---|---|---|---|---|---|---|---|
| attacker reaches | 2^51.7 | 2^56.3 | 2^59.1 | 2^61.2 | 2^62.8 | 2^64.8 | 2^68.1 |
| 8 characters | holds | gone | gone | gone | gone | gone | gone |
| 9 characters | holds | holds | edge | gone | gone | gone | gone |
| 10 characters | holds | holds | holds | holds | holds | holds | gone |
| 11 characters | holds | holds | holds | holds | holds | holds | holds |
| 12 characters | holds | holds | holds | holds | holds | holds | holds |
| `--words 6` | holds | gone | gone | gone | gone | gone | gone |
| `--words 7` | holds | holds | gone | gone | gone | gone | gone |
| `--words 8` | holds | holds | holds | holds | holds | holds | holds |
| `--words 9` | holds | holds | holds | holds | holds | holds | holds |
| `--words 10` | holds | holds | holds | holds | holds | holds | holds |

`edge` marks a verdict within half a bit of the window, too close to assert in either
direction. Nine characters against a one-week rotation is 0.06 bits of margin, and it
is the only verdict left that close: six words against one hour now clears by 0.76,
and eight words against ten years by 1.32.

Reading down the columns, only four of the seven windows change anything:

| window | newly exhausted |
|---|---|
| 1 hour | nothing — every length still holds |
| 1 day | 8 characters, `--words 6` |
| 1 week | `--words 7` |
| 30 days | 9 characters |
| 90 days | nothing |
| 1 year | nothing |
| 10 years | 10 characters |

**Nothing at all changes between 30 days and one year.** A 30-day window reaches
2^61.2 and a one-year window reaches 2^64.8, and no length in the table falls in
that band — there is no secret whose fate a quarterly policy decides but a monthly
or an annual one does not. The common ninety-day rotation is a choice made inside
an empty interval.

The whole usable range of expiry is spanned by four character lengths and four word
counts. Below eight characters or six words nothing survives any window; at eleven
characters or nine words everything survives all of them. Between those bounds a
single increment moves the window by two to four orders of magnitude, so a length is
almost never near the line — it is decided several steps before the policy is
written, or several steps after.

Twelve characters and ten words are past the point where the window matters at all,
at 17,123 and 1,167,568 years. For those the rotation schedule is a filing convention.

### What that means for eight characters

Eight uniformly random characters are exhausted in 1.8 hours. Not at the end of a
ninety-day window — in the first two hours of it. No achievable expiry changes that,
because the window would have to be shorter than the walk to the coffee machine. The
composition-rule variant at 51.4 bits is worse, at 50 minutes.

That is also the best case. A human-chosen eight-character password is drawn from a
distribution an attacker can model, not from 95^8 uniformly, and is weaker again by
a margin no table here can bound.

### Rotation without mutation

This is what the date key is for. In derived mode the secret is memorized once and
never changes; the date changes, and the phrase changes with it:

```
PASSPHRASE_SECRET=... uvx sentenceware --mode derived --label mail
```

The output rotates on the schedule set by `--rotate`, and every rotation is a full
redraw of every slot — not a mutation of the last one. The person carries one secret;
the system carries the churn. The date itself is public and contributes no entropy, so
nothing is being claimed for it beyond the schedule.

`tools/password_report.py` computes every number in this section, so none of it has
to be taken on faith:

```
python tools/password_report.py
python tools/password_report.py --expiry 30 --rate 1e10
```

## Mixed case and normalizing text

Content words are drawn from a list that holds both cases. A 1296-word list plus its
1296 capitalized counterparts is 2592 entries — **exactly one more bit**, since
doubling a list is one bit by definition. `--words 13` has seven content slots, so it
carries 114.1 bits rather than 107.1.

The capital is **drawn, not decided**. A phrase reading `our Galleries` holds a bit
because the reader could not have predicted the capital. A rule — capitalize the
first word, capitalize proper nouns — is predictable, applies equally to the
attacker, and is worth nothing. There is no arrangement that is both unpredictable
and natural: either the dice choose the case and it must be remembered, or a rule
chooses it and it carries no entropy.

The doubling stays dice-clean. 6^5 is 7776, which is three times 2592, so five dice
map on with no reroll at all. Mass nouns go 216 to 432, still four dice and no
reroll.

| slot | entries | dice | reroll | bits |
|---|---|---|---|---|
| noun, verb, adjective, adverb | 2592 | 5 | 0% | 11.34 |
| mass | 432 | 4 | 0% | 8.75 |

### The sentence capital

The first word of a phrase is capitalized because it begins a sentence. That capital
is a rendering rule, not a draw, so a cased slot in first position gives up its bit
openly: it draws one case only. A drawn capital there would be invisible — the reader
cannot tell whether the dice chose it or the sentence did — and a bit nobody can
observe is not a bit.

Most structures never pay it. All thirteen plain structures begin with a determiner,
which is not a cased slot, and up to 30 words `--words N` opens on a content word only
at 2, 8, 11 and 15. These two open on a determiner:

```
Their mysterious jetliner Spreads many jokes across her unkempt Units under no lapels
Each Better rattle Accents every Supper toward many portable series around their car
```

Of the shipped shapes, `signal`, `vessels`, `fiscal`, `petty` and `camels` lead with a
content word and so pay the bit; `aunt`, `answer` and `hope` lead with a determiner or
copula and do not. A default run draws from those shapes too, so 4 of its 18 eligible
structures pay the bit. The reported figure already has it taken off. Tests assert both
cases, and that the plain structures always fall on the free side.

Under `--lowercase` every list holds one case already, so there is nothing left for
the first word to give up. The two figures the CLI prints therefore differ by one bit
for each content word after the first position: `crafty quiet camels kick carbon
quickly` is six content words, and folding its case costs five bits.

`a` still becomes `an` by the following letter rather than its case, and the sentence
capital is applied after that rule, so `An Apple` and `A moth` both render correctly.

### Normalizing text

A receiving system that **normalizes text** — folds case before comparing — collapses
`Mother` and `mother` back into one entry. The seven bits are gone, silently and
without an error.

The worst case is a return to the lowercase figure, never below it, so nothing is
risked by drawing mixed case. The CLI prints both:

```
entropy    114.1 bits (very strong); over a trillion years to guess at a trillion tries a second
           107.1 bits (very strong) if the site ignores capitals
```

Use `--lowercase` against a system known to normalize. It draws content words in one
case and reports the one honest figure rather than a number the system will discard.
A proper noun still prints its capital under `--lowercase`, because that capital was
never one of the bits: it is fixed by the slot, so folding it away costs nothing and
keeping it costs nothing either. The flag drops the drawn case, not every capital.

Every claim elsewhere in this README — the comparison against random passwords, the
rotation windows — is stated at the **normalized floor**, the entropy that survives
case folding. Mixed case is upside, never the basis of a claim.

Function words are never cased. A capitalized `The` in the middle of a phrase reads
as an error rather than a feature, and four determiners and two prepositions would
add six bits that make the phrase harder to trust. Day names are excluded too: they
are proper nouns already, so a lowercase `friday` would be the odd variant rather
than the marked one. They are stored `Friday` for that reason, the way the compound
proper nouns are — the capital is fixed by the slot, never drawn, so the list is
still 36 entries and carries no case bit.

### The first person keeps its capital, and stays lowercase in the list

`i` is the other word English capitalizes regardless of position. It takes the
capital in `render` rather than in `_pronouns.py`, which is the opposite of the
day names and deliberate:

```
And I am calm          capitalized after a conjunction
If I never lose        after a subordinator
And it walks           every other pronoun is untouched
```

`build_pools` sorts each list and `derive.choose` indexes into that order. Only one
of the seven pronouns takes a capital, so a stored `I` would sort ahead of `he` and
shift every index after it — rotating every derived phrase that draws a pronoun. The
day names escape this because every one of them is stored capitalized, so they sort
the same either way.

A stored `I` would also break agreement. The renderer reads the entry by value to
decide person, so it would miss `FIRST_PERSON_COPULA`, fall through to the plural
branch, and print `I are`. Applying the capital after the agreement test is decided
keeps both correct, and `ALWAYS_CAPITAL` names the rule next to the constants it
belongs with.

### Adding words to a cased list

**Never write a capitalized entry into a source list.** The source lists in
`_nouns.py`, `_verbs.py`, `_adjectives.py`, `_adverbs.py` and `_mass.py` hold
lowercase words only. `grammar.build_pools` applies the casing, pairing every word
with its counterpart in the same pass.

A word therefore cannot enter the pool unpaired, and the doubling is always exactly
one bit. A hand-written pair could be forgotten, mistyped, or duplicated — each of
which would quietly change the list size, break dice-cleanliness, and make the
entropy figure wrong.

Tests enforce all of it: every word in a cased pool has its counterpart, each cased
pool is exactly twice its source, the gain is exactly 1.000 bit, every cased pool is
dice-clean, and no capital appears anywhere but the first letter.

## Composition policies

`--words 13` averages about 92 characters and is worth 114.1 bits, stronger than any password a policy was
written to demand, and a standard policy rejects it. There is no digit and no symbol.
Mixed case satisfies the upper/lower requirement on its own, but two of the four
classes are simply absent from a phrase made of words, and no amount of length fixes
that. It is a deployment problem rather than an entropy one, and it needs its own
answer.

`--affix` appends one uppercase letter, one digit and one symbol, in that order:

```
uvx sentenceware --words 13 --affix
```

```
Those ravines Curl outside Hangars amid Keyboards in shoulders amid torches alongside airstripsB1%
```

Three characters, all four classes, **+12.48 bits**, and one more thing to remember.
It is off unless asked for: most uses face no such policy, and the affix is noise in a
phrase built to be read.

### What it is worth, against what else it could have been

| | bits |
|---|---|
| a fixed suffix such as `A1!` | **0.00** |
| one random digit | 3.32 |
| one random symbol | 4.46 |
| **one upper, one digit, one symbol, fixed order** | **12.48** |
| the same, in a random order | 15.07 |
| two random printable characters | 13.14 |
| three random printable characters | 19.71 |

Fixed order is the choice. Shuffling the three is worth `log2(6)` = 2.58 bits more and
costs the reader a second fact about a string that is already pure noise to them —
they have to remember not just `B1%` but that the symbol came last. Three random
printable characters are worth more still, and are three characters nobody can hold.

**A fixed suffix satisfies the same policy and is worth exactly nothing.** Appending
`A1!` to every phrase passes every composition check ever written and adds zero bits,
because the attacker appends it too. That is a legitimate thing to do — the policy is
the obstacle, not the attacker — but it must not be described as strengthening
anything. This affix is drawn, which is why it is worth 12.48 bits and a fixed one is
worth none.

### The symbol set is 22, not 33

`entropy.CHARACTER_CLASSES` counts 33 symbols, which is printable ASCII less the 62
alphanumerics. That count includes the space, and no password field will take one, so
the real ceiling is the 32 ASCII punctuation marks.

Ten more come out, and the rule is whether the character survives being pasted
somewhere. The three quotes and the backslash have to be escaped almost everywhere a
password goes. The redirection pair and the shell separators are hazards on a command
line. The path separator and the comma split fields in the formats passwords get
stored in. What is left is 22 marks:

```
! # $ % & ( ) * + - . : = ? @ [ ] ^ _ { } ~
```

That costs 0.54 bits against the full 32 and buys an affix that does not need quoting.
The figure reported is the one for the set actually shipped — if the set is ever
widened or narrowed, the bits move with it, and a test asserts they agree.

### It survives normalization

Unlike the drawn capitals in the phrase, the affix loses nothing to a system that
folds case before comparing. Twenty-six uppercase letters are twenty-six distinct
letters once lowercased, and the digit and the symbol are untouched. So `--words 13
--affix` is 126.6 bits, and 119.6 if the receiving system normalizes — the whole 12.48
survives either way.

## Compound proper nouns

A separate list of 1296 names — countries, cities, landmarks, institutions and
historical figures — drawn the same way as any other slot: four dice, no reroll,
10.34 bits.

```
The Great Smoky Mountains smell like marshmallow
The Boston Herald reports about crime
We visit in Grand Cayman
```

### One draw, one chunk, several words

A proper noun is a single semantic unit, so it costs one chunk of the recall budget
however many words it spends. The list averages 1.84 words per entry:

| words in the entry | entries |
|---|---|
| 1 (`Tokyo`, `Afghanistan`) | 444 |
| 2 (`Grand Cayman`, `Marie Curie`) | 655 |
| 3 (`the Grand Canyon`) | 164 |
| 4 or more (`the Great Smoky Mountains`) | 33 |

This is the `of the ___` trade in a different shape: more surface, same recall cost.
It buys no extra entropy — `the Great Smoky Mountains` and `Tokyo` are both one draw
from 1296 and worth exactly 10.34 bits. A long name is not a stronger name.

A shape using a `proper` slot therefore renders longer than its slot count, which is
why `tools/shape_report.py` counts slots rather than words. `--words N` draws
only the one-word names, so its exact-length guarantee is untouched, and a test asserts it.

### The determiner is part of the name

`proper` is a bare slot: it takes no determiner from the article list, because a name
that wants one carries it. 236 of the 1296 entries begin with `the`, and the article
slot could not supply it correctly — `the Hague` needs it, `Tokyo` refuses it, and
nothing in the spelling says which.

Each entry is `(name, number)`. The number is tagged rather than read off the
spelling, because the spelling lies in both directions: `the Great Smoky Mountains`
takes a plural verb and `the Netherlands` takes a singular one despite looking the
same. 34 entries are plural — mountain ranges, island groups, `the Great Lakes`.

### Single case

Proper nouns are capitalized by nature, so they sit out the case doubling. A
lowercase `grand cayman` would be the odd variant rather than the marked one, which
is the same reason day names are excluded. The list stays at 1296 and four dice, and
carries no case bit.

Both lists are named in `PROPER_SLOTS`, which is the single place the rule is
written down: entries stored capitalized, and excluded from `CASED` for that reason.
A test walks both pools and fails on an entry that lost its capital.

### Subject agreement, corrected

Adding a slot whose number can be plural exposed a fault that had been in the
renderer since the mass-noun list landed. The subject was whatever nominal came last,
so a noun inside a prepositional phrase took the clause over:

```
before   Vessels of fortune is soft-spoken and polite
after    Vessels of fortune are soft-spoken and polite
```

The rule now is that the subject of a clause is its **first** nominal. A nominal
after a preposition is inside a phrase and a nominal after a verb is an object, so
neither takes over; a conjunction or subordinator opens a clause that may name a new
subject, and carries the old one forward if it does not. That last part is what keeps
`fiscal responsibility begins at youth has faded in college and returns in adulthood`
agreeing across three clauses with one subject. Its one `and` reopens the role and no
nominal arrives before `returns`, so the subject carries; the clause before it has no
`and` at all, so the role never reopens and `college` cannot take it.

The rule lives in `sentenceware/grammar.py` as three named sets — `NOMINAL`,
`CLOSES_SUBJECT` and `OPENS_CLAUSE` — under a `Clause structure` comment that works
the example through slot by slot, immediately above the constants and referenced again
from the line in `render` that uses them. **A new slot has to be entered in the right
sets**, or its agreement will be wrong without failing anything, which is exactly how
the mass-noun fault survived. A test asserts the sets do not overlap, that every
noun-bearing slot is classified, and that the only slots left outside are the four
that cannot bear on agreement at all.

### A determiner never precedes a bare slot

The same class of fault, found by looking for the rest of it. A determiner carries the
number it forces, and `render` pluralizes the noun after it. A bare slot has no plural
to give: `many carbon` is ungrammatical, and a `these` in front of a compound proper
noun contradicts the number the entry already carries. The renderer would produce
either without complaint.

No shape does it, which is the only reason neither has been seen. That is an accident
of the shapes shipped today, not a property of the generator, so it is now asserted
instead of assumed: a test walks every shipped shape, every shape grown to any budget,
every structure the generator may draw, and every `--words` length from 2 to 24, and
fails on an `article` immediately before a member of `BARE`. Repeats are followed back
to the slot that drew the word, so `article` then `=0` pointing at a mass noun is
caught too.

A bad shape should be fixed, not papered over, so the renderer deliberately does not
correct it — the test is the guard rail, and it fires at build time rather than in
somebody's passphrase.

## Verb forms

Two baselines needed a verb form the generator could not build, and one needed a
polarity it could not express:

```
fiscal   fiscal responsibility begins at youth IS LOST in college and returns in adulthood
cayman   we ARE VACATIONING in grand cayman
smoky    the great smoky mountains DON'T smell like marshmallows
```

`fiscal` settled for a third coordinated finite clause, `cayman` for a finite verb,
and `smoky` rendered the opposite of what it meant. All three shapes were right; the
verb forms were not.

None of the three costs a bit. A participle is an inflection of a verb already drawn,
so it is a spelling rule of the same kind as `a`/`an`, and polarity is written into
the shape, which is public. What they buy is reach: three more ways to say a thing
inside the same seven-chunk budget.

### The perfect, not the passive

`is lost` is a passive, and a passive needs a transitive verb. The verb list carries
no transitivity tag and a good deal of the list is intransitive, so a passive slot
drawing from it would produce `is arrived` and `is blossomed` as readily as `is lost`.

That is not a hypothetical. A hundred verbs were drawn from the list with a fixed
seed and read one at a time, asking only whether `is <participle>` is English.
Seventeen were not: *abide, battle, blossom, blush, brood, bulge, compete, escape,
hop, hope, overflow, proceed, seem, shimmer, sit, stare, trek*. Roughly one verb in
six, and a phrase using the slot draws one — ungrammatical, not merely odd, and the
generator already asks the reader to forgive enough.

The perfect has no such requirement. `have` plus a past participle is grammatical for
every verb in the list, transitive or not, and it needs exactly the machinery the
passive would have needed:

```
Fiscal responsibility begins at youth has faded in college and returns in adulthood
```

So the past participle is built and the perfect is what spends it. Fixing the passive
means tagging 1296 verbs for transitivity, which is a word-list job rather than a
grammar one.

### Past participles

A table and five rules. The table holds 104 irregulars — `lose` → `lost`, `write` →
`written`, `break` → `broken` — sized like `IRREGULAR_PLURALS`, which holds 36, and a
test asserts every entry is a verb the list actually contains.

The rules cover the rest. Three of the five are shared with the present participle,
so they are written once and read twice:

| rule | past | present |
|---|---|---|
| final `e` | `fade` → `faded` | `fade` → `fading` |
| final `c` takes a `k` | `mimic` → `mimicked` | `mimic` → `mimicking` |
| doubled final consonant | `trip` → `tripped` | `trip` → `tripping` |
| consonant + `y` | `carry` → `carried` | `carry` → `carrying` |
| `i` and `e` before `ing` | — | `tie` → `tying` |

The doubling rule is the one that can go wrong quietly. A single consonant after a
single vowel doubles when the syllable carrying it is stressed, and nothing in the
spelling of an English word records where the stress falls. So the rule is split: a
one-syllable verb is stressed on its only syllable and is read off the shape of the
word, and the 20 longer verbs in the list that take the stress at the end are named in
`FINAL_STRESS`. 114 of the 1296 verbs double, and the count is asserted — a verb added
to `FINAL_STRESS` that is not of the right shape would not change it, and would be
caught.

Two spellings need saying out loud. `y` counts as a vowel for the letter before the
final one, which is what keeps `kayak` from becoming *kayakked*. And `qu` is a
consonant cluster that English spells with a vowel letter, so the tail of `equip` is
the same shape as `trip` and doubles the same way.

### Progressives

`be` plus a present participle, which reaches `are vacationing`:

```
We are vacationing in Grand Cayman
```

The auxiliary is fixed by the construction rather than drawn. Only `be` forms a
progressive, and the copula list holds eight lemmas — `become`, `feel`, `look`,
`remain`, `seem`, `sound`, `stay` and `be` — so drawing one would give `we seem
vacationing`. The progressive of a stative verb reads oddly, `is needing` and `is
wanting`, but it is marked rather than ill-formed, which is the difference between
this and the passive.

### Negation

`do not` plus the base verb, agreeing with the subject exactly as the verb would have:

```
The Great Smoky Mountains do not smell like marshmallows
```

English hangs the negative on the first auxiliary of the verb phrase. A copula is its
own auxiliary and a perfect or progressive brought one, so `not` simply follows it —
`is not`, `has not faded`, `are not vacationing`. A bare finite verb has none, so `do`
is supplied, and it takes the agreement the main verb then gives up: `does not smell`,
never *does not smells*.

**No contraction.** `don't` carries an apostrophe, and the word lists deliberately
hold no punctuation a user has to type. `do not` matches the rest of the output, and a
test renders every structure the generator may draw and fails on an apostrophe
anywhere in the result.

**Polarity is not drawn.** A shape either negates or it does not, and the shape is
public, so negation is worth zero bits. It could have been a coin — one bit at no
chunk cost, which is the bargain the determiners strike — and that was not taken. A
drawn polarity leaves the reader unable to predict whether the phrase they are
memorizing says a thing or its opposite, which is the one thing the shapes protect.

### What the markers cost, and why `--words` never uses them

A slot written `verb!` renders its verb phrase in the negative; `perfect` and
`progressive` draw from the verb list and render two words. Each is still one draw and
one chunk, and worth exactly what a `verb` slot is worth:

| slot | renders | words | chunks | bits |
|---|---|---|---|---|
| `verb` | `smells` | 1 | 1 | 11.34 |
| `verb!` | `do not smell` | 3 | 1 | 11.34 |
| `copula!` | `is not` | 2 | 0 | 3.00 |
| `perfect` | `has faded` | 2 | 1 | 11.34 |
| `perfect!` | `has not faded` | 3 | 1 | 11.34 |
| `progressive` | `is vacationing` | 2 | 1 | 11.34 |
| `progressive!` | `is not vacationing` | 3 | 1 | 11.34 |

Which is why `--words N` never builds one. The planner takes the most bits a length
will carry, and an auxiliary spends a word on nothing; `SHOWS` cannot seat one either,
because every entry there has to be free at its length and an auxiliary never is.
`perfect` and `progressive` are shape-only slots, like the repeat frame — reachable
through `--shape` and through the default draw, which promise bits rather than a
count. A test asserts both halves of that: the two slots are the only ones `--words`
cannot reach, and the reason is the width they cost against the bits they do not buy.


## Word lists

Thirteen lists, and they are not one kind of thing. Four are large enough that
membership is a judgment call and the size is a constraint. Four are closed classes
where English decides the contents and there is nothing to choose. The rest sit
between.

| list | entries | drawn from | dice | bits | what fixes the size |
|---|---|---|---|---|---|
| noun, verb, adjective, adverb | 1296 each | 2592 | 5 | 11.34 | cut to 6⁴ |
| proper | 1296 | 1296 | 4 | 10.34 | cut to 6⁴ |
| mass | 216 | 432 | 4 | 8.75 | cut to 6³ |
| preposition | 60 | 60 | 3 | 5.91 | English |
| article | 26 | 36 | 2 | 5.17 | English |
| day | 36 | 36 | 2 | 5.17 | filled to 6² |
| conjunction, copula, subordinator | 8 each | 8 | 2 | 3.00 | English |
| pronoun | 7 | 7 | 2 | 2.81 | English |

"Drawn from" is larger than "entries" wherever a list is cased — each word is paired
with its capitalized counterpart, so 1296 written words are 2592 draws — and where
a determiner is tagged for number, which splits most of them in two.

### The four content lists

**The rule.** One word, lowercase, no duplicates. A hyphen is allowed and a space is
not: an entry that renders as two words would break the exact-length guarantee
`--words` makes.

**Nouns** are countable singulars, which is the rule that does the most work. Every
entry has to take a plural, because the renderer pluralizes it behind a plural
determiner, and every entry has to survive a singular determiner, because it sits
behind one in most structures. That excludes pronouns and determiners, plural-only
words like *scissors* and *politics*, and mass nouns, which moved to a list of their
own rather than being dropped.

**Verbs** are lemmas. The renderer conjugates them, so an entry must have a distinct
third-person form — the spelling rules cover the list and only *have* is irregular —
and must not be phrasal, because the renderer would inflect the wrong half of *give
up*.

Being a lemma is the rule that had to be enforced rather than asserted. *went* sat in
the list until the participles landed and it started rendering *wented*; before that
it had been quietly producing *wents*. The guard is a denylist of inflected forms,
because there is no rule to apply — a past tense is an ordinary English word, and only
a dictionary knows it is not also a base verb. Most of it is read off the participle
table the renderer already carries; what is written out is the strong verbs, whose
past tense is a third form distinct from both, and four exceptions that are somebody
else's past tense and base verbs in their own right: *bore a hole*, *found a company*,
*lay it down*, *saw a plank*. A verb that is its own participle — *cut*, *put*, *read*
— is never in question, so it needs no exception.

**Adjectives** exclude `-ingly` words, which are always adverbs and never anything
else. **Adverbs** exclude adjectives and nouns. The lists were screened against each
other when they were padded: eight adjectives and a noun came out of the adverb list,
and two nouns out of the verbs.

**The size is the constraint, not the vocabulary.** 1296 is 6⁴, so a content slot is
four dice with no reroll at the normalized floor and five with none at full mixed
case. That means a word enters only by displacing another. When the six baseline
phrases needed thirteen words the lists did not carry — *aunt*, *camel*, *college*,
*corner*, *eye*, *fortune*, *maple*, *mother*, *noise*, *fiscal*, *silver*,
*soft-spoken*, *watchful* — thirteen obscure entries went out to make room
(*xebec*, *windlass*, *lariat*, *quotient*, *nautilus*, *udder*, *yardarm*,
*lozenge*, *iceboat*, *cadenced*, *dockside*, *gabled*, *nettled*). Appending them
instead would have gained 0.014 bits and cost the dice-clean property outright: a
content slot would have gone to five dice with a sixteen percent reroll rate.

Where entries were added rather than swapped, they were chosen to hold the existing
distribution of first letters and to spread within each letter rather than cluster
at its start. That is a cosmetic rule with one real consequence — a list that
clusters is a list somebody notices, and an alphabetical draw should look like the
language, not like the padding.

### Mass nouns

216 words as written and 432 once cased, so four dice. They exist because making the
noun list countable dropped 134 uncountable words, and the phrases that wanted them —
*fiscal responsibility begins at youth* — are among the more memorable the generator
builds. Rather than lose them, they became a slot with its own grammar: a mass noun is never pluralized and
never takes a determiner, so it never meets the rule that got it dropped.

### Proper nouns

1296 names across five categories — countries, cities, landmarks, institutions,
historical figures. Each entry is `(name, number)`, tagged by hand rather than read
off the spelling, because the spelling lies in both directions: *the Great Smoky
Mountains* takes a plural verb and *the Netherlands* a singular one. 34 entries are
plural. 236 begin with *the*, because the determiner is part of the name — *the
Hague* needs it, *Tokyo* refuses it, and nothing in the spelling says which, so the
article slot could not supply it.

Names run one to six words and average 1.84: 444 are a single word, 655 two, 164
three, 30 four, two five, and one — *the Democratic Republic of the Congo* — six.
Length buys nothing. A name is one draw from 1296 however long it is, so *Tokyo* and
*the Great Smoky Mountains* are worth exactly the same.

**The judgment call worth recording:** entries were biased toward the globally
recognizable, and the list is **not** region-neutral. A reader in one country will
find more of it memorable than a reader in another. That affects the memorability
claim this project is built on; it leaves the entropy claim untouched, because 1296
names are 1296 names whether or not you have heard of them.

### Determiners and prepositions

The article list is not only articles. It holds 26 determiners, of which 25 are drawn
and 36 are entries, because most of them work with either number and are stored once
for each; the arithmetic is under "Where the entropy comes from". The selection rule
is that a determiner earns its place by forcing a number — six are singular-only
(*a*, *another*, *each*, *every*, *that*, *this*), eight plural-only (*all*, *both*,
*few*, *many*, *more*, *several*, *these*, *those*), and the eleven that remain work
either way.

Prepositions are 60 and cost the largest reroll of any list: three dice reach 216,
which is three rolls for each of 180 outcomes and 36 thrown away. The closed classes
reroll too, but only off the end of two dice — four rolls in 36 for a list of eight,
one for a list of seven.

Neither list is padded to a dice-clean size. English has neither 36 usable singular
determiners nor 216 prepositions worth using, and a list padded to a size is a list
holding words nobody would pick. The sampler takes any size; the reroll is the
cheaper price.

### Day names

**The rule.** The days on a United States calendar, in four groups:

- the seven weekdays;
- the eleven federal holidays, `New Years Day` through `Christmas Day`;
- four of those again, under the name people more often say: `Christmas`,
  `Thanksgiving`, `MLK Day` and `the Fourth of July`;
- fourteen more that most American readers would know by name, such as `Halloween`,
  `Easter`, `Good Friday` and `New Years Eve`.

Familiarity is the test for the last group, because the slot exists to be remembered.
That keeps out `Holy Saturday` and `Flag Day`.

**Entries are names, not dates.** `Christmas` and `Christmas Day` are two entries, as are
`Saint Patricks Day` and `St Patricks Day`, and `Columbus Day` and `Indigenous Peoples
Day`. They render differently, so each is a separate draw and the count holds. The cost
is in recall: a reader who draws one has to remember which form it was.

**It leans on one country, deliberately.** A reader elsewhere will find some of these
unfamiliar. That is a cost in memorability and not in entropy: 36 names are 36 names,
whoever knows them.

**No apostrophe.** No list holds a mark a user has to type, so the entry is
`New Years Eve`. A phrase typed as `New Year's Eve` reads back as the same name; see
[Apostrophes](#apostrophes).

**One draw, one chunk, several words.** Twelve are a single word: the weekdays,
`Christmas`, `Easter`, `Halloween`, `Juneteenth` and `Thanksgiving`. The longest,
`Martin Luther King Day` and `the Fourth of July`, are four. The default draw and
`--shape aunt` use all 36, so a phrase can run longer than its slots. `--words N`
promises a count, so it draws from the twelve that are one word. A name that takes a
determiner carries it, as the proper nouns do.

**The size is for the dice, not for the bits.** Thirty-six entries is two dice and no
reroll. The names are there for variety: no list of holidays could make the slot pay
for its chunk; see [How a length is planned](#how-a-length-is-planned).

They are stored capitalized, as English writes them, and carry no case bit for the same
reason proper nouns do not: a lowercase *tuesday* would be the odd form, not the marked
one.

### The closed classes

Conjunctions and copulas hold eight each, subordinators eight, pronouns seven. There is no selection rule for these, which is the point — the list is the
class. Copulas are stored as lemmas and agree with their subject: *be* renders as
*is* or *are* and the rest take the ordinary third-person *-s*.

Three further slots own no list at all. `bare_noun` and `bare_plural` borrow the
nouns and `imperative` borrows the verbs, so a noun phrase can stand without a
determiner and a verb can open a sentence unconjugated.

### Provenance

Every list was written for this project. The four content lists came first, and
they came by hand: adjective, adverb, noun and verb were populated entry by entry in
December 2023 — 1158, 513, 1019 and 733 words — before there was a sampler to draw
them, and they held those sizes until the rewrite.

The diceware rewrite expanded them rather than replacing them. Nothing was imported
to reach 1296; the additions were written the same way the originals were. What
followed was customization, and it is all in the history, in order: padded to 1296 entries each;
cut down to single-word entries — *mess up*, *due to* and *according to* were the
only three carrying a space; stripped of the 197 noun entries that were not countable
singulars; and finally thirteen entries swapped out for baseline vocabulary.
The source history of `_nouns.py` and its siblings is the record.

The lists the rewrite added — mass nouns, proper nouns, conjunctions, copulas,
subordinators, day names — were written here too, and the commits that introduced them
describe how.

On licensing, then, there is nothing owing. No list derives from EFF's wordlists,
from Diceware's, or from a frequency corpus, and none carries a third-party notice
because none is owed one. The sizes coincide with theirs — EFF's short list is also
1296 words — because both count in powers of six, not because either was taken from
the other. The whole vocabulary is the author's own work, and the MIT
license on it is the only one that applies.

### What is enforced

Most of the rules above are tests rather than good intentions:

| rule | where |
|---|---|
| four content lists hold exactly 1296 | `WordLists.test_content_lists_are_dice_clean` |
| mass nouns hold exactly 216 | `NewSlots.test_mass_list_is_dice_clean` |
| no duplicates in any source list | `WordLists.test_source_lists_have_no_duplicates` |
| every entry lowercase, one word, hyphens only | `WordLists.test_words_are_lowercase`, `test_no_entry_carries_a_space` |
| no pronouns or determiners among the nouns | `WordLists.test_nouns_are_not_pronouns_or_determiners` |
| no plural-only nouns | `WordLists.test_no_noun_is_already_plural` |
| every noun pluralizes to a real word | `Pluralization.test_every_noun_pluralizes_to_a_word` |
| no `-ingly` adverb in the adjective list | `WordLists.test_no_adjective_is_adverb_only` |
| every verb has a distinct third-person form | `Conjugation.test_every_verb_conjugates_to_a_distinct_form` |
| no phrasal verb in the list | `Conjugation.test_no_verb_in_the_list_is_phrasal` |
| every verb is a base form, not a past tense | `BaseForms.test_no_verb_in_the_list_is_an_inflected_form` |
| the denylist carries no exception it does not need | `BaseForms.test_every_exception_is_an_inflected_form_that_is_also_a_base_verb` |
| every day name is words, letters only | `ProperNounSlots.test_every_day_name_is_words_a_reader_can_type` |
| mass nouns stay bare and singular | `NewSlots.test_mass_and_day_stay_bare_and_singular` |
| the sizes quoted above | `DocumentedFigures.test_the_readme_quotes_the_list_sizes` |
| every list reaches the audit tool | `WordLists.test_the_audit_covers_every_list` |
| American spelling, in the lists and in the prose | `AmericanSpelling.test_the_word_lists_are_american_too`, `test_no_british_spelling_survives_in_prose` |
| every phrase the generator builds reads back whole | `Verification.test_every_phrase_the_generator_builds_reads_back_whole` |
| no phrase is priced above what it was drawn for | `Verification.test_no_phrase_is_priced_above_what_it_was_drawn_for` |
| an apostrophe never turns one word into another | `Apostrophes.test_a_contraction_outside_the_table_is_not_stripped_into_a_word` |
| a contracted phrase is priced as the phrase written out | `Apostrophes.test_contracting_a_generated_phrase_does_not_change_its_price` |
| the ceiling is never printed without its caveat | `VerifyCli.test_the_figure_is_never_printed_without_its_ceiling` |

Spelling is American throughout — the word lists, the README, the code and its
comments. The check is a denylist rather than a rule, because there is no rule: `-ise`
is right in *surprise* and wrong in the `-ize` verbs, and only a dictionary knows
which. It holds the forms that were actually in the project rather than guessing at
ones nobody has written, and it reads its own file too, so the list is built from the
American spellings rather than written out.

What is not enforced is the part that needs a reader: whether a noun is a word
anybody would want to remember, whether the proper nouns are recognizable outside
one hemisphere, whether an adverb earns its place. Those are review, not assertion.

`tools/audit_wordlists.py` reports all thirteen: size, entropy, duplicates, multiword
and miscased entries, and — for the seven that are pinned to a size — how far each sits
from the next dice-clean one. For the six English decides the length of it reports
the reroll rate instead, because the distance to 216 is not a shortfall there.

## Other generators

Several packages on PyPI cover neighboring ground, and one of them may fit better:

| package | what it makes |
|---|---|
| [`diceware`](https://pypi.org/project/diceware/), [`xkcdpass`](https://pypi.org/project/xkcdpass/) | words drawn at random, with no sentence around them |
| [`betterpassphrase`](https://pypi.org/project/betterpassphrase/) | grammatical phrases built from parts of speech |
| [`lesspass`](https://pypi.org/project/lesspass/), [`derivepassphrase`](https://pypi.org/project/derivepassphrase/) | a password for each site, derived from a master secret |

This one draws a sentence, can derive it from a secret and rotate it by date, and
prints what each phrase is worth.

## Known gaps

Recorded as issues rather than left in the margins:

| | |
|---|---|
| [issue #18](https://github.com/ncarsner/passphrase-cipher/issues/18) | Mixed case at 50/50 is visual noise, not distinctiveness |

Three baselines cannot be reproduced at all, and not for want of grammar. `hope`
turns on a part-of-speech pun, `camels` on alliteration, `aunt` on narrative. All
three work by correlating word choices, which is exactly what destroys entropy. The
generator borrows their skeletons, not their wit.

## Development

The tests and `tools/` are in the source repository rather than the package. From its
root, `uv run sentenceware` runs the working copy and this runs the suite:

```
uv run python -m unittest discover -s tests
```

`uv` is the project manager, `hatchling` builds the package, and the one locked
dependency, `codespell`, is a development tool. The suite runs on every pull request
against Python 3.11 through 3.14, with the lockfile, the packaged command and American
spelling checked beside it. A pull request merges only once all of them pass.
