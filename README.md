# passphrase-cipher
#### an experiment in generating access protocols rooted in time and oriented around language.

Passphrases are assembled from part-of-speech word lists by uniform, diceware-style
sampling. The date sets the shape of the sentence; a secret sets the words.

## Usage

Standard library only. No install step.

```
python main.py
```

Draws fresh entropy and prints a phrase, with the date key, sentence structure and
entropy estimate on stderr.

```
PASSPHRASE_SECRET=... python main.py --mode derived --label mail
```

Derived mode reproduces the same phrase for the same secret, label and date, so a
phrase can be regenerated instead of stored. Without the environment variable the
secret is prompted for.

```
python main.py --mode dice
```

Dice mode reads physical rolls from stdin, prompting for each slot. Nothing is
generated: the words come from the dice on the table.

Options:

- `--rotate day|hour` — how often the date key advances, and with it the phrase
- `--bits N` — minimum entropy target, default 77.5 (six-word EFF diceware parity)
- `--count N` — several phrases at once, random mode only
- `--words N` — build a phrase of exactly N words instead of letting the date pick a
  shape; any length from two words up
- `--at ISO` — generate for another moment
- `--quiet` — phrase only

## How long a phrase should be

Length is bounded by recall, not by entropy. Recall holds about seven chunks, where a
chunk is one content word; determiners and prepositions ride along nearly free. So
the useful setting is the longest phrase that still fits seven chunks, not the
longest phrase you can bear to type.

| `--words` | chunks | bits | strength | |
|---|---|---|---|---|
| 8 | 5 | 67.9 | adequate | short of diceware parity |
| 10 | 6 | 83.5 | strong | |
| 12 | 7 | 99.7 | strong | budget reached |
| **13** | **7** | **104.9** | **very strong** | **budget spent, recommended** |
| 14 | 8 | 115.2 | very strong | over budget for most readers |
| 17 | 9 | 136.6 | excessive | the outer edge of seven plus two |

`--words 13` is the setting to reach for. It is the longest phrase that still costs
seven chunks, and the fourteenth word is where the cost starts being paid in memory
rather than in connective tissue. Below eight words the phrase is not worth
memorising; above seventeen nobody will.


## The offset day

The date that goes into the key is not always today. The hour of use decides which
day qualifies:

| hour mod 3 | day used |
|---|---|
| 0 | today |
| 1 | tomorrow |
| 2 | yesterday |

So the key rotates every hour through three dates rather than changing once at
midnight, and the day a phrase was made is not the day it names. This costs nothing
and buys nothing in entropy — the hour is as public as the date — but it is what
gives the key its rhythm, and it is reproducible by anyone who knows the scheme and
the hour.

## Where the entropy comes from

The date is public. Anything derived from it is known to an attacker, so it carries
no entropy and is not counted: it selects which sentence structure is used, nothing
more. Every word is then drawn uniformly from its list by rejection sampling over
`secrets` (random mode) or an HMAC-SHA256 stream keyed by the secret (derived mode).
Entropy is the sum of `log2(list size)` across the slots. The structures shipped here
run from 68 to 100 bits, and `--words` builds one of any length on the same terms —
every slot keeps its full list, so a phrase of N words is worth exactly what those N
slots carry.

Nouns and verbs are stored in one form and inflected when rendered: `a` becomes `an`
before a vowel, a noun takes its plural when its determiner is plural, and a verb
agrees with the number of its subject. These are spelling rules applied to a word
already chosen, not choices of their own, so they cost nothing.

Number comes from the determiner. Each of the 26 determiners is tagged with the
number it forces — `a` and `every` are singular, `these` and `many` are plural, and
the eleven that work either way appear once for each. That makes 36 entries in the
article slot: two dice, no rerolls, 5.17 bits.

## Rolling by hand

Each slot names how many dice to roll. Four dice cover a content list exactly.
Articles and prepositions are shorter than a power of six, so their rolls fold onto
the list and the tail is rerolled — 2 outcomes in 36 for articles, 36 in 216 for
prepositions. Every word stays equally likely.

`tools/dice_table.py` prints the roll-to-word table for a list, or for all of them,
in columns meant for paper:

```
python tools/dice_table.py article
python tools/dice_table.py noun --columns 6 > nouns.txt
```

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

So shapes rank on total bits, filtered by the budget:

| shape | words | chunks | bits | strength | fits 7 |
|---|---|---|---|---|---|
| aunt | 13 | 7 | 98.1 | strong | yes |
| fiscal | 13 | 8 | 96.1 | strong | no, +1 |
| signal | 10 | 4 | 74.6 | adequate | yes |
| hope | 13 | 5 | 70.8 | adequate | yes |
| petty | 8 | 5 | 65.8 | adequate | yes |
| camels | 6 | 6 | 59.5 | weak | yes |
| vessels | 7 | 4 | 50.7 | weak | yes |
| answer | 9 | 2 | 42.2 | weak | yes |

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
| aunt | 13 | 7 | 98.1 | strong |
| petty | 12 | 7 | 97.5 | strong |
| fiscal | 13 | 8 | 96.1 | strong |
| hope | 17 | 7 | 94.5 | strong |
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
frames that ask nothing. Capitalisation is the same trade and worse: one bit per
word, every one riding on an exact keystroke.

`tools/shape_report.py` prints all three tables, plus each baseline phrase beside a
phrase the generator produced in its shape:

```
python tools/shape_report.py
python tools/shape_report.py --budget 9
```

Four lists serve these shapes: 216 mass nouns, 8 conjunctions, 8 copulas and the 7
weekdays. Mass nouns are never pluralised and never take a determiner; copulas are
stored as lemmas and agree with their subject, including `i am`; an imperative verb
keeps its base form.

## Word lists

The four content lists — adjective, adverb, noun, verb — hold 1296 words each, so a
slot is four dice and 10.34 bits, and a phrase can be rolled by hand as readily as
generated. The article slot holds 36 tagged determiners, also dice-clean. Only
prepositions (60) are not: English does not supply 216 worth using, and the sampler
handles any list size correctly.

Nouns are countable singulars, so every one of them can take a plural.

`tools/audit_wordlists.py` reports each list's size, its entropy, duplicates and
multiword entries, and how far it sits from the next dice-clean size.

## Tests

```
python -m unittest discover -s tests
```

The suite runs on push and on every pull request against Python 3.9, 3.11 and
3.13. There is nothing to install.
