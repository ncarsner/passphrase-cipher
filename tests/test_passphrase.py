import sys
import unittest
from collections import Counter
from datetime import datetime
from math import log2
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import derive
import entropy
import functions
import grammar
import main


class SpelledValues(unittest.TestCase):
    def test_covers_zero_through_ninety_nine(self):
        for value in range(100):
            self.assertTrue(functions.spelled_out_value(value))

    def test_compound_values(self):
        self.assertEqual(functions.spelled_out_value(42), "forty two")
        self.assertEqual(functions.spelled_out_value(20), "twenty")

    def test_rejects_out_of_range(self):
        with self.assertRaises(ValueError):
            functions.spelled_out_value(100)


class DateKey(unittest.TestCase):
    def test_offset_follows_hour(self):
        self.assertEqual(functions.get_offset(datetime(2026, 9, 10, 0)), 0)
        self.assertEqual(functions.get_offset(datetime(2026, 9, 10, 1)), 1)
        self.assertEqual(functions.get_offset(datetime(2026, 9, 10, 2)), -1)

    def test_key_is_stable_for_a_moment(self):
        when = datetime(2026, 9, 10, 14, 30)
        self.assertEqual(functions.date_key(when), functions.date_key(when))

    def test_hour_granularity_adds_parts(self):
        when = datetime(2026, 9, 10, 14, 30)
        self.assertGreater(
            len(functions.date_key(when, "hour").split()),
            len(functions.date_key(when, "day").split()),
        )

    def test_rejects_unknown_granularity(self):
        with self.assertRaises(ValueError):
            functions.date_key(datetime(2026, 9, 10), "minute")


class Sampling(unittest.TestCase):
    def test_stays_in_range(self):
        stream = derive.RandomStream()
        for bound in (2, 17, 60, 1019):
            for _ in range(200):
                self.assertLess(derive.uniform_below(stream, bound), bound)

    def test_single_option_costs_nothing(self):
        self.assertEqual(derive.uniform_below(derive.RandomStream(), 1), 0)

    def test_rejects_empty_bound(self):
        with self.assertRaises(ValueError):
            derive.uniform_below(derive.RandomStream(), 0)

    def test_distribution_is_flat(self):
        stream = derive.RandomStream()
        bound = 60
        draws = Counter(derive.uniform_below(stream, bound) for _ in range(60000))
        expected = 60000 / bound
        chi_square = sum((draws[i] - expected) ** 2 / expected for i in range(bound))
        self.assertLess(chi_square, 100)


class Derivation(unittest.TestCase):
    def setUp(self):
        self.context = derive.context_string("thursday september ten twenty six", "mail")

    def test_same_inputs_repeat(self):
        first = derive.KeyStream("hunter2", self.context).read(64)
        second = derive.KeyStream("hunter2", self.context).read(64)
        self.assertEqual(first, second)

    def test_secret_changes_output(self):
        first = derive.KeyStream("hunter2", self.context).read(64)
        second = derive.KeyStream("hunter3", self.context).read(64)
        self.assertNotEqual(first, second)

    def test_label_changes_output(self):
        other = derive.context_string("thursday september ten twenty six", "bank")
        self.assertNotEqual(
            derive.KeyStream("hunter2", self.context).read(64),
            derive.KeyStream("hunter2", other).read(64),
        )

    def test_reads_span_block_boundaries(self):
        whole = derive.KeyStream("hunter2", self.context).read(100)
        stream = derive.KeyStream("hunter2", self.context)
        pieces = b"".join(stream.read(n) for n in (7, 33, 60))
        self.assertEqual(whole, pieces)

    def test_rejects_empty_secret(self):
        with self.assertRaises(ValueError):
            derive.KeyStream("", self.context)


class Grammar(unittest.TestCase):
    def setUp(self):
        self.pools = grammar.build_pools()

    def test_pools_are_deduplicated(self):
        for name, words in self.pools.items():
            self.assertEqual(len(words), len(set(words)), name)

    def test_articles_are_singular(self):
        for word in grammar.PLURAL_ONLY:
            self.assertNotIn(word, self.pools["article"])

    def test_structures_use_known_slots(self):
        for structure in grammar.STRUCTURES:
            for slot in structure:
                self.assertIn(slot, self.pools)

    def test_default_target_is_reachable(self):
        eligible = grammar.eligible_structures(self.pools, main.DEFAULT_TARGET_BITS)
        self.assertGreater(len(eligible), 1)
        for structure in eligible:
            self.assertGreaterEqual(
                grammar.structure_bits(structure, self.pools), main.DEFAULT_TARGET_BITS
            )

    def test_impossible_target_falls_back(self):
        self.assertEqual(grammar.eligible_structures(self.pools, 500), grammar.STRUCTURES)

    def test_structure_is_a_function_of_the_date(self):
        key = "thursday september ten twenty six"
        self.assertEqual(
            grammar.structure_for(key, self.pools, 77.5),
            grammar.structure_for(key, self.pools, 77.5),
        )

    def test_article_agreement(self):
        self.assertEqual(grammar.render(["a", "apple"]), "an apple")
        self.assertEqual(grammar.render(["a", "pear"]), "a pear")
        self.assertEqual(grammar.render(["the", "apple"]), "the apple")

    def test_composed_words_come_from_their_slots(self):
        structure = grammar.STRUCTURES[0]
        words = grammar.compose(structure, self.pools, derive.RandomStream())
        self.assertEqual(len(words), len(structure))
        for slot, word in zip(structure, words):
            self.assertIn(word, self.pools[slot])


class WordLists(unittest.TestCase):
    DICE_CLEAN = ("adjective", "adverb", "noun", "verb")

    def setUp(self):
        self.pools = grammar.build_pools()

    def test_content_lists_are_dice_clean(self):
        for name in self.DICE_CLEAN:
            self.assertEqual(len(self.pools[name]), 6 ** 4, name)

    def test_source_lists_have_no_duplicates(self):
        import _adjectives, _adverbs, _articles, _nouns, _prepositions, _verbs

        sources = {
            "adjective": _adjectives.adjective,
            "adverb": _adverbs.adverb,
            "article": _articles.article,
            "noun": _nouns.noun,
            "preposition": _prepositions.preposition,
            "verb": _verbs.verb,
        }
        for name, words in sources.items():
            repeats = sorted({w for w in words if words.count(w) > 1})
            self.assertEqual(repeats, [], f"{name}: {repeats}")

    def test_words_are_lowercase(self):
        for name, words in self.pools.items():
            for word in words:
                self.assertEqual(word, word.lower(), f"{name}: {word}")
                self.assertRegex(word, r"^[a-z]+(?:[ -][a-z]+)*$", f"{name}: {word}")

    def test_content_slots_carry_four_dice(self):
        for name in self.DICE_CLEAN:
            self.assertAlmostEqual(entropy.bits_for([len(self.pools[name])]), log2(6 ** 4))


class Entropy(unittest.TestCase):
    def test_single_option_slots_are_free(self):
        self.assertEqual(entropy.bits_for([1, 1, 1]), 0)

    def test_bits_add_up(self):
        self.assertAlmostEqual(entropy.bits_for([1024, 1024]), 20)

    def test_bands(self):
        self.assertEqual(entropy.strength(0), "trivial")
        self.assertEqual(entropy.strength(78), "strong")
        self.assertEqual(entropy.strength(200), "excessive")


class Cli(unittest.TestCase):
    def test_derived_mode_repeats(self):
        argv = ["--mode", "derived", "--label", "mail", "--at", "2026-09-10T14:30", "--quiet"]
        import io
        from contextlib import redirect_stdout

        os_environ_backup = main.os.environ.get(main.SECRET_ENV)
        main.os.environ[main.SECRET_ENV] = "hunter2"
        try:
            outputs = []
            for _ in range(2):
                buffer = io.StringIO()
                with redirect_stdout(buffer):
                    main.main(argv)
                outputs.append(buffer.getvalue())
        finally:
            if os_environ_backup is None:
                del main.os.environ[main.SECRET_ENV]
            else:
                main.os.environ[main.SECRET_ENV] = os_environ_backup
        self.assertEqual(outputs[0], outputs[1])
        self.assertTrue(outputs[0].strip())


if __name__ == "__main__":
    unittest.main()
