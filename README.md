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

Options:

- `--rotate day|hour` — how often the date key advances, and with it the phrase
- `--bits N` — minimum entropy target, default 77.5 (six-word EFF diceware parity)
- `--count N` — several phrases at once, random mode only
- `--at ISO` — generate for another moment
- `--quiet` — phrase only

## Where the entropy comes from

The date is public. Anything derived from it is known to an attacker, so it carries
no entropy and is not counted: it selects which sentence structure is used, nothing
more. Every word is then drawn uniformly from its list by rejection sampling over
`secrets` (random mode) or an HMAC-SHA256 stream keyed by the secret (derived mode).
Entropy is the sum of `log2(list size)` across the slots, and the structures shipped
here run from 63 to 93 bits.

Determiners that only agree with plural nouns are dropped from the article pool, and
`a` is rendered as `an` where it precedes a vowel — a spelling rule, not a choice, so
it costs nothing.

## Word lists

`tools/audit_wordlists.py` reports each list's size, its entropy, duplicates and
multiword entries, and how many words it is short of the next dice-clean size
(36, 216, 1296, 7776). Padding the lists raises the per-slot yield; the generator
works at any size.

## Tests

```
python -m unittest discover -s tests
```
