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
tissue: nearly free to remember, and not free at all in entropy. A phrase built to
exploit that carries more bits per unit of memory than a longer one built of content
words alone.

`tools/shape_report.py` measures the shipped shapes against the phrases they were
drawn from:

| shape | words | chunks | bits | bits/chunk |
|---|---|---|---|---|
| answer | 9 | 2 | 42.2 | 21.1 |
| signal | 10 | 4 | 74.6 | 18.6 |
| hope | 13 | 5 | 70.8 | 14.2 |
| aunt | 13 | 7 | 98.1 | 14.0 |
| petty | 8 | 5 | 65.8 | 13.2 |
| vessels | 7 | 4 | 50.7 | 12.7 |
| fiscal | 13 | 8 | 96.1 | 12.0 |
| camels | 6 | 6 | 59.5 | 9.9 |

A repeated prepositional phrase is the best trade in the table: `of the ___` costs one
chunk and carries 21.4 bits. A slot written `=3` echoes whatever was rendered at
position 3 — it draws no word, so it carries no entropy and adds no chunk, but the
determiner and copula framing it are rolled fresh. That is why `the answer key is the
answer is the key` leads on bits per chunk: each `is the ___` adds 8.2 bits to a phrase
the reader still holds as two words.

Duplicates are never suppressed. Independent draws are the baseline; forbidding a
repeat would sample without replacement and carry marginally fewer bits, not more.

Four lists serve these shapes: 216 mass nouns, 8 conjunctions, 8 copulas and the 7
weekdays. Mass nouns are never pluralised and never take a determiner; copulas are
stored as lemmas and agree with their subject; an imperative verb keeps its base form.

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
