# sentenceware

Passphrases that read as sentences, with a measure of how hard each one is to guess.

```
$ uvx sentenceware

structure  article-adjective-noun-adverb-verb-article-adjective-noun-preposition-article-noun
           1 of 18 possible sentence shapes, which adds 4.17 bits
entropy    105.0 bits (very strong); 627,541,245,630 years to guess at a trillion tries a second
           98.0 bits (strong) if the site ignores capitals
Both Brown wickers determinedly Meet his past Rudders within their clamps
```

The words and the sentence shape are picked at random, so the strength shown is counted
rather than estimated. The last line is the passphrase. Capitals inside it are part of
it: type them as shown.

## Install

`uvx sentenceware` runs it without installing anything. To keep the command, use any one
of these, and drop the `uvx` from the examples below:

```
uv tool install sentenceware
pipx install sentenceware
pip install sentenceware
```

It needs Python 3.11 or later and nothing else.

## Choosing a length

```
uvx sentenceware --words 13
```

Thirteen words is a good balance of strength and memory: about seven words that carry
meaning, held together by small ones like *the* and *of*. Without `--words`, the length
varies, and every phrase has at least 77.5 bits, about the strength of six diceware words.

| `--words` | bits | bits if the site ignores capitals |
|---|---|---|
| 8 | 73.4 | 69.4 |
| 10 | 90.9 | 84.9 |
| **13** | **114.1** | **107.1** |

Each extra bit doubles the work of guessing. For comparison, 16 random characters from a
password manager are 105.1 bits.

## The same phrase again, without storing it

```
PASSPHRASE_SECRET=... uvx sentenceware --mode derived --label mail
```

Derived mode makes a phrase from a secret you keep, a label and the date. The same three
always give the same phrase, so it can be made again instead of written down. Leave out
the environment variable and it asks for the secret without showing it.

- **A new phrase every day**, unless you say otherwise: `--rotate week` or `--rotate hour`.
  To get back an earlier one, give its date: `--at 2026-09-10`.
- **The secret has to be strong.** Anybody who guesses it can make every phrase you derive
  from it, whatever strength is shown.
- **Pin the version.** A release that changes the word lists or the sentence shapes can
  change every derived phrase, so for one you depend on, use
  `uvx sentenceware@0.2.0`.

## With dice

```
uvx sentenceware --mode dice
```

Dice mode asks for rolls of ordinary six-sided dice and looks the words up for you, so
nothing is left to the computer's random numbers:

```
structure: roll 2 dice > 11
article: roll 2 dice > 11
adjective: roll 5 dice > 11111
...
```

## Checking a phrase of your own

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

The result is an upper limit. A low figure proves a phrase weak, but a high one proves
nothing, because people choose words in ways an attacker can predict. For a phrase you
mean to use, leave out the `echo` and type it when asked, so it stays out of your shell
history.

## Named shapes

`--shape NAME` models the phrase on an example somebody found memorable, and `--shapes`
lists them all:

```
shape    words   bits  example
signal      10  144.8  believe in the power of the signal of the noise
aunt        13  106.4  your aunt planted silver maples in a corner of her garden on tuesday
petty        8  103.5  petty still is the watchful eye of mother
...
answer       9   44.2  the answer key is the answer is the key

bits is the strength of the phrase --shape prints, which can run longer than its example
```

## All the options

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

Using one of these three in another mode is an error, and so is a `--bits` that nothing can
reach.

## Other generators

Several packages on PyPI cover neighboring ground, and one of them may fit better:

| package | what it makes |
|---|---|
| [`diceware`](https://pypi.org/project/diceware/), [`xkcdpass`](https://pypi.org/project/xkcdpass/) | words drawn at random, with no sentence around them |
| [`betterpassphrase`](https://pypi.org/project/betterpassphrase/) | grammatical phrases built from parts of speech |
| [`lesspass`](https://pypi.org/project/lesspass/), [`derivepassphrase`](https://pypi.org/project/derivepassphrase/) | a password for each site, derived from a master secret |

This one draws a sentence, can derive it from a secret and rotate it by date, and
prints what each phrase is worth.

## More

[How sentenceware works](https://github.com/ncarsner/passphrase-cipher/blob/main/docs/design.md)
covers how strength is counted, how the sentences are built and where the words come from.
Released under the MIT license.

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
