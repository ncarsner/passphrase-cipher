import io
import os
import re
import string
import sys
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta
from math import log2
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sentenceware import affix, derive, dice, entropy, functions, grammar, main, verify


SPELLED = {3: "three", 9: "nine"}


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
    def test_the_key_names_the_day_it_was_made(self):
        when = datetime(2026, 9, 10, 14, 30)
        self.assertIn("thursday", functions.date_key(when))
        self.assertIn("ten", functions.date_key(when))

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

    def test_the_key_schedule_is_fixed(self):
        """Bytes from before the project was renamed. DOMAIN still carries the old name.

        If this fails, every phrase anybody has derived has become unreachable.
        """
        self.assertEqual(derive.KeyStream("hunter2", "ctx").read(16).hex(),
                         "2a231899c98332261fc184328c423bee")


class Grammar(unittest.TestCase):
    def setUp(self):
        self.pools = grammar.build_pools()

    def test_pools_are_deduplicated(self):
        for name, words in self.pools.items():
            self.assertEqual(len(words), len(set(words)), name)

    def test_determiners_carry_a_number(self):
        for entry in self.pools["article"]:
            word, number = entry
            self.assertIn(number, (grammar.SINGULAR, grammar.PLURAL))
            if word in grammar.SINGULAR_ONLY:
                self.assertEqual(number, grammar.SINGULAR, word)
            if word in grammar.PLURAL_ONLY:
                self.assertEqual(number, grammar.PLURAL, word)

    def test_flexible_determiners_appear_for_both_numbers(self):
        by_word = {}
        for word, number in self.pools["article"]:
            by_word.setdefault(word, set()).add(number)
        self.assertEqual(by_word["the"], {grammar.SINGULAR, grammar.PLURAL})
        self.assertEqual(by_word["a"], {grammar.SINGULAR})
        self.assertEqual(by_word["these"], {grammar.PLURAL})

    def test_an_is_never_a_choice(self):
        self.assertNotIn("an", [word for word, _ in self.pools["article"]])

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

    def test_any_length_builds_a_sentence(self):
        for length in range(grammar.MINIMUM, 25):
            structure = grammar.structure_of_length(length)
            self.assertEqual(grammar.word_count(structure), length)
            for slot in structure:
                self.assertIn(grammar.base_slot(slot), self.pools)

    def test_every_built_structure_has_a_subject_before_its_predicate(self):
        """An imperative is the one exception: it is a sentence with the subject left out.

        The predicate is a verb or a copula, since "the key is the answer" is as much
        a sentence as "the key opens the answer", and the planner builds both.
        """
        for length in range(grammar.MINIMUM, 25):
            structure = grammar.structure_of_length(length)
            if structure[0] == "imperative":
                self.assertNotIn("verb", structure, f"--words {length}")
                continue
            predicates = [index for index, slot in enumerate(structure)
                          if slot in ("verb", "copula")]
            self.assertTrue(predicates, f"--words {length}")
            subjects = [index for index, slot in enumerate(structure)
                        if grammar.base_slot(slot) in grammar.NOMINAL or slot == "pronoun"]
            self.assertTrue(subjects, f"--words {length}")
            self.assertLess(subjects[0], predicates[0], f"--words {length}")

    def test_built_structures_keep_full_pools(self):
        """The one bit a built phrase gives up is the sentence capital, openly.

        A phrase opening on a content word cannot show a drawn capital there, since
        the reader cannot tell the dice from the full stop before it, so that slot
        draws one case. Every other slot draws its whole list, at every length.
        """
        for length in range(grammar.MINIMUM, 25):
            structure = grammar.structure_of_length(length)
            free = sum(entropy.bits_for([len(grammar.drawn_from(s, self.pools))])
                       for s in structure)
            given_up = free - grammar.structure_bits(structure, self.pools)
            self.assertAlmostEqual(given_up, 1.0 if structure[0] in grammar.CASED else 0.0,
                                   msg=f"--words {length}")

    def test_too_short_is_refused(self):
        with self.assertRaises(ValueError):
            grammar.structure_of_length(grammar.MINIMUM - 1)

    def test_an_impossible_target_is_refused_rather_than_missed(self):
        """It used to fall back to every shape, the weakest at 44 bits among them."""
        strongest = max(grammar.structure_bits(structure, self.pools)
                        for structure in grammar.candidate_structures())
        self.assertTrue(grammar.eligible_structures(self.pools, strongest))
        with self.assertRaises(ValueError):
            grammar.eligible_structures(self.pools, strongest + 0.1)

    def test_a_drawn_structure_is_eligible(self):
        stream = derive.RandomStream()
        candidates = grammar.eligible_structures(self.pools, 77.5)
        for _ in range(50):
            self.assertIn(grammar.choose_structure(stream, self.pools, 77.5), candidates)

    def test_the_same_stream_draws_the_same_structure(self):
        context = derive.context_string("thursday september ten twenty six", "mail")
        first = grammar.choose_structure(derive.KeyStream("hunter2", context), self.pools, 77.5)
        second = grammar.choose_structure(derive.KeyStream("hunter2", context), self.pools, 77.5)
        self.assertEqual(first, second)

    def test_a_different_secret_can_draw_a_different_structure(self):
        context = derive.context_string("thursday september ten twenty six", "mail")
        drawn = {grammar.choose_structure(derive.KeyStream(f"secret{n}", context),
                                          self.pools, 77.5) for n in range(40)}
        self.assertGreater(len(drawn), 1)

    def test_selection_bits_is_the_eligible_count(self):
        for target in (0, 60, 77.5, 100):
            count = len(grammar.eligible_structures(self.pools, target))
            self.assertAlmostEqual(grammar.selection_bits(self.pools, target), log2(count))

    def test_the_structure_is_no_longer_a_function_of_the_date(self):
        self.assertFalse(hasattr(grammar, "structure_for"),
                         "a public value must not pick the structure")
        self.assertNotIn("date_key", [p for p in dir(grammar) if not p.startswith("_")])

    def test_every_structure_is_drawn_over_enough_trials(self):
        stream = derive.RandomStream()
        candidates = grammar.eligible_structures(self.pools, 77.5)
        drawn = {grammar.choose_structure(stream, self.pools, 77.5) for _ in range(2000)}
        self.assertEqual(len(drawn), len(candidates))

    def test_article_agreement(self):
        pair = ("article", "noun")
        one = grammar.SINGULAR
        self.assertEqual(grammar.render(pair, [("a", one), "apple"]), "An apple")
        self.assertEqual(grammar.render(pair, [("a", one), "pear"]), "A pear")
        self.assertEqual(grammar.render(pair, [("the", one), "apple"]), "The apple")

    def test_verbs_agree_with_a_singular_subject(self):
        structure = ("article", "noun", "verb")
        words = [("the", grammar.SINGULAR), "clock", "paint"]
        self.assertEqual(grammar.render(structure, words), "The clock paints")

    def test_verbs_agree_with_a_plural_subject(self):
        structure = ("article", "noun", "verb")
        words = [("these", grammar.PLURAL), "clock", "paint"]
        self.assertEqual(grammar.render(structure, words), "These clocks paint")

    def test_number_follows_the_nearest_determiner(self):
        structure = ("article", "noun", "verb", "article", "noun")
        words = [("these", grammar.PLURAL), "clock", "paint", ("a", grammar.SINGULAR), "box"]
        self.assertEqual(grammar.render(structure, words), "These clocks paint a box")

    def test_only_verb_slots_are_conjugated(self):
        structure = ("article", "noun", "verb")
        rendered = grammar.render(structure, [("the", grammar.SINGULAR), "watch", "watch"])
        self.assertEqual(rendered, "The watch watches")

    def test_a_trailing_article_does_not_overrun(self):
        self.assertEqual(grammar.render(("article",), [("a", grammar.SINGULAR)]), "A")

    def test_composed_words_come_from_their_slots(self):
        structure = grammar.STRUCTURES[0]
        words = grammar.compose(structure, self.pools, derive.RandomStream())
        self.assertEqual(len(words), len(structure))
        for slot, word in zip(structure, words):
            self.assertIn(word, self.pools[slot])


class WordLists(unittest.TestCase):
    """The lists as authored. Casing is applied when the pools are built, not stored."""

    DICE_CLEAN = ("adjective", "adverb", "noun", "verb")

    def setUp(self):
        self.pools = grammar.build_pools(mixed_case=False)

    def test_content_lists_are_dice_clean(self):
        for name in self.DICE_CLEAN:
            self.assertEqual(len(self.pools[name]), 6 ** 4, name)

    def test_source_lists_have_no_duplicates(self):
        from sentenceware import (_adjectives, _adverbs, _articles, _nouns, _prepositions,
                                  _verbs)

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
            if name in grammar.PROPER_SLOTS:
                continue
            for word in (w[0] if isinstance(w, tuple) else w for w in words):
                self.assertEqual(word, word.lower(), f"{name}: {word}")
                self.assertRegex(word, r"^[a-z]+(?:-[a-z]+)*$", f"{name}: {word}")

    def test_nouns_are_not_pronouns_or_determiners(self):
        intruders = {"he", "her", "hers", "him", "his", "it", "its", "me", "my", "our", "ours", "she",
                     "that", "their", "theirs", "them", "they", "us", "we", "which", "who", "whom",
                     "whose", "you", "your", "yours"}
        found = sorted(intruders & set(self.pools["noun"]))
        self.assertEqual(found, [], f"pronouns in the noun list: {found}")

    def test_no_noun_is_already_plural(self):
        known_plurals = {"fries", "nachos", "pliers", "scissors", "tweezers", "news", "physics",
                         "politics", "debris", "people", "algae"}
        found = sorted(known_plurals & set(self.pools["noun"]))
        self.assertEqual(found, [], f"plural-only nouns: {found}")

    def test_no_adjective_is_adverb_only(self):
        # best, early, fast and the like are both; -ingly is never an adjective.
        strays = sorted(w for w in self.pools["adjective"] if w.endswith("ingly"))
        self.assertEqual(strays, [], f"adverbs in the adjective list: {strays}")

    def test_no_entry_carries_a_space(self):
        for name, words in self.pools.items():
            if name in grammar.PROPER_SLOTS:
                continue  # a name is one entry however many words it runs to
            spaced = [w for w in words if " " in w]
            self.assertEqual(spaced, [], f"{name}: {spaced}")

    def test_the_audit_covers_every_list(self):
        """A list added without touching the tool would be audited by nobody."""
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import audit_wordlists

        audited = {name for name, _, _ in audit_wordlists.source_lists()}
        self.assertEqual(audited, set(self.pools) - set(grammar.SLOT_SOURCE))

    def test_content_slots_carry_four_dice(self):
        for name in self.DICE_CLEAN:
            self.assertAlmostEqual(entropy.bits_for([len(self.pools[name])]), log2(6 ** 4))


class Conjugation(unittest.TestCase):
    def test_sibilant_endings_take_es(self):
        for base, expected in (("pass", "passes"), ("box", "boxes"), ("buzz", "buzzes"),
                               ("watch", "watches"), ("brandish", "brandishes"),
                               ("do", "does"), ("go", "goes")):
            self.assertEqual(grammar.conjugate(base), expected)

    def test_consonant_y_becomes_ies(self):
        for base, expected in (("carry", "carries"), ("fly", "flies"), ("ply", "plies")):
            self.assertEqual(grammar.conjugate(base), expected)

    def test_vowel_y_takes_s(self):
        for base, expected in (("play", "plays"), ("obey", "obeys"), ("journey", "journeys")):
            self.assertEqual(grammar.conjugate(base), expected)

    def test_irregulars(self):
        self.assertEqual(grammar.conjugate("have"), "has")

    def test_phrasal_verbs_conjugate_the_head(self):
        self.assertEqual(grammar.conjugate("mess up"), "messes up")

    def test_no_verb_in_the_list_is_phrasal(self):
        self.assertEqual([v for v in grammar.build_pools(mixed_case=False)["verb"] if " " in v], [])

    def test_every_verb_conjugates_to_a_distinct_form(self):
        pools = grammar.build_pools()
        forms = [grammar.conjugate(v) for v in pools["verb"]]
        self.assertEqual(len(set(forms)), len(forms))

    def test_regular_verbs_keep_their_stem(self):
        pools = grammar.build_pools(mixed_case=False)
        for base in pools["verb"]:
            if base in grammar.IRREGULAR_VERBS:
                continue
            form = grammar.conjugate(base)
            self.assertRegex(form, r"^[a-z]+(?: [a-z]+)*$", base)
            stem = base[:-1] if base.endswith("y") and base[-2] not in "aeiou" else base
            self.assertTrue(form.startswith(stem), f"{base} -> {form}")


class BaseForms(unittest.TestCase):
    """The verb list holds base forms, and a past tense in it renders as nonsense.

    Everything that draws a verb inflects it as one, so "went" gave "wents", "wented"
    and "wenting". The guard is a denylist because there is no rule: an inflected form
    is an ordinary English word and only a dictionary knows it is not also a base verb.

    Most of it is read off `IRREGULAR_PARTICIPLES` rather than written out. What is
    left is the strong verbs, whose past tense is a third form distinct from both.
    """

    # The past tenses that are a third form, distinct from both the base and the
    # participle: go, went, gone. Written out because nothing in the repository holds
    # them; the rest of the denylist is read off the participle table.
    PAST_TENSE = ("arose", "ate", "became", "began", "bit", "blew", "bore", "broke",
                  "came", "chose", "did", "drank", "drew", "drove", "flew", "forgave",
                  "forgot", "froze", "gave", "got", "grew", "hid", "knew", "lay",
                  "outgrew", "proved", "ran", "rode", "sang", "saw", "shook", "showed",
                  "shrank", "sowed", "spoke", "swam", "swelled", "threw", "took",
                  "tore", "trod", "went", "withdrew", "wove", "wrote")

    # Forms that are somebody else's past tense and are also base verbs in their own
    # right: bore a hole, found a company, lay it down, saw a plank. Four, and each has
    # to be read to be known -- which is why the denylist cannot be computed.
    #
    # The verbs that never change are not here and need no entry. A participle equal to
    # its own base says nothing about anything, so the denylist skips those outright and
    # "cut", "put" and the rest are never in question.
    ALSO_BASE = ("bore", "found", "lay", "saw")

    def inflected(self):
        participles = {participle
                       for base, participle in grammar.IRREGULAR_PARTICIPLES.items()
                       if participle != base}
        return participles | set(self.PAST_TENSE)

    def test_no_verb_in_the_list_is_an_inflected_form(self):
        denied = self.inflected() - set(self.ALSO_BASE)
        listed = set(grammar.build_pools(mixed_case=False)["verb"])
        self.assertEqual(sorted(denied & listed), [])

    def test_no_past_tense_repeats_a_participle(self):
        """What is written out is only what cannot be derived.

        A form the participle table already holds is carrying nothing here, and it
        would hide how much of the denylist that table is really doing.
        """
        self.assertEqual(sorted(set(self.PAST_TENSE) & set(grammar.IRREGULAR_PARTICIPLES.values())),
                         [])

    def test_every_exception_is_an_inflected_form_that_is_also_a_base_verb(self):
        """An exception that is not needed is an exception that hides a defect."""
        listed = set(grammar.build_pools(mixed_case=False)["verb"])
        for word in self.ALSO_BASE:
            self.assertIn(word, self.inflected(), word)
            self.assertIn(word, listed, word)

    def test_the_form_this_guard_was_written_for_is_still_on_it(self):
        """A regression pin, and only that.

        Nothing derives the denylist, so an entry removed from it goes unnoticed until
        the word it denied comes back. This holds the one that already happened: "went"
        sat in the verb list rendering the forms below, and both of those readings are
        what the list promises never to produce.
        """
        self.assertIn("went", self.inflected())
        self.assertNotIn("went", grammar.build_pools(mixed_case=False)["verb"])
        self.assertEqual(grammar.conjugate("went"), "wents")
        self.assertEqual(grammar.past_participle("went"), "wented")

    def test_a_verb_that_is_its_own_participle_is_never_in_question(self):
        """"cut" is the participle of "cut", which is not evidence of anything."""
        unchanging = sorted(base for base, participle
                            in grammar.IRREGULAR_PARTICIPLES.items() if base == participle)
        listed = set(grammar.build_pools(mixed_case=False)["verb"])
        self.assertGreater(len(unchanging), 10)
        for base in unchanging:
            self.assertNotIn(base, self.inflected(), base)
            if base in listed:
                self.assertEqual(grammar.past_participle(base), base, base)


class Participles(unittest.TestCase):
    """A participle is a spelling of a verb already drawn: no draw, no bits, no chunk."""

    def setUp(self):
        self.verbs = grammar.build_pools(mixed_case=False)["verb"]

    def test_the_regular_past_participle_is_ed(self):
        for base, expected in (("fade", "faded"), ("kick", "kicked"), ("vacation", "vacationed"),
                               ("agree", "agreed"), ("ski", "skied")):
            self.assertEqual(grammar.past_participle(base), expected)

    def test_the_regular_present_participle_is_ing(self):
        for base, expected in (("vacation", "vacationing"), ("kick", "kicking"),
                               ("fade", "fading"), ("queue", "queuing"), ("ski", "skiing")):
            self.assertEqual(grammar.present_participle(base), expected)

    def test_consonant_y_becomes_ied_but_keeps_its_y_before_ing(self):
        for base, past, present in (("carry", "carried", "carrying"), ("fly", "flown", "flying"),
                                    ("ply", "plied", "plying"), ("play", "played", "playing")):
            self.assertEqual(grammar.past_participle(base), past)
            self.assertEqual(grammar.present_participle(base), present)

    def test_an_i_and_an_e_cannot_stand_before_another_i(self):
        self.assertEqual(grammar.present_participle("tie"), "tying")
        self.assertEqual(grammar.present_participle("lie"), "lying")
        self.assertEqual(grammar.past_participle("tie"), "tied")

    def test_a_double_e_is_not_dropped(self):
        for base in ("see", "agree", "disagree", "guarantee"):
            self.assertTrue(grammar.present_participle(base).endswith("eeing"), base)

    def test_a_c_needs_a_k_to_keep_its_sound(self):
        for base, past, present in (("mimic", "mimicked", "mimicking"),
                                    ("frolic", "frolicked", "frolicking")):
            self.assertEqual(grammar.past_participle(base), past)
            self.assertEqual(grammar.present_participle(base), present)

    def test_the_last_consonant_doubles_only_under_stress(self):
        for base, past in (("trip", "tripped"), ("trek", "trekked"), ("refer", "referred"),
                           ("regret", "regretted"), ("program", "programmed")):
            self.assertEqual(grammar.past_participle(base), past)
        # Stress on an earlier syllable, so nothing doubles. "kayak" is here because
        # its y spells a vowel: read as a consonant it would come out "kayakked".
        for base, past in (("travel", "traveled"), ("target", "targeted"),
                           ("focus", "focused"), ("kayak", "kayaked")):
            self.assertEqual(grammar.past_participle(base), past)

    def test_qu_is_a_consonant_cluster_spelled_with_a_vowel(self):
        self.assertEqual(grammar.past_participle("equip"), "equipped")
        self.assertEqual(grammar.present_participle("equip"), "equipping")
        self.assertEqual(grammar.past_participle("conquer"), "conquered")

    def test_irregulars(self):
        for base, past in (("lose", "lost"), ("write", "written"), ("break", "broken"),
                           ("go", "gone"), ("cut", "cut"), ("understand", "understood")):
            self.assertEqual(grammar.past_participle(base), past)
            # Only the stem is irregular, and -ing leaves the stem alone.
            self.assertTrue(grammar.present_participle(base).endswith("ing"), base)

    def test_every_irregular_is_a_verb_in_the_list(self):
        stray = sorted(w for w in grammar.IRREGULAR_PARTICIPLES if w not in self.verbs)
        self.assertEqual(stray, [], f"irregulars with no verb: {stray}")

    def test_every_verb_in_the_list_yields_both_participles(self):
        for base in self.verbs:
            for form in (grammar.past_participle(base), grammar.present_participle(base)):
                self.assertRegex(form, r"^[a-z]+$", base)

    def test_regular_verbs_keep_their_stem(self):
        for base in self.verbs:
            present = grammar.present_participle(base)
            self.assertTrue(present.endswith("ing"), base)
            if base not in grammar.IRREGULAR_PARTICIPLES:
                past = grammar.past_participle(base)
                self.assertTrue(past.endswith("ed"), f"{base} -> {past}")
                # Each rule removes at most the final letter before adding its ending.
                self.assertTrue(past.startswith(base[:-1]), f"{base} -> {past}")
            self.assertTrue(present.startswith(base[:-2]), f"{base} -> {present}")

    def test_every_verb_in_the_list_takes_a_stem_the_rules_can_read(self):
        # The doubling rule is the one that can go wrong silently, so the verbs it
        # fires on are counted rather than trusted: a verb quietly added to
        # FINAL_STRESS that is not of the shape would not change this number.
        doubling = [v for v in self.verbs if grammar.doubles_final_consonant(v)]
        self.assertEqual(len(doubling), 114)
        self.assertTrue(set(grammar.FINAL_STRESS) <= set(doubling))
        self.assertTrue(set(grammar.FINAL_STRESS) <= set(self.verbs))

    def test_phrasal_verbs_inflect_the_head(self):
        self.assertEqual(grammar.past_participle("mess up"), "messed up")
        self.assertEqual(grammar.present_participle("mess up"), "messing up")

    def test_a_capital_survives_inflection(self):
        self.assertEqual(grammar.past_participle("Fade"), "Faded")
        self.assertEqual(grammar.present_participle("Fade"), "Fading")
        self.assertEqual(grammar.past_participle("Lose"), "Lost")

    def test_the_perfect_supplies_have_and_the_progressive_be(self):
        self.assertEqual(grammar.render(("mass", "perfect"), ["fortune", "fade"]),
                         "Fortune has faded")
        self.assertEqual(grammar.render(("bare_plural", "perfect"), ["camel", "fade"]),
                         "Camels have faded")
        self.assertEqual(grammar.render(("pronoun", "progressive"), ["i", "vacation"]),
                         "I am vacationing")
        self.assertEqual(grammar.render(("pronoun", "progressive"), ["they", "vacation"]),
                         "They are vacationing")

    def test_the_auxiliary_is_fixed_by_the_construction_not_drawn(self):
        # Six of the eight copulas cannot head either construction -- "we seem
        # vacationing" -- so neither slot reads the copula list at all.
        pools = grammar.build_pools(mixed_case=False)
        self.assertIn(grammar.PROGRESSIVE_AUXILIARY, pools["copula"])
        self.assertNotIn(grammar.PERFECT_AUXILIARY, pools["copula"])
        for slot in ("perfect", "progressive"):
            self.assertEqual(pools[slot], pools["verb"])

    def test_a_construction_costs_a_word_and_is_worth_what_a_verb_is(self):
        pools = grammar.build_pools()
        for slot in ("perfect", "progressive"):
            self.assertEqual(grammar.slot_width(slot), 2)
            self.assertEqual(grammar.chunks((slot,)), grammar.chunks(("verb",)))
            self.assertEqual(grammar.structure_bits((slot,), pools),
                             grammar.structure_bits(("verb",), pools))


class Negation(unittest.TestCase):
    """Polarity is set by the shape, so it is public and worth nothing -- by design."""

    def test_a_bare_verb_borrows_do_and_gives_up_its_own_agreement(self):
        self.assertEqual(grammar.render(("mass", "verb!"), ["fortune", "fade"]),
                         "Fortune does not fade")
        self.assertEqual(grammar.render(("bare_plural", "verb!"), ["camel", "fade"]),
                         "Camels do not fade")
        self.assertEqual(grammar.render(("pronoun", "verb!"), ["i", "fade"]),
                         "I do not fade")

    def test_a_copula_negates_directly(self):
        for word, expected in (("it", "It is not soft"), ("they", "They are not soft"),
                               ("i", "I am not soft")):
            self.assertEqual(grammar.render(("pronoun", "copula!", "adjective"),
                                            [word, "be", "soft"]), expected)

    def test_an_auxiliary_already_there_carries_the_negative(self):
        self.assertEqual(grammar.render(("mass", "perfect!"), ["fortune", "fade"]),
                         "Fortune has not faded")
        self.assertEqual(grammar.render(("pronoun", "progressive!"), ["they", "vacation"]),
                         "They are not vacationing")

    def test_an_imperative_borrows_the_bare_do(self):
        self.assertEqual(grammar.render(("imperative!", "preposition", "mass"),
                                        ["believe", "in", "fortune"]),
                         "Do not believe in fortune")

    def test_negating_costs_no_bits_and_no_chunk(self):
        pools = grammar.build_pools()
        for slot in grammar.NEGATIVE_WORDS:
            negative = slot + grammar.NEGATION
            self.assertEqual(grammar.base_slot(negative), slot)
            self.assertTrue(grammar.negated(negative))
            self.assertFalse(grammar.negated(slot))
            self.assertEqual(grammar.chunks((negative,)), grammar.chunks((slot,)))
            self.assertEqual(grammar.structure_bits((negative,), pools),
                             grammar.structure_bits((slot,), pools))

    def test_a_negated_slot_renders_the_width_it_claims(self):
        pools = grammar.build_pools()
        stream = derive.RandomStream()
        for slot in grammar.NEGATIVE_WORDS:
            for subject in (("mass",), ("bare_plural",), ("pronoun",)):
                structure = subject + (slot + grammar.NEGATION,)
                phrase = grammar.render(structure, grammar.compose(structure, pools, stream))
                self.assertEqual(len(phrase.split()), grammar.word_count(structure),
                                 f"{structure}: {phrase}")

    def test_only_a_verb_phrase_can_be_negated(self):
        for slot in ("noun", "adjective", "preposition", "proper"):
            with self.assertRaises(KeyError, msg=slot):
                grammar.slot_width(slot + grammar.NEGATION)

    def test_the_shape_carries_the_negative_its_baseline_had(self):
        self.assertIn("verb" + grammar.NEGATION, grammar.SHAPES["smoky"])
        self.assertIn("don't", grammar.BASELINES["smoky"])

    def test_nothing_the_generator_renders_needs_an_apostrophe(self):
        # The lists deliberately hold no punctuation a user must type, and "do not"
        # rather than "don't" is what keeps negation inside that rule.
        pools = grammar.build_pools()
        stream = derive.RandomStream()
        for structure in grammar.candidate_structures():
            phrase = grammar.render(structure, grammar.compose(structure, pools, stream))
            self.assertNotIn("'", phrase, "-".join(structure))


class Dice(unittest.TestCase):
    def test_dice_needed_covers_each_list(self):
        self.assertEqual(dice.dice_needed(6 ** 4), 4)
        self.assertEqual(dice.dice_needed(60), 3)
        self.assertEqual(dice.dice_needed(17), 2)

    def test_roll_maps_to_the_ends_of_a_clean_list(self):
        self.assertEqual(dice.roll_to_index([1, 1, 1, 1]), 0)
        self.assertEqual(dice.roll_to_index([6, 6, 6, 6]), 6 ** 4 - 1)

    def test_roll_and_index_round_trip(self):
        for index in (0, 1, 451, 1295):
            self.assertEqual(dice.roll_to_index(dice.index_to_roll(index, 4)), index)

    def test_parse_roll_accepts_common_separators(self):
        self.assertEqual(dice.parse_roll("3 1 4 2", 4), [3, 1, 4, 2])
        self.assertEqual(dice.parse_roll("3-1-4-2\n", 4), [3, 1, 4, 2])
        self.assertEqual(dice.parse_roll("3142", 4), [3, 1, 4, 2])

    def test_parse_roll_rejects_bad_input(self):
        for text, count in (("314", 4), ("31427", 4), ("3147", 4), ("31x2", 4), ("", 2)):
            with self.assertRaises(ValueError, msg=text):
                dice.parse_roll(text, count)

    def test_every_word_is_equally_reachable(self):
        for size in (17, 60, 6 ** 4):
            count, span, accepted = dice.reach(size)
            hits = Counter()
            for outcome in range(span):
                index = dice.word_index(dice.index_to_roll(outcome, count), size)
                if index is not None:
                    hits[index] += 1
            self.assertEqual(len(hits), size)
            self.assertEqual(len(set(hits.values())), 1, size)
            self.assertEqual(sum(hits.values()), accepted)

    def test_out_of_range_rolls_are_refused(self):
        self.assertIsNone(dice.word_index([6, 6], 17))
        self.assertIsNone(dice.word_index([6, 6, 6], 60))
        self.assertIsNotNone(dice.word_index([6, 6, 6, 6], 6 ** 4))


class DiceMode(unittest.TestCase):
    def setUp(self):
        self.pools = grammar.build_pools()
        self.structure = grammar.STRUCTURES[0]

    def rolls_for(self, digit):
        lines = []
        for slot in self.structure:
            count = dice.dice_needed(len(self.pools[slot]))
            lines.append(str(digit) * count)
        return io.StringIO("\n".join(lines) + "\n")

    def test_rolls_pick_the_first_word_of_each_list(self):
        words = main.roll_phrase(self.structure, self.pools, io.StringIO(), self.rolls_for(1))
        for slot, word in zip(self.structure, words):
            self.assertEqual(word, self.pools[slot][0])

    def test_a_short_roll_is_re_prompted(self):
        lines = []
        for position, slot in enumerate(self.structure):
            count = dice.dice_needed(len(self.pools[slot]))
            if position == 0:
                lines.append("1")
            lines.append("1" * count)
        prompts = io.StringIO()
        words = main.roll_phrase(self.structure, self.pools, prompts, io.StringIO("\n".join(lines) + "\n"))
        self.assertEqual(len(words), len(self.structure))
        self.assertIn("expected", prompts.getvalue())

    def test_running_out_of_rolls_stops(self):
        with self.assertRaises(SystemExit):
            main.roll_phrase(self.structure, self.pools, io.StringIO(), io.StringIO("11\n"))


class NewSlots(unittest.TestCase):
    def setUp(self):
        self.pools = grammar.build_pools(mixed_case=False)

    def test_the_four_lists_are_present(self):
        for name, size in (("mass", 6 ** 3), ("conjunction", 8), ("copula", 8), ("day", 36)):
            self.assertEqual(len(self.pools[name]), size, name)

    def test_mass_list_is_dice_clean(self):
        self.assertEqual(len(self.pools["mass"]), 6 ** 3)

    def test_borrowed_slots_share_their_source(self):
        for slot, source in grammar.SLOT_SOURCE.items():
            self.assertEqual(self.pools[slot], self.pools[source], slot)

    def test_copula_agrees_with_its_subject(self):
        self.assertEqual(grammar.inflect_finite("be", grammar.SINGULAR), "is")
        self.assertEqual(grammar.inflect_finite("be", grammar.PLURAL), "are")
        self.assertEqual(grammar.inflect_finite("seem", grammar.SINGULAR), "seems")
        self.assertEqual(grammar.inflect_finite("seem", grammar.PLURAL), "seem")

    def test_an_auxiliary_agrees_by_the_same_rule(self):
        for lemma, singular, plural in (("have", "has", "have"), ("do", "does", "do")):
            self.assertEqual(grammar.inflect_finite(lemma, grammar.SINGULAR), singular)
            self.assertEqual(grammar.inflect_finite(lemma, grammar.PLURAL), plural)
            self.assertEqual(grammar.inflect_finite(lemma, grammar.FIRST), plural)

    def test_bare_plural_pluralizes_and_governs_the_verb(self):
        structure = ("bare_plural", "verb")
        self.assertEqual(grammar.render(structure, ["camel", "kick"]), "Camels kick")

    def test_mass_and_day_stay_bare_and_singular(self):
        self.assertEqual(grammar.render(("mass", "verb"), ["carbon", "drift"]), "Carbon drifts")
        self.assertEqual(grammar.render(("day", "verb"), ["Tuesday", "arrive"]), "Tuesday arrives")
        self.assertEqual(grammar.render(("preposition", "day"), ["on", "Tuesday"]), "On Tuesday")

    def test_a_mass_subject_takes_a_singular_copula(self):
        self.assertEqual(grammar.render(("mass", "copula"), ["fortune", "be"]), "Fortune is")

    def test_a_repeat_slot_echoes_an_earlier_word(self):
        one = ("the", grammar.SINGULAR)
        structure = ("article", "noun", "copula", "article", "=1")
        words = [one, "key", "be", one, None]
        self.assertEqual(grammar.render(structure, words), "The key is the key")

    def test_a_repeat_slot_carries_no_bits_and_no_chunk(self):
        plain = ("article", "noun")
        echoed = ("article", "noun", "copula", "article", "=1")
        self.assertEqual(grammar.chunks(plain), grammar.chunks(echoed))
        gained = grammar.structure_bits(echoed, self.pools) - grammar.structure_bits(plain, self.pools)
        expected = entropy.bits_for([len(self.pools["copula"]), len(self.pools["article"])])
        self.assertAlmostEqual(gained, expected)

    def test_compose_reuses_rather_than_drawing_for_a_repeat(self):
        structure = ("noun", "=0", "=0")
        words = grammar.compose(structure, self.pools, derive.RandomStream())
        self.assertEqual(len(set(words)), 1)

    def test_imperative_keeps_the_base_form(self):
        self.assertEqual(grammar.render(("imperative", "preposition"), ["believe", "in"]), "Believe in")

    def test_shapes_use_known_slots_and_count_chunks(self):
        for name, structure in grammar.SHAPES.items():
            for slot in structure:
                if grammar.repeats(slot):
                    continue
                self.assertIn(grammar.base_slot(slot), self.pools, f"{name}: {slot}")
            self.assertGreater(grammar.chunks(structure), 0, name)
            self.assertLess(grammar.chunks(structure), len(structure) + 1, name)

    def test_shapes_render_to_their_own_length(self):
        for name, structure in grammar.SHAPES.items():
            words = grammar.compose(structure, self.pools, derive.RandomStream())
            rendered = len(grammar.render(structure, words).split())
            if set(grammar.PROPER_SLOTS) & set(structure):
                # A name is one draw and one chunk, spread over one word or several:
                # "Tokyo" and "the Great Smoky Mountains" cost the same, and so do
                # "Tuesday" and "Labor Day".
                self.assertGreaterEqual(rendered, grammar.word_count(structure), name)
            else:
                self.assertEqual(rendered, grammar.word_count(structure), name)


class Pluralization(unittest.TestCase):
    def test_sibilant_endings_take_es(self):
        for base, expected in (("bus", "buses"), ("fox", "foxes"), ("watch", "watches"),
                               ("radish", "radishes"), ("index", "indexes")):
            self.assertEqual(grammar.pluralize(base), expected)

    def test_consonant_y_becomes_ies(self):
        for base, expected in (("city", "cities"), ("battery", "batteries"), ("daisy", "daisies")):
            self.assertEqual(grammar.pluralize(base), expected)

    def test_vowel_y_takes_s(self):
        for base, expected in (("key", "keys"), ("abbey", "abbeys"), ("journey", "journeys")):
            self.assertEqual(grammar.pluralize(base), expected)

    def test_irregulars(self):
        for base, expected in (("child", "children"), ("goose", "geese"), ("mouse", "mice"),
                               ("half", "halves"), ("wolf", "wolves"), ("cactus", "cacti"),
                               ("thesis", "theses"), ("vertex", "vertices"), ("potato", "potatoes"),
                               ("hero", "heroes")):
            self.assertEqual(grammar.pluralize(base), expected)

    def test_unchanging_plurals(self):
        for base in ("sheep", "fish", "moose", "reindeer", "species", "series", "trout", "quail"):
            self.assertEqual(grammar.pluralize(base), base)

    def test_o_endings_that_take_a_plain_s(self):
        for base, expected in (("photo", "photos"), ("piano", "pianos"), ("silo", "silos"),
                               ("gazebo", "gazebos"), ("studio", "studios")):
            self.assertEqual(grammar.pluralize(base), expected)

    def test_every_noun_pluralizes_to_a_word(self):
        for base in grammar.build_pools(mixed_case=False)["noun"]:
            plural = grammar.pluralize(base)
            self.assertRegex(plural, r"^[a-z]+(?:-[a-z]+)*$", base)

    def test_regular_nouns_keep_their_stem(self):
        for base in grammar.build_pools(mixed_case=False)["noun"]:
            if base in grammar.IRREGULAR_PLURALS:
                continue
            stem = base[:-1] if base.endswith("y") and base[-2] not in "aeiou" else base
            self.assertTrue(grammar.pluralize(base).startswith(stem), base)

    def test_every_irregular_is_a_noun_in_the_list(self):
        nouns = set(grammar.build_pools(mixed_case=False)["noun"])
        stray = sorted(w for w in grammar.IRREGULAR_PLURALS if w not in nouns)
        self.assertEqual(stray, [], f"irregulars with no noun: {stray}")


class Entropy(unittest.TestCase):
    def test_single_option_slots_are_free(self):
        self.assertEqual(entropy.bits_for([1, 1, 1]), 0)

    def test_bits_add_up(self):
        self.assertAlmostEqual(entropy.bits_for([1024, 1024]), 20)

    def test_describe_picks_a_unit(self):
        self.assertIn("seconds", entropy.describe(3))
        self.assertIn("minutes", entropy.describe(600))
        self.assertIn("years", entropy.describe(60 * 60 * 24 * 800))
        self.assertEqual(entropy.describe(0.2), "under a second")
        self.assertEqual(entropy.describe(60 * 60 * 24 * 365.25 * 1e13), "over a trillion years")

    def test_bands(self):
        self.assertEqual(entropy.strength(0), "trivial")
        self.assertEqual(entropy.strength(78), "strong")
        self.assertEqual(entropy.strength(200), "excessive")


class RotationGranularity(unittest.TestCase):
    """A day is a day. The hour used to shift the date and it no longer does."""

    DAY = datetime(2026, 9, 10)

    def test_day_granularity_gives_one_key_for_the_whole_day(self):
        keys = {functions.date_key(self.DAY.replace(hour=hour), "day") for hour in range(24)}
        self.assertEqual(len(keys), 1, keys)

    def test_hour_granularity_gives_one_key_an_hour(self):
        keys = {functions.date_key(self.DAY.replace(hour=hour), "hour") for hour in range(24)}
        self.assertEqual(len(keys), 24)

    def test_the_key_never_names_a_neighboring_day(self):
        for hour in range(24):
            key = functions.date_key(self.DAY.replace(hour=hour), "day")
            self.assertIn("thursday", key, hour)
            self.assertNotIn("wednesday", key, hour)
            self.assertNotIn("friday", key, hour)

    def test_consecutive_days_give_consecutive_keys(self):
        first = functions.date_key(self.DAY, "day")
        second = functions.date_key(self.DAY.replace(day=11), "day")
        self.assertNotEqual(first, second)
        self.assertIn("ten", first)
        self.assertIn("eleven", second)

    def test_the_offset_is_gone(self):
        for name in ("get_offset", "get_offset_date"):
            self.assertFalse(hasattr(functions, name), f"{name} still exists")

    def test_a_derived_phrase_holds_still_for_a_day(self):
        pools = grammar.build_pools()
        phrases = set()
        for hour in range(24):
            key = functions.date_key(self.DAY.replace(hour=hour), "day")
            stream = derive.KeyStream("hunter2", derive.context_string(key, "mail"))
            structure = grammar.choose_structure(stream, pools, 77.5)
            phrases.add(grammar.render(structure, grammar.compose(structure, pools, stream)))
        self.assertEqual(len(phrases), 1, f"{len(phrases)} phrases in one day")

    def test_the_context_version_records_the_break(self):
        self.assertEqual(derive.CONTEXT_VERSION, 2)
        self.assertTrue(derive.context_string("a key", "mail").startswith("2|"))
        self.assertNotEqual(derive.context_string("a key", "mail", version=1),
                            derive.context_string("a key", "mail"))


class WeeklyRotation(unittest.TestCase):
    """A week key names its week and nothing inside it.

    The days of a week straddle two months most months and two years once, so the
    key is built from the ISO week and the ISO year rather than from the calendar
    date. These tests are mostly about that boundary, which is where a week key
    built the obvious way goes wrong.
    """

    MONDAY = datetime(2026, 9, 14)  # ISO 2026-W38

    # A key is used from the day it is generated onward, so the scans below run
    # forward from today rather than back from a fixed epoch. Anchoring them to an
    # epoch would have tested years that have already happened and stopped short of
    # the ones the cadence will actually be used in.
    HORIZON = 99

    def forward_days(self, years):
        start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        for step in range(int(365.2425 * years)):
            yield start + timedelta(days=step)

    def test_week_is_offered(self):
        self.assertIn("week", functions.GRANULARITIES)

    def test_one_key_for_the_whole_week(self):
        keys = {functions.date_key(self.MONDAY + timedelta(days=day, hours=hour), "week")
                for day in range(7) for hour in (0, 11, 23)}
        self.assertEqual(len(keys), 1, keys)

    def test_the_key_turns_over_on_monday(self):
        sunday = functions.date_key(self.MONDAY + timedelta(days=6), "week")
        monday = functions.date_key(self.MONDAY + timedelta(days=7), "week")
        self.assertEqual(functions.date_key(self.MONDAY, "week"), sunday)
        self.assertNotEqual(sunday, monday)

    def test_the_key_names_nothing_below_the_week(self):
        """A weekday, a month or a day of the month would move it inside its week."""
        key = functions.date_key(self.MONDAY, "week")
        for day in ("monday", "sunday", "thursday"):
            self.assertNotIn(day, key)
        for month in ("september", "august", "october"):
            self.assertNotIn(month, key)

    def test_a_week_that_straddles_the_year_keeps_one_key(self):
        """2026-W53 runs from 28 December into 3 January, and is one week."""
        straddling = datetime(2026, 12, 28)
        keys = {functions.date_key(straddling + timedelta(days=day), "week")
                for day in range(7)}
        self.assertEqual(keys, {"week fifty three twenty six"})
        self.assertEqual(functions.date_key(datetime(2027, 1, 4), "week"),
                         "week one twenty seven")

    def test_the_iso_year_is_not_always_the_printed_year(self):
        """New Year's Day 2027 belongs to week fifty-three of 2026, and says so."""
        new_year = datetime(2027, 1, 1)
        self.assertIn("twenty six", functions.date_key(new_year, "week"))
        self.assertIn("twenty seven", functions.date_key(new_year, "day"))

    def test_every_week_number_ahead_of_us_can_be_spelled(self):
        """ISO weeks reach fifty-three; spelled_out_value stops at ninety-nine."""
        for week in range(1, 54):
            self.assertTrue(functions.spelled_out_value(week))
        ahead = {moment.isocalendar()[1] for moment in self.forward_days(self.HORIZON)}
        self.assertEqual(min(ahead), 1)
        self.assertEqual(max(ahead), 53)
        for week in ahead:
            self.assertTrue(functions.spelled_out_value(week), week)

    def test_every_week_from_today_on_gets_its_own_key(self):
        """The identity is the full ISO year, so a century repeat can fail this.

        Comparing against a truncated year would make the check circular: the key is
        built from the truncated year, so of course it agrees with itself. The test
        is only worth running if it can catch the scheme running out.
        """
        by_key = {}
        for moment in self.forward_days(self.HORIZON):
            iso = moment.isocalendar()
            identity = (iso[0], iso[1])
            key = functions.date_key(moment, "week")
            self.assertEqual(by_key.setdefault(key, identity), identity, key)
        self.assertEqual(len(by_key), len(set(by_key.values())))

    def test_the_century_is_the_horizon_and_it_is_asserted(self):
        """Two digits of year has to run out, and this is where. Not before ninety-nine
        years, and inside a hundred and one, which brackets it at a century."""
        seen, repeated = {}, None
        for moment in self.forward_days(101):
            iso = moment.isocalendar()
            identity = (iso[0], iso[1])
            key = functions.date_key(moment, "week")
            if seen.setdefault(key, identity) != identity:
                repeated = (key, seen[key], identity)
                break
        self.assertIsNotNone(repeated, "a two-digit year must repeat inside 101 years")
        _, first, again = repeated
        self.assertEqual(again[0] - first[0], 100)

    def test_the_day_key_outlives_the_week_key(self):
        """Which is the price of a week key, and worth stating rather than assuming.

        A day key names its weekday, and the Gregorian calendar only puts a weekday
        back on the same date every four hundred years. A week key has no weekday to
        name -- naming one would move it inside the week -- so two digits of year is
        all it has, and it runs out four times sooner.
        """
        seen = {}
        for moment in self.forward_days(120):
            identity = (moment.year, moment.month, moment.day)
            key = functions.date_key(moment, "day")
            self.assertEqual(seen.setdefault(key, identity), identity,
                             f"the day key repeated at {moment.date()}")

    def test_a_derived_phrase_holds_still_for_a_week(self):
        pools = grammar.build_pools()
        phrases = set()
        for day in range(7):
            key = functions.date_key(self.MONDAY + timedelta(days=day), "week")
            stream = derive.KeyStream("hunter2", derive.context_string(key, "mail"))
            structure = grammar.choose_structure(stream, pools, 77.5)
            phrases.add(grammar.render(structure, grammar.compose(structure, pools, stream)))
        self.assertEqual(len(phrases), 1, f"{len(phrases)} phrases in one week")

    def test_the_cadence_is_the_flag_and_nothing_else(self):
        moment = self.MONDAY.replace(hour=15)
        keys = [functions.date_key(moment, g) for g in functions.GRANULARITIES]
        self.assertEqual(len(set(keys)), len(functions.GRANULARITIES))

    def run_derived(self, at, rotate):
        from contextlib import redirect_stdout
        backup = main.os.environ.get(main.SECRET_ENV)
        main.os.environ[main.SECRET_ENV] = "hunter2"
        buffer = io.StringIO()
        try:
            with redirect_stdout(buffer):
                main.main(["--mode", "derived", "--label", "mail", "--rotate", rotate,
                           "--at", at, "--quiet"])
        finally:
            if backup is None:
                del main.os.environ[main.SECRET_ENV]
            else:
                main.os.environ[main.SECRET_ENV] = backup
        return buffer.getvalue().strip()

    def test_the_cli_takes_the_flag_and_holds_the_phrase_for_a_week(self):
        days = [self.run_derived((self.MONDAY + timedelta(days=day)).isoformat(), "week")
                for day in range(7)]
        self.assertTrue(days[0])
        self.assertEqual(len(set(days)), 1, days)
        nextweek = self.run_derived((self.MONDAY + timedelta(days=7)).isoformat(), "week")
        self.assertNotEqual(days[0], nextweek)

    def test_the_cli_reports_the_week_key_it_used(self):
        from contextlib import redirect_stderr
        backup = main.os.environ.get(main.SECRET_ENV)
        main.os.environ[main.SECRET_ENV] = "hunter2"
        errors = io.StringIO()
        try:
            with redirect_stderr(errors), redirect_stdout(io.StringIO()):
                main.main(["--mode", "derived", "--rotate", "week",
                           "--at", self.MONDAY.isoformat()])
        finally:
            if backup is None:
                del main.os.environ[main.SECRET_ENV]
            else:
                main.os.environ[main.SECRET_ENV] = backup
        self.assertIn(f"date key   {functions.date_key(self.MONDAY, 'week')}",
                      errors.getvalue())

    def test_adding_week_left_the_other_cadences_alone(self):
        """The keys day and hour produce are the ones they already produced."""
        moment = datetime(2026, 9, 10, 14)
        self.assertEqual(functions.date_key(moment, "day"),
                         "thursday september ten twenty six")
        self.assertEqual(functions.date_key(moment, "hour"),
                         "thursday september ten twenty six two pm")


class Cli(unittest.TestCase):
    def test_words_flag_sets_the_length(self):
        import io
        from contextlib import redirect_stdout

        for length in (6, 9, 14):
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                main.main(["--words", str(length), "--quiet"])
            self.assertEqual(len(buffer.getvalue().split()), length)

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



class RefusedOptions(unittest.TestCase):
    """An option that cannot do what it says stops the run instead of being dropped."""

    def refusal(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err), self.assertRaises(SystemExit) as stop:
            main.main(list(argv))
        self.assertEqual(out.getvalue(), "", argv)
        self.assertIsInstance(stop.exception.code, str, argv)
        self.assertNotIn("\n", stop.exception.code, argv)
        return stop.exception.code

    def accepted(self, *argv):
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(io.StringIO()):
            main.main(list(argv))
        return out.getvalue()

    def test_derived_options_are_refused_elsewhere(self):
        for option, value in (("--label", "mail"), ("--label", ""), ("--rotate", "day"),
                              ("--at", "2026-09-10")):
            for mode in ("random", "dice"):
                self.assertIn(f"{option} only works with --mode derived",
                              self.refusal("--mode", mode, option, value))

    def test_a_count_only_one_mode_can_honor(self):
        for mode in ("derived", "dice"):
            self.assertIn("--count", self.refusal("--mode", mode, "--count", "3"))
        for count in ("0", "-2"):
            self.assertIn("--count", self.refusal("--count", count))
        self.assertEqual(len(self.accepted("--count", "3", "--quiet").splitlines()), 3)

    def test_a_length_too_short_to_build(self):
        for words in ("1", "0", "-3"):
            self.assertIn(f"{grammar.MINIMUM} or more", self.refusal("--words", words))

    def test_a_target_nothing_reaches(self):
        self.assertIn("144.8", self.refusal("--bits", "500"))
        self.assertIn("138.8", self.refusal("--bits", "144", "--lowercase"))
        self.refusal("--bits", "nan")

    def test_a_target_the_chosen_length_or_shape_misses(self):
        self.assertIn("--shape aunt", self.refusal("--shape", "aunt", "--bits", "200"))
        self.assertIn("--words 6", self.refusal("--words", "6", "--bits", "80"))
        self.assertTrue(self.accepted("--shape", "aunt", "--bits", "100"))
        # The default target is not one the reader asked for.
        self.assertTrue(self.accepted("--shape", "answer"))

    def test_a_date_that_cannot_be_read(self):
        self.assertIn("nonsense", self.refusal("--mode", "derived", "--at", "nonsense"))


class RecallBudget(unittest.TestCase):
    def setUp(self):
        self.pools = grammar.build_pools()

    def test_every_shape_records_how_it_grows(self):
        self.assertEqual(sorted(grammar.GROWTH), sorted(grammar.SHAPES))

    def test_growth_phrases_use_known_slots(self):
        for name, unit in grammar.GROWTH.items():
            for slot in unit:
                if grammar.repeats(slot):
                    self.assertLess(int(slot[1:]), len(grammar.SHAPES[name]), f"{name}: {slot}")
                else:
                    self.assertIn(grammar.base_slot(slot), self.pools, f"{name}: {slot}")

    def test_growing_never_overruns_the_budget(self):
        for budget in (4, 7, 9, 12):
            for name in grammar.SHAPES:
                grown = grammar.grow(name, budget)
                spent = grammar.chunks(grown)
                if grammar.chunks(grammar.SHAPES[name]) <= budget:
                    self.assertLessEqual(spent, budget, f"{name} at {budget}: {spent}")

    def test_growing_spends_the_budget_when_it_can(self):
        for name, unit in grammar.GROWTH.items():
            if not grammar.chunks(unit):
                continue
            headroom = grammar.RECALL_BUDGET - grammar.chunks(grammar.grow(name))
            self.assertLess(headroom, grammar.chunks(unit), f"{name} left {headroom} unspent")

    def test_a_growth_phrase_that_buys_no_chunk_cannot_grow(self):
        self.assertIsNone(grammar.marginal_bits("answer", self.pools))
        self.assertEqual(grammar.grow("answer"), grammar.SHAPES["answer"])

    def test_marginal_bits_is_the_unit_rate(self):
        unit = grammar.GROWTH["signal"]
        self.assertAlmostEqual(
            grammar.marginal_bits("signal", self.pools),
            grammar.structure_bits(unit, self.pools) / grammar.chunks(unit),
        )

    def test_growing_adds_bits_without_adding_chunks_beyond_the_budget(self):
        for name in grammar.SHAPES:
            base, grown = grammar.SHAPES[name], grammar.grow(name)
            self.assertGreaterEqual(
                grammar.structure_bits(grown, self.pools),
                grammar.structure_bits(base, self.pools),
                name,
            )

    def test_a_grown_shape_still_renders(self):
        stream = derive.RandomStream()
        for name in grammar.SHAPES:
            grown = grammar.grow(name)
            phrase = grammar.render(grown, grammar.compose(grown, self.pools, stream))
            # One slot is one draw and one chunk. A name can spend several words
            # on it, so the rendered length is at least the slot count, never less.
            self.assertGreaterEqual(len(phrase.split()), grammar.word_count(grown),
                                    f"{name}: {phrase}")
            if not any(slot in grammar.PROPER_SLOTS for slot in grown):
                self.assertEqual(len(phrase.split()), grammar.word_count(grown),
                                 f"{name}: {phrase}")


class RepeatAgreement(unittest.TestCase):
    def test_a_repeated_noun_takes_the_number_of_its_own_determiner(self):
        structure = ("article", "noun", "article", "=1")
        words = [("a", grammar.SINGULAR), "moth", ("many", grammar.PLURAL), "moth"]
        self.assertEqual(grammar.render(structure, words), "A moth many moths")

    def test_a_repeat_follows_a_chain_back_to_the_drawn_word(self):
        structure = ("article", "noun", "=1", "=2")
        words = [("the", grammar.SINGULAR), "kite", "kite", "kite"]
        self.assertEqual(grammar.render(structure, words), "The kite kite kite")

    def test_a_repeated_noun_can_become_singular_again(self):
        structure = ("article", "noun", "article", "=1")
        words = [("many", grammar.PLURAL), "moth", ("a", grammar.SINGULAR), "moth"]
        self.assertEqual(grammar.render(structure, words), "Many moths a moth")


class PronounAgreement(unittest.TestCase):
    def test_third_person_singular_takes_the_inflected_verb(self):
        for word in ("he", "she", "it"):
            structure = ("pronoun", "verb")
            self.assertEqual(grammar.render(structure, [word, "walk"]), f"{grammar.upper_first(word)} walks")

    def test_other_pronouns_take_the_base_verb(self):
        for word in ("i", "they", "we", "you"):
            structure = ("pronoun", "verb")
            self.assertEqual(grammar.render(structure, [word, "walk"]), f"{grammar.upper_first(word)} walk")

    def test_the_copula_agrees_with_its_pronoun(self):
        structure = ("pronoun", "copula")
        self.assertEqual(grammar.render(structure, ["i", "be"]), "I am")
        self.assertEqual(grammar.render(structure, ["she", "be"]), "She is")
        self.assertEqual(grammar.render(structure, ["they", "be"]), "They are")
        self.assertEqual(grammar.render(structure, ["i", "seem"]), "I seem")

    def test_every_pronoun_is_covered(self):
        for word in grammar.build_pools()["pronoun"]:
            rendered = grammar.render(("pronoun", "copula"), [word, "be"])
            self.assertIn(rendered.split()[1], ("am", "is", "are"), rendered)

    def test_the_first_person_pronoun_is_capitalized_away_from_position_zero(self):
        """Position zero proves nothing -- render capitalizes the first word anyway."""
        self.assertEqual(grammar.render(("conjunction", "pronoun", "copula", "adjective"),
                                        ["and", "i", "be", "calm"]), "And I am calm")
        self.assertEqual(grammar.render(("subordinator", "pronoun", "adverb", "verb"),
                                        ["if", "i", "never", "lose"]), "If I never lose")

    def test_no_other_pronoun_gains_a_capital(self):
        for word in ("he", "it", "she", "they", "we", "you"):
            rendered = grammar.render(("conjunction", "pronoun", "verb"), ["and", word, "walk"])
            self.assertEqual(rendered.split()[1], word, rendered)

    def test_a_repeated_pronoun_keeps_its_capital_and_its_agreement(self):
        structure = ("pronoun", "copula", "adjective", "conjunction", "=0", "copula", "adjective")
        words = ["i", "be", "calm", "and", None, "be", "ready"]
        self.assertEqual(grammar.render(structure, words), "I am calm and I am ready")

    def test_the_capital_is_applied_at_render_not_stored(self):
        """Storing it would reorder the pool and rotate every phrase drawing a pronoun.

        `derive.choose` indexes into the sorted pool, and "I" sorts ahead of "he".
        Only one of the seven entries takes a capital, so unlike the day names the
        order would not survive. It would also break the agreement lookup, which
        reads the stored form: a stored "I" misses FIRST_PERSON_COPULA and prints
        "I are".
        """
        pool = grammar.build_pools()["pronoun"]
        self.assertEqual(pool, ("he", "i", "it", "she", "they", "we", "you"))
        self.assertEqual(grammar.build_pools(mixed_case=False)["pronoun"], pool)
        self.assertEqual(grammar.ALWAYS_CAPITAL[grammar.FIRST_PERSON_PRONOUN], "I")


class Baselines(unittest.TestCase):
    def test_every_shape_records_the_phrase_it_came_from(self):
        self.assertEqual(sorted(grammar.BASELINES), sorted(grammar.SHAPES))

    def test_baselines_are_plain_lowercase_phrases(self):
        for name, phrase in grammar.BASELINES.items():
            self.assertEqual(phrase, phrase.strip().lower(), name)
            self.assertGreater(len(phrase.split()), 4, name)

    def test_a_shape_is_no_longer_than_its_baseline(self):
        for name, phrase in grammar.BASELINES.items():
            self.assertLessEqual(grammar.word_count(grammar.SHAPES[name]),
                                 len(phrase.split()), name)

    def test_the_design_quotes_every_baseline(self):
        design = (Path(__file__).resolve().parent.parent / "docs" / "design.md").read_text()
        for name, phrase in grammar.BASELINES.items():
            self.assertIn(phrase, design, f"{name} is not written out in docs/design.md")


class PasswordComparison(unittest.TestCase):
    def test_printable_ascii_is_the_span_of_the_range(self):
        self.assertEqual(entropy.PRINTABLE, 0x7E - 0x20 + 1)
        self.assertEqual(sum(entropy.CHARACTER_CLASSES.values()), entropy.PRINTABLE)

    def test_a_password_is_worth_its_length_times_the_alphabet(self):
        self.assertAlmostEqual(entropy.password_bits(8), 8 * log2(95))
        self.assertAlmostEqual(entropy.password_bits(16), 16 * log2(95))

    def test_a_composition_rule_costs_entropy(self):
        for length in (8, 12, 16, 20):
            self.assertLess(entropy.composition_bits(length), entropy.password_bits(length),
                            f"length {length}")

    def test_a_composition_rule_costs_less_as_the_password_grows(self):
        losses = [entropy.password_bits(n) - entropy.composition_bits(n) for n in (8, 12, 16, 20)]
        self.assertEqual(losses, sorted(losses, reverse=True))

    def test_a_single_class_admits_only_its_own_characters(self):
        self.assertAlmostEqual(entropy.composition_bits(4, {"digits": 10}), 4 * log2(10))

    def test_the_window_grows_with_time_and_with_rate(self):
        self.assertGreater(entropy.window_bits(90, 1e12), entropy.window_bits(30, 1e12))
        self.assertGreater(entropy.window_bits(90, 1e12), entropy.window_bits(90, 1e10))

    def test_eight_random_characters_do_not_outlast_their_own_expiry(self):
        self.assertFalse(entropy.survives(entropy.password_bits(8), 90, 1e12))

    def test_a_thirteen_word_phrase_clears_sixteen_random_characters(self):
        """It used to match to within a fifth of a bit. Planning put it two ahead."""
        pools = grammar.build_pools(mixed_case=False)
        bits = grammar.structure_bits(grammar.structure_of_length(13), pools)
        self.assertGreaterEqual(bits, entropy.password_bits(16))
        self.assertAlmostEqual(bits, entropy.password_bits(16), delta=2.0)
        self.assertTrue(entropy.survives(bits, 365, 1e12))

    def test_a_thirteen_word_phrase_fits_the_recall_budget(self):
        self.assertLessEqual(grammar.chunks(grammar.structure_of_length(13)),
                             grammar.RECALL_BUDGET)


class RotationWindows(unittest.TestCase):
    def setUp(self):
        self.pools = grammar.build_pools(mixed_case=False)

    def phrase_bits(self, words):
        return grammar.structure_bits(grammar.structure_of_length(words), self.pools)

    def test_quadrupling_the_window_buys_two_bits(self):
        self.assertAlmostEqual(entropy.window_bits(1826, 1e12) - entropy.window_bits(365, 1e12),
                               log2(1826 / 365), places=6)

    def test_eight_characters_fall_inside_every_window(self):
        for days in (90, 365, 730, 1826):
            self.assertFalse(entropy.survives(entropy.password_bits(8), days, 1e12), f"{days}d")
            self.assertFalse(entropy.survives(entropy.composition_bits(8), days, 1e12), f"{days}d")

    def test_sixteen_characters_clear_every_window(self):
        for days in (90, 365, 730, 1826):
            self.assertTrue(entropy.survives(entropy.password_bits(16), days, 1e12), f"{days}d")
            self.assertTrue(entropy.survives(entropy.composition_bits(16), days, 1e12), f"{days}d")

    def test_an_eight_word_phrase_clears_ten_years_and_not_fifty(self):
        """It cleared five and not ten before the planner found it another bit and a half."""
        bits = self.phrase_bits(8)
        self.assertTrue(entropy.survives(bits, 3652, 1e12))
        self.assertFalse(entropy.survives(bits, 18262, 1e12))

    def test_ten_and_thirteen_word_phrases_clear_every_window(self):
        for words in (10, 13):
            for days in (90, 365, 730, 1826):
                self.assertTrue(entropy.survives(self.phrase_bits(words), days, 1e12),
                                f"--words {words} at {days}d")

class RotationThresholds(unittest.TestCase):
    """The window a secret outlasts is derived from its bits, never chosen.

    Measured against the normalized floor, the entropy that survives a system
    which folds case before comparing.
    """

    def setUp(self):
        self.pools = grammar.build_pools(mixed_case=False)

    def phrase_bits(self, words):
        return grammar.structure_bits(grammar.structure_of_length(words), self.pools)

    def test_outlasts_inverts_window_bits(self):
        for bits in (52.6, 67.9, 104.9):
            days = entropy.outlasts(bits, 1e12) / (60 * 60 * 24)
            self.assertAlmostEqual(entropy.window_bits(days, 1e12), bits, places=6)

    def test_the_average_search_is_half_the_window(self):
        """The CLI prints the first and the window tables in docs/design.md the second."""
        for bits in (52.6, 67.9, 104.9):
            self.assertAlmostEqual(entropy.outlasts(bits, 1e12)
                                   / entropy.guesses_at(bits, 1e12), 2.0)

    def test_a_secret_holds_just_inside_its_own_window_and_not_outside(self):
        for bits in (52.6, 59.1, 67.9):
            days = entropy.outlasts(bits, 1e12) / (60 * 60 * 24)
            self.assertTrue(entropy.survives(bits, days * 0.99, 1e12), bits)
            self.assertFalse(entropy.survives(bits, days * 1.01, 1e12), bits)

    def test_one_character_multiplies_the_window_by_the_alphabet(self):
        for length in (8, 9, 10, 11):
            wider = entropy.outlasts(entropy.password_bits(length + 1), 1e12)
            self.assertAlmostEqual(wider / entropy.outlasts(entropy.password_bits(length), 1e12),
                                   entropy.PRINTABLE, places=6)

    def lengths(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import password_report
        rows = [entropy.password_bits(n) for n in password_report.CHARACTERS]
        return rows + [self.phrase_bits(n) for n in password_report.PHRASES], password_report

    def test_the_documented_windows_span_every_transition(self):
        rows, report = self.lengths()
        first, last = report.WINDOWS[0][0], report.WINDOWS[-1][0]
        for bits in rows:
            days = entropy.outlasts(bits, 1e12) / (60 * 60 * 24)
            self.assertTrue(first < days or days < last,
                            f"{bits:.1f} bits turns over outside the documented span")

    def test_nothing_turns_over_between_thirty_days_and_a_year(self):
        rows, _ = self.lengths()
        floor, ceiling = entropy.window_bits(30, 1e12), entropy.window_bits(365, 1e12)
        stranded = [b for b in rows if floor < b < ceiling]
        self.assertEqual(stranded, [], f"a length does turn over in the band: {stranded}")

    def test_the_windows_that_do_turn_a_length_over(self):
        _, report = self.lengths()
        turning = []
        previous = None
        for days, label in report.WINDOWS:
            rows, _ = self.lengths()
            if previous is not None and any(entropy.survives(b, previous, 1e12)
                                            and not entropy.survives(b, days, 1e12) for b in rows):
                turning.append(label)
            previous = days
        self.assertEqual(turning, ["1 day", "1 week", "30 days", "10 years"])

    def test_a_ninety_day_policy_separates_one_step_in_each_column(self):
        self.assertFalse(entropy.survives(entropy.password_bits(9), 90, 1e12))
        self.assertTrue(entropy.survives(entropy.password_bits(10), 90, 1e12))
        self.assertFalse(entropy.survives(self.phrase_bits(7), 90, 1e12))
        self.assertTrue(entropy.survives(self.phrase_bits(8), 90, 1e12))

    def test_eight_characters_are_gone_within_hours(self):
        seconds = entropy.outlasts(entropy.password_bits(8), 1e12)
        self.assertLess(seconds, 2 * 60 * 60)
        self.assertLess(entropy.outlasts(entropy.composition_bits(8), 1e12), seconds)

    def test_describe_keeps_a_decimal_below_ten_units(self):
        self.assertEqual(entropy.describe(60 * 60 * 1.8), "1.8 hours")
        self.assertEqual(entropy.describe(60 * 60 * 24 * 7.3), "7.3 days")


class MixedCase(unittest.TestCase):
    """Every cased word enters the pool with its counterpart, or the bit is not there."""

    def setUp(self):
        self.lower = grammar.build_pools(mixed_case=False)
        self.mixed = grammar.build_pools()

    def test_every_word_in_a_cased_pool_has_its_counterpart(self):
        for slot in grammar.CASED:
            pool = set(self.mixed[slot])
            for word in pool:
                counterpart = (grammar.lower_first(word) if grammar.is_capitalized(word)
                               else grammar.upper_first(word))
                self.assertIn(counterpart, pool, f"{slot}: {word} has no counterpart")

    def test_a_cased_pool_is_exactly_twice_its_source(self):
        for slot in grammar.CASED:
            self.assertEqual(len(self.mixed[slot]), 2 * len(self.lower[slot]), slot)

    def test_doubling_is_exactly_one_bit(self):
        for slot in grammar.CASED:
            gain = entropy.bits_for([len(self.mixed[slot])]) - entropy.bits_for([len(self.lower[slot])])
            self.assertAlmostEqual(gain, 1.0, places=9, msg=slot)

    def test_cased_pools_stay_dice_clean(self):
        for slot in grammar.CASED:
            size = len(self.mixed[slot])
            count, span, accepted = dice.reach(size)
            self.assertEqual(accepted, span, f"{slot}: {size} entries reroll {span - accepted}/{span}")

    def test_a_capital_never_appears_inside_a_word(self):
        for slot in grammar.CASED:
            for word in self.mixed[slot]:
                self.assertEqual(grammar.lower_first(word), word.lower(), f"{slot}: {word}")

    def test_function_words_and_day_names_are_never_cased(self):
        for slot in self.mixed:
            if slot in grammar.CASED:
                continue
            self.assertEqual(self.mixed[slot], self.lower[slot], slot)

    def test_proper_noun_slots_are_excluded_on_purpose(self):
        for slot in grammar.PROPER_SLOTS:
            self.assertNotIn(slot, grammar.CASED, slot)

    def test_inflection_preserves_a_capital(self):
        self.assertEqual(grammar.pluralize("Child"), "Children")
        self.assertEqual(grammar.pluralize("Baby"), "Babies")
        self.assertEqual(grammar.pluralize("X-ray"), "X-rays")
        self.assertEqual(grammar.conjugate("Have"), "Has")
        self.assertEqual(grammar.conjugate("Carry"), "Carries")
        self.assertEqual(grammar.conjugate("Mess up"), "Messes up")

    def test_an_is_chosen_by_the_letter_not_by_the_case(self):
        singular = ("a", grammar.SINGULAR)
        self.assertEqual(grammar.render(("article", "noun"), [singular, "Apple"]), "An Apple")
        self.assertEqual(grammar.render(("article", "noun"), [singular, "apple"]), "An apple")
        self.assertEqual(grammar.render(("article", "noun"), [singular, "Moth"]), "A Moth")

    def test_normalizing_text_costs_one_bit_per_content_word(self):
        structure = grammar.structure_of_length(13)
        mixed = grammar.structure_bits(structure, self.mixed)
        folded = grammar.structure_bits(structure, self.lower)
        self.assertAlmostEqual(mixed - folded, grammar.chunks(structure), places=9)

    def test_normalizing_text_cannot_cost_more_than_it_added(self):
        """The worst case is the lowercase figure, never worse than it."""
        for words in range(2, 25):
            structure = grammar.structure_of_length(words)
            folded = grammar.structure_bits(structure, self.lower)
            mixed = grammar.structure_bits(structure, self.mixed)
            self.assertGreaterEqual(mixed, folded, words)

    def test_a_phrase_renders_the_same_length_either_way(self):
        stream = derive.RandomStream()
        structure = grammar.structure_of_length(13)
        for pools in (self.lower, self.mixed):
            phrase = grammar.render(structure, grammar.compose(structure, pools, stream))
            self.assertEqual(len(phrase.split()), len(structure))

    def test_the_cli_reports_both_figures(self):
        errors = io.StringIO()
        stdout, stderr = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = io.StringIO(), errors
        try:
            main.main(["--words", "13"])
        finally:
            sys.stdout, sys.stderr = stdout, stderr
        self.assertIn(main.FOLDED, errors.getvalue())

    def test_lowercase_flag_suppresses_the_second_figure(self):
        errors = io.StringIO()
        stdout, stderr = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = io.StringIO(), errors
        try:
            main.main(["--words", "13", "--lowercase"])
        finally:
            sys.stdout, sys.stderr = stdout, stderr
        self.assertNotIn(main.FOLDED, errors.getvalue())


class SentenceCase(unittest.TestCase):
    """The first word is capitalized because it starts a sentence, not because it was drawn."""

    def setUp(self):
        self.pools = grammar.build_pools()
        self.lower = grammar.build_pools(mixed_case=False)

    def test_a_phrase_starts_with_a_capital(self):
        stream = derive.RandomStream()
        for words in range(2, 25):
            structure = grammar.structure_of_length(words)
            phrase = grammar.render(structure, grammar.compose(structure, self.pools, stream))
            self.assertTrue(phrase[:1].isupper(), phrase)

    def test_every_shipped_shape_starts_with_a_capital(self):
        stream = derive.RandomStream()
        for name, structure in grammar.SHAPES.items():
            phrase = grammar.render(structure, grammar.compose(structure, self.pools, stream))
            self.assertTrue(phrase[:1].isupper(), f"{name}: {phrase}")

    def test_a_sentence_initial_content_slot_draws_one_case(self):
        for slot in grammar.CASED:
            pool = grammar.initial_pool(slot, self.pools[slot])
            self.assertEqual(len(pool), len(self.lower[slot]), slot)
            self.assertFalse(any(grammar.is_capitalized(word) for word in pool), slot)

    def test_a_sentence_initial_function_slot_is_untouched(self):
        for slot in ("article", "preposition", "copula", "pronoun", "day"):
            self.assertEqual(grammar.initial_pool(slot, self.pools[slot]), self.pools[slot], slot)

    def test_the_capital_costs_nothing_where_a_determiner_leads(self):
        for words in range(3, 25):
            structure = grammar.structure_of_length(words)
            if structure[0] in grammar.CASED:
                continue
            naive = entropy.bits_for([len(grammar.drawn_from(s, self.pools))
                                      for s in structure if not grammar.repeats(s)])
            self.assertAlmostEqual(grammar.structure_bits(structure, self.pools), naive, places=9,
                                   msg=f"--words {words}")

    def test_the_capital_costs_exactly_one_bit_where_a_content_word_leads(self):
        for name, structure in grammar.SHAPES.items():
            if structure[0] not in grammar.CASED:
                continue
            naive = entropy.bits_for([len(grammar.drawn_from(s, self.pools))
                                      for s in structure if not grammar.repeats(s)])
            self.assertAlmostEqual(grammar.structure_bits(structure, self.pools), naive - 1,
                                   places=9, msg=name)

    def test_every_structure_the_cli_builds_leads_with_a_function_word(self):
        for structure in grammar.STRUCTURES:
            self.assertNotIn(structure[0], grammar.CASED, "-".join(structure))

    def test_a_drawn_word_is_never_capitalized_in_first_position(self):
        stream = derive.RandomStream()
        structure = ("bare_plural", "verb")
        for _ in range(200):
            words = grammar.compose(structure, self.pools, stream)
            self.assertFalse(grammar.is_capitalized(words[0]), words)

    def test_an_survives_the_sentence_capital(self):
        singular = ("a", grammar.SINGULAR)
        self.assertEqual(grammar.render(("article", "noun"), [singular, "apple"]), "An apple")
        self.assertEqual(grammar.render(("article", "noun"), [singular, "Apple"]), "An Apple")
        self.assertEqual(grammar.render(("article", "noun"), [singular, "moth"]), "A moth")

    def test_dice_mode_rolls_the_same_pool_the_sampler_draws_from(self):
        structure = ("bare_plural", "verb")
        pool = grammar.pool_for(structure, 0, self.pools)
        rolls = io.StringIO("1" * dice.dice_needed(len(pool)) + "\n"
                            + "1" * dice.dice_needed(len(self.pools["verb"])) + "\n")
        words = main.roll_phrase(structure, self.pools, io.StringIO(), rolls)
        self.assertEqual(words[0], pool[0])
        self.assertFalse(grammar.is_capitalized(words[0]))


class ProperNouns(unittest.TestCase):
    """One draw, one chunk, however many words the name happens to take."""

    def setUp(self):
        self.pools = grammar.build_pools()
        self.proper = self.pools["proper"]

    def test_the_list_is_dice_clean(self):
        count, span, accepted = dice.reach(len(self.proper))
        self.assertEqual(len(self.proper), 6 ** 4)
        self.assertEqual(accepted, span)
        self.assertEqual(count, 4)

    def test_every_entry_is_a_name_and_a_number(self):
        for entry in self.proper:
            self.assertIsInstance(entry, tuple, entry)
            name, number = entry
            self.assertIn(number, (grammar.SINGULAR, grammar.PLURAL), name)

    def test_every_name_is_capitalized_after_any_determiner(self):
        for name, _ in self.proper:
            head = name[4:] if name.startswith("the ") else name
            self.assertTrue(head[:1].isupper(), name)

    def test_a_determiner_is_part_of_the_name(self):
        """The slot is bare, so a name that wants "the" carries it in the entry."""
        self.assertIn(("the Great Smoky Mountains", grammar.PLURAL), self.proper)
        self.assertIn(("the Boston Herald", grammar.SINGULAR), self.proper)
        self.assertIn(("Grand Cayman", grammar.SINGULAR), self.proper)
        leading = [name for name, _ in self.proper if name.startswith("the ")]
        self.assertGreater(len(leading), 100)
        for name in leading:
            self.assertTrue(name[4:5].isupper(), name)

    def test_a_plural_name_is_tagged_plural(self):
        tags = dict(self.proper)
        for name in ("the Alps", "the Andes", "the Great Lakes", "the Himalayas", "the Rockies"):
            self.assertEqual(tags[name], grammar.PLURAL, name)
        for name in ("the Netherlands", "the Philippines", "the Bahamas"):
            self.assertEqual(tags[name], grammar.SINGULAR, f"{name} takes a singular verb")

    def test_names_are_unique(self):
        names = [name for name, _ in self.proper]
        self.assertEqual(len(set(names)), len(names))

    def test_no_name_carries_punctuation_a_user_must_type(self):
        for name, _ in self.proper:
            self.assertRegex(name, r"^(the )?[A-Za-z][A-Za-z-]*( [A-Za-z-]+)*$", name)

    def test_the_slot_is_bare_chunked_and_uncased(self):
        self.assertIn("proper", grammar.BARE)
        self.assertIn("proper", grammar.CHUNKED)
        self.assertNotIn("proper", grammar.CASED)

    def test_the_list_carries_no_case_bit(self):
        self.assertEqual(grammar.build_pools(mixed_case=False)["proper"], self.proper)

    def test_the_tagged_number_governs_the_verb(self):
        plural = ("the Great Smoky Mountains", grammar.PLURAL)
        singular = ("the Boston Herald", grammar.SINGULAR)
        structure = ("proper", "verb")
        self.assertEqual(grammar.render(structure, [plural, "smell"]),
                         "The Great Smoky Mountains smell")
        self.assertEqual(grammar.render(structure, [singular, "report"]),
                         "The Boston Herald reports")

    def test_a_proper_object_does_not_take_over_the_subject(self):
        structure = ("bare_plural", "verb", "preposition", "proper", "conjunction", "verb")
        words = ["camel", "walk", "through", ("the Alps", grammar.PLURAL), "and", "rest"]
        self.assertEqual(grammar.render(structure, words),
                         "Camels walk through the Alps and rest")
        words = ["camel", "walk", "through", ("Tokyo", grammar.SINGULAR), "and", "rest"]
        self.assertEqual(grammar.render(structure, words),
                         "Camels walk through Tokyo and rest")

    def test_the_shapes_reach_the_phrases_they_were_drawn_from(self):
        self.assertEqual(
            grammar.render(grammar.SHAPES["smoky"],
                           [("the Great Smoky Mountains", grammar.PLURAL), "smell", "like",
                            "marshmallow"]),
            "The Great Smoky Mountains do not smell like marshmallow")
        self.assertEqual(
            grammar.render(grammar.SHAPES["cayman"],
                           ["we", "vacation", "in", ("Grand Cayman", grammar.SINGULAR)]),
            "We are vacationing in Grand Cayman")

    def test_a_proper_slot_is_one_chunk_however_many_words(self):
        self.assertEqual(grammar.chunks(("proper",)), 1)
        self.assertEqual(grammar.chunks(grammar.SHAPES["cayman"]), 2)

    def test_words_keeps_its_exact_length_guarantee(self):
        stream = derive.RandomStream()
        for words in range(2, 25):
            structure = grammar.structure_of_length(words)
            self.assertNotIn("proper", structure, f"--words {words}")
            phrase = grammar.render(structure, grammar.compose(structure, self.pools, stream))
            self.assertEqual(len(phrase.split()), words)


class SubjectAgreement(unittest.TestCase):
    """The subject is the first nominal of a clause, not the most recent one."""

    def test_a_nominal_inside_a_prepositional_phrase_is_not_the_subject(self):
        structure = grammar.SHAPES["vessels"]
        words = ["vessel", "of", "fortune", "be", "soft-spoken", "and", "polite"]
        self.assertEqual(grammar.render(structure, words),
                         "Vessels of fortune are soft-spoken and polite")

    def test_a_nominal_after_a_verb_is_not_the_subject(self):
        structure = ("bare_plural", "verb", "mass", "conjunction", "verb")
        words = ["camel", "kick", "carbon", "and", "rest"]
        self.assertEqual(grammar.render(structure, words), "Camels kick carbon and rest")

    def test_a_new_clause_may_name_a_new_subject(self):
        structure = ("bare_plural", "verb", "subordinator", "article", "noun", "verb")
        words = ["camel", "rest", "while", ("the", grammar.SINGULAR), "clock", "tick"]
        self.assertEqual(grammar.render(structure, words), "Camels rest while the clock ticks")

    def test_a_clause_without_a_new_subject_carries_the_old_one(self):
        # Both ways a clause carries the subject forward, in one shape. "and" reopens
        # the role and nothing claims it before "return"; the clause before it has no
        # conjunction, so the role never reopens and "college" cannot take it. Either
        # way "responsibility" is still the subject at the end.
        structure = grammar.SHAPES["fiscal"]
        words = ["fiscal", "responsibility", "begin", "at", "youth", "fade", "in",
                 "college", "and", "return", "in", "adulthood"]
        self.assertEqual(
            grammar.render(structure, words),
            "Fiscal responsibility begins at youth has faded in college "
            "and returns in adulthood")

    def test_a_coordinated_clause_carries_the_subject_with_no_conjunction(self):
        structure = ("bare_plural", "verb", "perfect", "preposition", "mass")
        words = ["camel", "rest", "fade", "in", "college"]
        self.assertEqual(grammar.render(structure, words),
                         "Camels rest have faded in college")

    def test_every_baseline_shape_renders_its_own_baseline_agreement(self):
        structure = grammar.SHAPES["aunt"]
        words = [("your", grammar.SINGULAR), "aunt", "plant", "silver", "maple", "in",
                 ("a", grammar.SINGULAR), "corner", "of", ("her", grammar.SINGULAR), "garden",
                 "on", "Tuesday"]
        self.assertEqual(grammar.render(structure, words),
                         "Your aunt plants silver maples in a corner of her garden on Tuesday")


class ClauseSets(unittest.TestCase):
    """The three sets in grammar are the whole subject rule. A slot must be in the
    right ones, and a new slot that is in none of them is almost certainly a bug."""

    def test_the_sets_do_not_overlap(self):
        self.assertEqual(set(grammar.NOMINAL) & set(grammar.CLOSES_SUBJECT), set())
        self.assertEqual(set(grammar.NOMINAL) & set(grammar.OPENS_CLAUSE), set())
        self.assertEqual(set(grammar.CLOSES_SUBJECT) & set(grammar.OPENS_CLAUSE), set())

    def test_every_bare_or_determined_noun_slot_can_be_a_subject(self):
        for slot in ("noun", "bare_plural", "proper", "mass", "day", "bare_noun"):
            self.assertIn(slot, grammar.NOMINAL, slot)

    def test_a_slot_that_governs_agreement_is_classified(self):
        classified = set(grammar.NOMINAL) | set(grammar.CLOSES_SUBJECT) | set(grammar.OPENS_CLAUSE)
        unclassified = {grammar.base_slot(slot) for structure in grammar.SHAPES.values()
                        for slot in structure if not grammar.repeats(slot)} - classified
        # Only slots that cannot bear on agreement may sit outside the three sets.
        self.assertEqual(unclassified, {"article", "adjective", "adverb", "copula"})

    def test_the_rule_is_documented_where_it_is_implemented(self):
        source = (Path(__file__).resolve().parent.parent / "sentenceware" / "grammar.py").read_text()
        self.assertIn("Clause structure", source)
        self.assertIn("vessels of fortune are soft-spoken", source)
        self.assertIn('open_subject = True  # see "Clause structure" above', source)


class ProperNounSlots(unittest.TestCase):
    """A proper noun's capital is fixed by the slot, so it is stored, not drawn."""

    def setUp(self):
        self.pools = grammar.build_pools()
        self.lower = grammar.build_pools(mixed_case=False)

    def test_every_entry_carries_its_capital(self):
        """Stored capitalized, though not always on the first letter -- a compound
        proper noun keeps the determiner English gives it, as in "the Acropolis"."""
        for slot in grammar.PROPER_SLOTS:
            for entry in self.lower[slot]:
                word = entry[0] if isinstance(entry, tuple) else entry
                self.assertNotEqual(word, word.lower(), f"{slot}: {word}")

    def test_the_capital_costs_no_bits(self):
        self.assertEqual(len(self.lower["day"]), 6 ** 2)
        for slot in grammar.PROPER_SLOTS:
            self.assertEqual(self.pools[slot], self.lower[slot], slot)

    def test_a_day_name_reads_as_one_wherever_it_lands(self):
        structure = grammar.SHAPES["aunt"]
        words = [("your", grammar.SINGULAR), "aunt", "plant", "silver", "maple", "in",
                 ("a", grammar.SINGULAR), "corner", "of", ("her", grammar.SINGULAR), "garden",
                 "on", "Tuesday"]
        self.assertTrue(grammar.render(structure, words).endswith("on Tuesday"))

    def test_every_day_name_is_words_a_reader_can_type(self):
        """Letters and single spaces, and a capital on every word but the small ones."""
        for entry in self.lower["day"]:
            words = entry.split(" ")
            self.assertTrue(all(word.isascii() and word.isalpha() for word in words), entry)
            self.assertTrue(all(grammar.is_capitalized(word) for word in words
                                if word not in ("the", "of")), entry)

    def test_a_planned_day_name_is_one_word(self):
        """--words promises a count, so it draws only the names that keep it."""
        planned = grammar.drawn_from("day*1", self.pools)
        self.assertEqual(len(planned), 12)
        self.assertTrue(all(" " not in entry for entry in planned), planned)
        self.assertLess(set(planned), set(self.pools["day"]))

    def test_every_day_name_reads_back_as_one_draw(self):
        for entry in self.pools["day"]:
            last = verify.read(f"we rest on {entry}").words[-1]
            self.assertEqual((last.word, last.reading), (entry, "day"))

    def test_a_day_name_typed_with_its_apostrophe_is_the_same_name(self):
        for typed, entry in (("New Year's Eve", "New Years Eve"),
                             ("New Year\u2019s Day", "New Years Day"),
                             ("Mother's Day", "Mothers Day"),
                             ("Valentine's Day", "Valentines Day"),
                             ("St. Patrick's Day", "St Patricks Day"),
                             ("Indigenous Peoples' Day", "Indigenous Peoples Day"),
                             ("Presidents' Day", "Presidents Day")):
            self.assertIn(entry, self.pools["day"])
            for mixed_case in (True, False):
                self.assertEqual(verify.read(f"we rest on {typed}", mixed_case),
                                 verify.read(f"we rest on {entry}", mixed_case), typed)

    def test_the_seven_weekdays_are_all_day_names(self):
        weekdays = {datetime(2026, 9, 7 + offset).strftime("%A") for offset in range(7)}
        self.assertLessEqual(weekdays, set(self.lower["day"]))

    def test_a_day_name_costs_more_than_it_carries(self):
        """Why one length is allowed a chunk more, and why a longer list is no way out.

        It spends a chunk like a content word and is worth less than one, and the
        difference is the whole of what showing it costs.
        """
        content = entropy.bits_for([len(self.pools["noun"])])
        carried = entropy.bits_for([len(grammar.drawn_from("day*1", self.pools))])
        self.assertEqual(grammar.chunks(("day*1",)), grammar.chunks(("noun",)))
        self.assertAlmostEqual(content - carried, 7.8, places=1)

    def test_the_date_key_does_not_read_the_wordlist(self):
        """The key names a weekday too, and the two representations are separate.

        If the key ever sourced its weekday from the pool, recasing the pool would
        rotate every derived phrase. It builds the name from strftime instead, so
        the lists can be edited freely.
        """
        source = (Path(__file__).resolve().parent.parent / "sentenceware" / "functions.py").read_text()
        self.assertNotIn("_days", source)
        self.assertNotIn("grammar", source)
        key = functions.date_key(datetime(2026, 9, 8), "day")
        self.assertIn("tuesday", key.split("|") if "|" in key else key.split())
        self.assertNotIn("Tuesday", key)


class DeterminerPlacement(unittest.TestCase):
    """A determiner forces a number; a bare slot cannot take one.

    `render` pluralizes the noun after a plural determiner, so "many" in front of a
    mass noun asks for a plural that does not exist, and in front of a compound
    proper noun contradicts the number the entry already carries. Nothing in the
    renderer refuses it -- the shapes simply never do it. This asserts that, so a
    shape that gets it wrong fails here instead of rendering "many carbon".
    """

    def offenders(self, structure):
        found = []
        for index, slot in enumerate(structure[:-1]):
            if slot != "article":
                continue
            target = grammar.base_slot(structure[grammar.source_slot(structure, index + 1)])
            if target in grammar.BARE:
                found.append((index, target))
        return found

    def assertNoDeterminedBareSlot(self, label, structure):
        self.assertEqual(self.offenders(structure), [], f"{label}: {' '.join(structure)}")

    def test_the_shipped_shapes_keep_their_bare_slots_bare(self):
        for name, structure in grammar.SHAPES.items():
            self.assertNoDeterminedBareSlot(name, structure)

    def test_growing_a_shape_never_puts_a_determiner_before_a_bare_slot(self):
        for name in grammar.SHAPES:
            for budget in range(1, grammar.RECALL_BUDGET + 4):
                self.assertNoDeterminedBareSlot(f"{name}@{budget}", grammar.grow(name, budget))

    def test_every_structure_the_generator_may_draw(self):
        for index, structure in enumerate(grammar.candidate_structures()):
            self.assertNoDeterminedBareSlot(f"candidate {index}", structure)

    def test_every_length_the_cli_will_build(self):
        for length in range(grammar.MINIMUM, 25):
            self.assertNoDeterminedBareSlot(f"--words {length}",
                                            grammar.structure_of_length(length))

    def test_the_check_would_catch_a_bad_shape(self):
        self.assertEqual(self.offenders(("article", "mass", "verb")), [(0, "mass")])
        self.assertEqual(self.offenders(("mass", "verb", "article", "=0")), [(2, "mass")])
        self.assertEqual(self.offenders(("article", "noun", "verb")), [])

    def test_the_constraint_is_documented_where_it_is_implemented(self):
        source = (Path(__file__).resolve().parent.parent / "sentenceware" / "grammar.py").read_text()
        self.assertIn("BARE is a promise to the renderer", source)


class AmericanSpelling(unittest.TestCase):
    """Prose is American English, and so are the word lists it describes.

    A denylist rather than a rule, because there is no rule: -ise is right in
    "surprise" and wrong in the -ize verbs, and only a dictionary knows which. These
    are the forms that were actually in the repository, so the check holds the ground
    that was taken rather than guessing at ground nobody has stood on.
    """

    # Every -ize word here; the spelling to reject is derived from it. Written this way
    # because this file is prose too, and a denylist spelled out in full would be the
    # first thing its own check tripped over.
    IZE = ("capitalize", "capitalized", "capitalizes", "capitalization",
           "customization", "memorize", "memorized", "memorizing", "normalize",
           "normalized", "normalizes", "normalizing", "normalization", "pluralize",
           "pluralized", "pluralizes", "randomize", "randomizing", "recognizable")

    # The rest, split into a stem and an ending for the same reason.
    SPLIT = (("judge", "ment", "judgment"), ("licen", "ce", "license"),
             ("behavi", "our", "behavior"), ("col", "our", "color"),
             ("cent", "re", "center"), ("defen", "ce", "defense"),
             ("analy", "se", "analyze"), ("whil", "st", "while"),
             ("among", "st", "among"), ("gr", "ey", "gray"))

    def denylist(self):
        """Each spelling to reject, with the one to use instead."""
        pairs = {word.replace("z", "s"): word for word in self.IZE}
        pairs.update({stem + ending: american for stem, ending, american in self.SPLIT})
        return pairs

    def prose(self):
        """Everything written for a reader: the README, the design, the modules, the tools, here.

        The word lists are data rather than prose and are checked separately, and
        CLAUDE.md belongs to the repository owner.
        """
        root = Path(__file__).resolve().parent.parent
        return ([root / "README.md", root / "docs" / "design.md"] + sorted((root / "sentenceware").glob("[a-z]*.py"))
                + sorted((root / "tools").glob("*.py")) + [Path(__file__)])

    def test_no_british_spelling_survives_in_prose(self):
        deny = self.denylist()
        for path in self.prose():
            words = set(re.findall(r"[a-z]+", path.read_text().lower()))
            for british in sorted(deny):
                self.assertNotIn(british, words, f"{path.name}: use {deny[british]!r}")

    def test_the_check_would_catch_one(self):
        # A denylist is worth what its matching is worth, so the matching is tested.
        deny = self.denylist()
        self.assertIn("normali" + "sed", deny)
        self.assertEqual(deny["normali" + "sed"], "normalized")
        words = set(re.findall(r"[a-z]+", "The phrase is normali" + "sed before use."))
        self.assertTrue(words & set(deny))

    def test_the_denylist_names_a_real_replacement_for_each_entry(self):
        for british, american in self.denylist().items():
            self.assertNotEqual(british, american)
            self.assertRegex(american, r"^[a-z]+$")

    def test_the_word_lists_are_american_too(self):
        """Spot checks, and the British form derived rather than written.

        Two families cover what a British list would differ on here: -or against -our,
        and the -ize verbs. Each entry named is really in the list it is named under.
        """
        pools = grammar.build_pools(mixed_case=False)
        for slot, american in (("noun", "demeanor"), ("noun", "harbor"),
                               ("verb", "color"), ("verb", "flavor")):
            self.assertIn(american, pools[slot], f"{slot}: {american}")
            self.assertNotIn(american[:-2] + "our", pools[slot], slot)
        for slot, american in (("verb", "analyze"), ("verb", "apologize"),
                               ("verb", "memorize"), ("verb", "normalize")):
            if american in pools[slot]:
                self.assertNotIn(american.replace("z", "s"), pools[slot], slot)
        # One-offs, where only the presence of the American spelling is worth stating.
        for slot, american in (("noun", "offense"), ("noun", "mold"),
                               ("noun", "omelet"), ("adjective", "gray")):
            self.assertIn(american, pools[slot], f"{slot}: {american}")


class SupportedPython(unittest.TestCase):
    """The supported versions are stated in five places. They drift.

    pyproject.toml declares the floor and is the one a consumer reads; the lockfile is
    resolved against it; .python-version pins development to the newest; CI tests every
    minor release from the floor to the pin; the README says so.
    """

    def setUp(self):
        self.root = Path(__file__).resolve().parent.parent

    def floor(self, name):
        text = (self.root / name).read_text()
        return re.search(r'^requires-python = ">=(3\.\d+)"$', text, re.MULTILINE).group(1)

    def matrix(self):
        text = (self.root / ".github" / "workflows" / "tests.yml").read_text()
        return re.findall(r'"(3\.\d+)"', re.search(r"python-version: \[(.*)\]", text).group(1))

    @staticmethod
    def minor(version):
        return int(version.split(".")[1])

    def test_the_lockfile_is_resolved_against_the_declared_floor(self):
        self.assertEqual(self.floor("uv.lock"), self.floor("pyproject.toml"))

    def test_ci_tests_every_release_from_the_floor_to_the_pin(self):
        floor = self.minor(self.floor("pyproject.toml"))
        pin = self.minor((self.root / ".python-version").read_text().strip())
        self.assertEqual([self.minor(v) for v in self.matrix()], list(range(floor, pin + 1)))

    def test_the_readme_states_the_range_ci_tests(self):
        matrix = self.matrix()
        readme = (self.root / "README.md").read_text()
        self.assertIn(f"Python {matrix[0]} through {matrix[-1]}", " ".join(readme.split()))


class PinnedTooling(unittest.TestCase):
    """What CI runs is fixed, and what it resolves has been public for a week."""

    def setUp(self):
        self.root = Path(__file__).resolve().parent.parent
        self.workflows = {path.name: path.read_text()
                          for path in sorted((self.root / ".github" / "workflows").glob("*.yml"))}

    def test_every_action_is_pinned_by_commit(self):
        for name, text in self.workflows.items():
            used = [line for line in re.findall(r"uses: (.+)$", text, re.M)
                    if not line.startswith("./")]
            self.assertTrue(used, name)
            for line in used:
                self.assertRegex(line, r"^[\w./-]+@[0-9a-f]{40}  # v\d+\.\d+\.\d+$", name)

    def test_every_workflow_installs_the_same_uv(self):
        versions = set()
        for name, text in self.workflows.items():
            pinned = re.findall(r"setup-uv@.+\n +with:\n +version: \"(\d+\.\d+\.\d+)\"$", text, re.M)
            self.assertEqual(len(pinned), text.count("setup-uv@"), name)
            versions.update(pinned)
        self.assertEqual(len(versions), 1, versions)

    def test_the_waiting_period_holds_everywhere(self):
        """uvx ignores the one in pyproject.toml, so each workflow repeats it."""
        project = (self.root / "pyproject.toml").read_text()
        self.assertIn('[tool.uv]\nexclude-newer = "7 days"\n', project)
        for name, text in self.workflows.items():
            self.assertIn("\nenv:\n  UV_EXCLUDE_NEWER: 7 days\n", text, name)


class RecordConventions(unittest.TestCase):
    """The version-control record carries the owner's name and nobody else's."""

    def setUp(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
        import check_record
        self.check = check_record

    def test_an_engineering_message_passes(self):
        message = ("Declare 3.11 as the supported floor\n\n"
                   "The lockfile and CI now agree with pyproject.toml. See CLAU" + "DE.md.\n")
        self.assertEqual(self.check.offenses(message), [])

    def test_each_marker_is_caught(self):
        name = "Clau" + "de"
        for text in (f"Fix it\n\nCo-Authored-By: {name} <noreply@example.com>\n",
                     "Fix it\n\nAgent-Session: https://example.com/abc\n",
                     "Fix it\n\nGenerated with a tool\n",
                     "Fix it \U0001F916\n",
                     f"Ask {name} about it\n"):
            self.assertTrue(self.check.offenses(text), text)

    def test_the_line_of_an_offense_is_reported(self):
        self.assertEqual(self.check.offenses("one\ntwo\nGenerated by hand\n")[0][0], 3)

    def test_an_agent_branch_is_refused(self):
        self.assertTrue(self.check.branch_offense("clau" + "de/fix-floor"))
        self.assertIsNone(self.check.branch_offense("python-floor"))

    def test_only_the_owner_may_author(self):
        for email in self.check.OWNER_EMAILS:
            self.assertIsNone(self.check.author_offense(f"Nicholas Carsner <{email}>"))
        self.assertTrue(self.check.author_offense("Someone Else <nicholascarsner@gmail.com>"))
        self.assertTrue(self.check.author_offense("Nicholas Carsner <noreply@example.com>"))

    def test_an_unwrapped_body_passes(self):
        body = ("## Problem\nOne paragraph, however long, on one line.\n\n"
                "- a list item\n- another\n  - nested\n1. numbered\n\n"
                "| a | b |\n|---|---|\n| 1 | 2 |\n\n> quoted\n\n"
                "```\nfenced code\nmay wrap\n```\n")
        self.assertEqual(self.check.wrapped_lines(body), [])

    def test_a_hard_wrap_is_caught(self):
        self.assertEqual(self.check.wrapped_lines("A paragraph broken\nacross two lines.\n"), [2])
        self.assertEqual(self.check.wrapped_lines("- an item broken\n  across two lines\n"), [2])

    def test_a_hard_break_is_not_a_wrap(self):
        self.assertEqual(self.check.wrapped_lines("first line  \nsecond line\n"), [])

    def test_a_commit_message_may_wrap_but_a_body_may_not(self):
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory) / "text.txt"
            scratch.write_text("Subject\n\nA paragraph broken\nacross two lines.\n")
            self.assertEqual(self.check.main([str(scratch)]), 0)
            with redirect_stderr(io.StringIO()):
                self.assertEqual(self.check.main(["--body", str(scratch)]), 1)

    def test_the_command_fails_on_an_offense(self):
        with tempfile.TemporaryDirectory() as directory:
            scratch = Path(directory) / "message.txt"
            scratch.write_text("Fix it\n\nCo-Authored-By: Someone <a@example.com>\n")
            with redirect_stderr(io.StringIO()):
                self.assertEqual(self.check.main([str(scratch)]), 1)
            scratch.write_text("Fix it\n")
            self.assertEqual(self.check.main([str(scratch)]), 0)


class DocumentedFigures(unittest.TestCase):
    """docs/design.md quotes list sizes, dice counts and reroll rates. They drift."""

    def setUp(self):
        self.design = (Path(__file__).resolve().parent.parent / "docs" / "design.md").read_text()
        self.pools = grammar.build_pools()

    def test_the_dice_table_matches_the_pools(self):
        rows = (("noun", 2592, 5, 0), ("proper", 1296, 4, 0), ("mass", 432, 4, 0),
                ("article", 36, 2, 0), ("preposition", 60, 3, 36),
                ("conjunction", 8, 2, 4), ("day", 36, 2, 0), ("pronoun", 7, 2, 1))
        for slot, size, dice_count, rerolled in rows:
            self.assertEqual(len(self.pools[slot]), size, slot)
            count, span, accepted = dice.reach(size)
            self.assertEqual(count, dice_count, slot)
            self.assertEqual(span - accepted, rerolled, slot)

    def test_the_design_quotes_the_dice_table(self):
        for row in ("| noun, verb, adjective, adverb | 2592 | 5 | none |",
                    "| proper | 1296 | 4 | none |",
                    "| mass | 432 | 4 | none |",
                    "| article | 36 | 2 | none |",
                    "| day | 36 | 2 | none |",
                    "| preposition | 60 | 3 | 36 of 216 |"):
            self.assertIn(row, self.design, row)

    def test_the_design_quotes_the_structure_range(self):
        pools = {"mixed": self.pools, "floor": grammar.build_pools(mixed_case=False)}
        bits = {name: [grammar.structure_bits(s, p) for s in grammar.candidate_structures()]
                for name, p in pools.items()}
        self.assertIn(f"run from {min(bits['mixed']):.1f} to {max(bits['mixed']):.1f} bits",
                      self.design)
        self.assertIn(f"or {min(bits['floor']):.1f} to {max(bits['floor']):.1f} at the "
                      f"normalized floor", self.design)

    def test_the_design_quotes_what_planning_gained(self):
        """The was/now table in "How a length is planned"."""
        was = {6: 55.7, 8: 73.0, 10: 89.5, 13: 111.9, 16: 140.5, 20: 174.2, 24: 208.0}
        note = {13: " recommended", 24: " one chunk more than before"}
        for words, before in was.items():
            structure = grammar.structure_of_length(words)
            now = grammar.structure_bits(structure, self.pools)
            row = (f"| {words} | {before} | {now:.1f} | {grammar.chunks(structure)} |"
                   f"{note.get(words, '')} |")
            self.assertIn(row, self.design, row)

    def test_the_design_quotes_the_week_key_boundary(self):
        """The table in Rotation, where a week key and a day key disagree on the year."""
        rows = (
            (datetime(2026, 12, 28), "Mon 28 Dec 2026", "december, twenty eight"),
            (datetime(2027, 1, 1), "Fri 1 Jan 2027", "january, one"),
            (datetime(2027, 1, 4), "Mon 4 Jan 2027", "january, four"),
        )
        for moment, label, day_parts in rows:
            week = functions.date_key(moment, "week")
            day = functions.date_key(moment, "day")
            year = day.split()[-2:]
            row = f"| {label} | {day_parts}, {' '.join(year)} | {week} |"
            self.assertIn(row, self.design, row)

    def test_the_design_counts_the_compound_proper_nouns(self):
        compound = [word for word, _ in self.pools["proper"] if " " in word]
        prose = " ".join(self.design.split())
        self.assertIn(f"{len(compound)} of the {len(self.pools['proper'])} entries are more "
                      f"than one word", prose)

    def test_the_design_prices_the_affix(self):
        """Every row of the affix table, derived rather than transcribed."""
        symbols = len(affix.SYMBOLS)
        # The two rows the section turns on are bold: the one worth nothing and the
        # one that ships.
        rows = (
            ("a fixed suffix such as `A1!`", 0.0, True),
            ("one random digit", log2(10), False),
            ("one random symbol", log2(symbols), False),
            ("**one upper, one digit, one symbol, fixed order**",
             log2(26 * 10 * symbols), True),
            ("the same, in a random order", log2(26 * 10 * symbols) + log2(6), False),
            ("two random printable characters", log2(entropy.PRINTABLE ** 2), False),
            ("three random printable characters", log2(entropy.PRINTABLE ** 3), False),
        )
        for label, bits, bold in rows:
            shown = f"**{bits:.2f}**" if bold else f"{bits:.2f}"
            self.assertIn(f"| {label} | {shown} |", self.design, label)
        self.assertAlmostEqual(affix.bits(), log2(26 * 10 * symbols))

    def test_the_design_quotes_the_shipped_symbol_set(self):
        self.assertIn(f"What is left is {len(affix.SYMBOLS)} marks", self.design)
        self.assertIn(" ".join(affix.SYMBOLS), self.design)
        self.assertIn(f"costs {log2(len(string.punctuation)) - log2(len(affix.SYMBOLS)):.2f} "
                      f"bits against the full {len(string.punctuation)}", self.design)

    def test_the_design_quotes_what_the_affix_adds(self):
        plain = grammar.structure_bits(grammar.structure_of_length(13), self.pools)
        folded = grammar.structure_bits(grammar.structure_of_length(13),
                                        grammar.build_pools(mixed_case=False))
        prose = " ".join(self.design.split())
        self.assertIn(f"**+{affix.bits():.2f} bits**", prose)
        self.assertIn(f"is {plain + affix.bits():.1f} bits, and "
                      f"{folded + affix.bits():.1f} if the receiving system normalizes", prose)

    def shape_rows(self, pattern):
        """Table rows whose first cell names a shipped shape, and nothing else."""
        rows = [row for row in re.findall(pattern, self.design, re.M)
                if row[0] in grammar.SHAPES]
        self.assertTrue(rows, pattern)
        return rows

    def assertRanked(self, rows, structure_for):
        # The design measures against the lowercase pools, which is the floor a
        # normalizing system leaves: the figure that holds however the phrase is drawn.
        pools = grammar.build_pools(mixed_case=False)
        previous = None
        for name, words, chunked, bits, strength in rows:
            structure = structure_for(name)
            self.assertEqual(int(words), grammar.word_count(structure), name)
            self.assertEqual(int(chunked), grammar.chunks(structure), name)
            measured = grammar.structure_bits(structure, pools)
            self.assertAlmostEqual(measured, float(bits), places=1, msg=name)
            self.assertEqual(strength, entropy.strength(measured), name)
            if previous is not None:
                self.assertLessEqual(measured, previous, f"{name} is out of rank")
            previous = measured

    def test_the_design_writes_out_every_baseline_in_full(self):
        """The table of phrases the shapes came from, row by row rather than in bulk."""
        self.assertEqual(dict(self.shape_rows(r"^\| (\w+) \| ([a-z'\- ]+) \|$")),
                         dict(grammar.BASELINES))

    def test_the_design_ranks_the_shapes_as_written(self):
        rows = self.shape_rows(
            r"^\| (\w+) \| ([a-z'\- ]+) \| (\d+) \| (\d+) \| ([\d.]+) \| (\w[\w ]*) \|$")
        for name, baseline, *_ in rows:
            self.assertEqual(baseline, grammar.BASELINES[name], name)
        self.assertRanked([(row[0],) + row[2:] for row in rows], grammar.SHAPES.get)

    def test_the_design_ranks_the_shapes_grown(self):
        rows = self.shape_rows(r"^\| (\w+) \| (\d+) \| (\d+) \| ([\d.]+) \| (\w[\w ]*) \|$")
        self.assertRanked(rows, grammar.grow)

    def test_the_design_counts_the_irregular_participles(self):
        self.assertIn(f"table holds {len(grammar.IRREGULAR_PARTICIPLES)} irregulars", self.design)
        self.assertIn(f"which holds {len(grammar.IRREGULAR_PLURALS)}", self.design)
        self.assertIn(f"the {len(grammar.FINAL_STRESS)} longer verbs", self.design)
        doubling = sum(1 for v in grammar.build_pools(mixed_case=False)["verb"]
                       if grammar.doubles_final_consonant(v))
        self.assertIn(f"{doubling} of the 1296 verbs double", self.design)

    def test_the_design_prices_every_verb_phrase_slot(self):
        pools = grammar.build_pools()
        rows = re.findall(r"^\| `([a-z!]+)` \| `[^`]+` \| (\d+) \| (\d+) \| ([\d.]+) \|$",
                          self.design, re.M)
        self.assertEqual(len(rows), 7, rows)
        for slot, words, chunked, bits in rows:
            self.assertEqual(grammar.slot_width(slot), int(words), slot)
            self.assertEqual(grammar.chunks((slot,)), int(chunked), slot)
            # Not structure_bits of a one-slot structure: that slot is sentence-
            # initial, where a cased pool halves and a content word is worth 10.34.
            self.assertAlmostEqual(entropy.bits_for([len(grammar.drawn_from(slot, pools))]),
                                   float(bits), places=2, msg=slot)

    def test_the_design_names_the_copula_lemmas_the_progressive_cannot_use(self):
        pools = grammar.build_pools(mixed_case=False)
        quoted = re.search(r"the copula list holds eight lemmas — (.+?) — so drawing",
                           self.design, re.S).group(1)
        named = set(re.findall(r"`(\w+)`", quoted))
        self.assertEqual(named, set(pools["copula"]))
        self.assertIn(grammar.PROGRESSIVE_AUXILIARY, named)

    def test_the_design_quotes_the_verbs_the_passive_would_break_on(self):
        verbs = set(grammar.build_pools(mixed_case=False)["verb"])
        quoted = re.search(r"Seventeen were not: \*(.+?)\*\.", self.design, re.S).group(1)
        sampled = [word.strip() for word in quoted.replace("\n", " ").split(",")]
        self.assertEqual(len(sampled), 17, sampled)
        self.assertEqual([w for w in sampled if w not in verbs], [])

    def test_the_design_counts_the_determiners(self):
        from sentenceware._articles import article
        drawn = set(article) - set(grammar.SPELLING_ONLY)
        self.assertIn(f"The article list holds {len(article)} words", self.design)
        self.assertIn(f"so {len(drawn)} are drawn", self.design)
        self.assertIn(f"That makes {len(grammar.determiners())} entries", self.design)

    def test_the_design_quotes_the_list_sizes(self):
        """The table opening "Word lists". Sizes move whenever a list does."""
        rows = (
            ("noun, verb, adjective, adverb", "noun", "1296 each", 5),
            ("proper", "proper", "1296", 4),
            ("mass", "mass", "216", 4),
            ("preposition", "preposition", "60", 3),
            ("article", "article", "26", 2),
            ("day", "day", "36", 2),
            ("conjunction, copula, subordinator", "conjunction", "8 each", 2),
            ("pronoun", "pronoun", "7", 2),
        )
        for label, slot, written, dice_count in rows:
            size = len(self.pools[slot])
            self.assertEqual(dice.dice_needed(size), dice_count, slot)
            fixed = "English" if slot in ("preposition", "article", "conjunction",
                                          "pronoun") else None
            row = f"| {label} | {written} | {size} | {dice_count} | {log2(size):.2f} | "
            self.assertIn(row, self.design, row)
            if fixed:
                self.assertIn(row + f"{fixed} |", self.design, row)

    def test_the_design_counts_the_lists(self):
        """Thirteen lists: every slot that owns one, not the three that borrow."""
        owned = set(self.pools) - set(grammar.SLOT_SOURCE)
        self.assertIn(f"{functions.spelled_out_value(len(owned)).capitalize()} lists",
                      self.design)

    def test_the_design_describes_the_proper_nouns_it_has(self):
        """Width breakdown, determiner count and plural count, all from the list."""
        names = [name for name, _ in self.pools["proper"]]
        widths = Counter(len(name.split()) for name in names)
        prose = " ".join(self.design.split())
        self.assertIn(f"{widths[1]} are a single word, {widths[2]} two, {widths[3]} "
                      f"three, {widths[4]} four", prose)
        self.assertIn(f"average {sum(widths.elements()) / len(names):.2f}", prose)
        determined = sum(1 for name in names if name.startswith("the "))
        plural = sum(1 for _, number in self.pools["proper"] if number == grammar.PLURAL)
        self.assertIn(f"{plural} entries are", prose)
        self.assertIn(f"{determined} begin with *the*", prose)
        self.assertIn(f"| 1 (`Tokyo`, `Afghanistan`) | {widths[1]} |", self.design)
        self.assertIn(f"| 2 (`Grand Cayman`, `Marie Curie`) | {widths[2]} |", self.design)

    def test_the_design_gives_thirteen_words_one_figure(self):
        """The recommended length is quoted in several sections, and they drifted apart."""
        thirteen = grammar.structure_of_length(13)
        cased = grammar.structure_bits(thirteen, grammar.build_pools())
        folded = grammar.structure_bits(thirteen, grammar.build_pools(mixed_case=False))
        prose = " ".join(self.design.split())
        self.assertIn(f"carries {cased:.1f} bits rather than {folded:.1f}.", prose)
        self.assertIn(f"entropy {cased:.1f} bits ({entropy.strength(cased)});", prose)
        self.assertIn(f"{folded:.1f} bits ({entropy.strength(folded)}) {main.FOLDED}", prose)
        self.assertIn(f"characters and is worth {cased:.1f} bits,", prose)

    def test_the_design_agrees_with_itself_on_ten_words(self):
        floor = grammar.structure_bits(grammar.structure_of_length(10),
                                       grammar.build_pools(mixed_case=False))
        span = entropy.describe(entropy.outlasts(floor, main.GUESS_RATE))
        self.assertIn(f"| `--words 10` | {floor:.1f} | 6 | {span} |", self.design)
        self.assertIn(f"17,123 and {span}.", " ".join(self.design.split()))

    def test_the_design_quotes_the_vocabulary_swap(self):
        """Thirteen words came in and thirteen went out. Both halves are checkable."""
        content = set(self.pools["noun"]) | set(self.pools["adjective"])
        added = ("aunt", "camel", "college", "corner", "eye", "fortune", "maple", "mother",
                 "noise", "fiscal", "silver", "soft-spoken", "watchful")
        removed = ("xebec", "windlass", "lariat", "quotient", "nautilus", "udder", "yardarm",
                   "lozenge", "iceboat", "cadenced", "dockside", "gabled", "nettled")
        for word in added:
            self.assertIn(word, content, word)
            self.assertIn(f"*{word}*", self.design, word)
        for word in removed:
            self.assertNotIn(word, content, word)
            self.assertIn(f"*{word}*", self.design, word)

    def test_every_test_the_design_names_exists(self):
        """The enforcement table cites tests by name. A rename would strand a row."""
        cited = re.findall(r"`(\w+)\.(test_\w+)`", self.design)
        self.assertNotEqual(cited, [], "the enforcement table went missing")
        module = sys.modules[__name__]
        for class_name, test_name in cited:
            case = getattr(module, class_name, None)
            self.assertIsNotNone(case, f"no such test class: {class_name}")
            self.assertTrue(hasattr(case, test_name), f"{class_name}.{test_name}")
        # A row may name a second test on the same class without repeating the class.
        for test_name in re.findall(r", `(test_\w+)`", self.design):
            self.assertTrue(any(hasattr(getattr(module, name), test_name)
                                for name, _ in cited if hasattr(module, name)),
                            test_name)

    def test_the_design_prices_every_baseline(self):
        """The ceiling table in "What the baselines are worth", and its ranking."""
        rows = self.shape_rows(r"^\| (\w+) \| ([\d.]+) \| ([\d.]+) \| (\d+) \|$")
        self.assertEqual(len(rows), len(grammar.BASELINES))
        previous = None
        for name, ceiling, drawn, unread in rows:
            report = verify.read(grammar.BASELINES[name])
            self.assertAlmostEqual(report.bits, float(ceiling), places=1, msg=name)
            self.assertEqual(report.unread, int(unread), name)
            grown = grammar.structure_bits(grammar.grow(name), self.pools)
            self.assertAlmostEqual(grown, float(drawn), places=1, msg=name)
            # The claim the table is making: a phrase somebody wrote is worth less
            # than the same skeleton drawn. It holds for all ten, so it is asserted
            # for all ten rather than quoted for the ones where it is widest.
            self.assertLess(report.bits, grown, name)
            if previous is not None:
                self.assertLessEqual(report.bits, previous, f"{name} is out of rank")
            previous = report.bits

    def test_the_design_counts_the_structures_that_pay_for_the_capital(self):
        """The count under "The sentence capital", at the default target."""
        eligible = grammar.eligible_structures(self.pools, main.DEFAULT_TARGET_BITS)
        paying = [s for s in eligible if grammar.base_slot(s[0]) in grammar.CASED]
        self.assertIn(f"{len(paying)} of its {len(eligible)} eligible structures pay the bit",
                      " ".join(self.design.split()))
        lengths = [str(n) for n in range(grammar.MINIMUM, 31)
                   if grammar.base_slot(grammar.structure_of_length(n)[0]) in grammar.CASED]
        self.assertIn(f"only at {', '.join(lengths[:-1])} and {lengths[-1]}.",
                      " ".join(self.design.split()))

    def test_the_design_quotes_the_worked_verification(self):
        """The example run under "Verifying a phrase you chose", line by line."""
        phrase = "crafty quiet camels kick carbon quickly"
        self.assertIn(f'echo "{phrase}" | uvx sentenceware --verify', self.design)
        report = verify.read(phrase)
        column = max(len(word.word) for word in report.words)
        for word in report.words:
            self.assertIn(f"{word.word:<{column}}  {word.reading:<9}{word.bits:>7.1f}",
                          self.design, word.word)
        folded = verify.read(phrase, mixed_case=False)
        self.assertIn(f"at most {report.bits:.1f} bits ({entropy.strength(report.bits)});",
                      self.design)
        self.assertIn(f"at most {folded.bits:.1f} bits ({entropy.strength(folded.bits)}) "
                      f"{main.FOLDED}", self.design)

    def test_the_design_quotes_only_words_that_are_really_in_no_list(self):
        """The words it names as unread, and the count it gives the answer baseline."""
        for word in ("marshmallows", "adulthood", "we'll", "she'd", "can't"):
            self.assertIn(f"`{word}`", self.design)
            self.assertEqual(verify.read(word).unread, 1, word)
        baseline = grammar.BASELINES["answer"]
        drawn = [word for word in verify.read(baseline).words
                 if word.reading not in (None, verify.ECHO, verify.SUPPLIED)]
        self.assertIn(f"`answer` says {SPELLED[len(drawn)]} distinct words in "
                      f"{SPELLED[len(baseline.split())]}", self.design)


class UserGuide(unittest.TestCase):
    """The README is what PyPI shows. Its figures and examples are held to the code."""

    def setUp(self):
        self.readme = (Path(__file__).resolve().parent.parent / "README.md").read_text()
        self.pools = grammar.build_pools()
        self.folded = grammar.build_pools(mixed_case=False)

    def test_the_first_example_adds_up(self):
        structure = tuple(re.search(r"^structure  (\S+)$", self.readme, re.M).group(1).split("-"))
        chosen = grammar.selection_bits(self.pools, main.DEFAULT_TARGET_BITS)
        self.assertIn(structure, grammar.eligible_structures(self.pools, main.DEFAULT_TARGET_BITS))
        bits = grammar.structure_bits(structure, self.pools) + chosen
        span = entropy.describe(entropy.guesses_at(bits, main.GUESS_RATE))
        self.assertIn(f"entropy    {bits:.1f} bits ({entropy.strength(bits)}); {span} {main.SPEED}\n",
                      self.readme)
        bits = grammar.structure_bits(structure, self.folded) + chosen
        self.assertIn(f"           {bits:.1f} bits ({entropy.strength(bits)}) {main.FOLDED}\n",
                      self.readme)
        phrase = re.search(rf"{main.FOLDED}\n(.+)\n```", self.readme).group(1)
        self.assertEqual(len(phrase.split()), len(structure))
        self.assertEqual(verify.read(phrase).unread, 0)

    def test_the_length_table(self):
        rows = re.findall(r"^\| \**(\d+)\** \| \**([\d.]+)\** \| \**([\d.]+)\** \|$", self.readme, re.M)
        self.assertEqual([int(words) for words, _, _ in rows], [8, 10, 13])
        for words, cased, folded in rows:
            structure = grammar.structure_of_length(int(words))
            self.assertEqual(cased, f"{grammar.structure_bits(structure, self.pools):.1f}", words)
            self.assertEqual(folded, f"{grammar.structure_bits(structure, self.folded):.1f}", words)
        self.assertIn(f"are {entropy.password_bits(16):.1f} bits", self.readme)
        self.assertIn(f"at least {main.DEFAULT_TARGET_BITS} bits", self.readme)

    def test_the_verify_example_is_what_the_command_prints(self):
        phrase = re.search(r'echo "(.+)" \| uvx sentenceware --verify\n', self.readme).group(1)
        out, stdin = io.StringIO(), sys.stdin
        sys.stdin = io.StringIO(phrase + "\n")
        try:
            with redirect_stdout(out), redirect_stderr(io.StringIO()):
                main.main(["--verify"])
        finally:
            sys.stdin = stdin
        self.assertIn("--verify\n" + out.getvalue() + "```", self.readme)

    def test_every_option_is_listed(self):
        text = io.StringIO()
        with redirect_stdout(text), self.assertRaises(SystemExit):
            main.parse_args(["--help"])
        for option in set(re.findall(r"--[a-z]+", text.getvalue())) - {"--help"}:
            self.assertIn(option, self.readme)
        self.assertIn(f"adds {affix.bits():.2f} bits", self.readme)

    def test_the_pinned_version_is_this_one(self):
        project = (Path(__file__).resolve().parent.parent / "pyproject.toml").read_text()
        version = re.search(r'^version = "(.+)"$', project, re.M).group(1)
        self.assertEqual(set(re.findall(r"sentenceware@([\d.]+)", self.readme)), {version})

    def test_no_link_is_relative(self):
        """PyPI shows this page away from the repository, where a relative link is dead."""
        links = re.findall(r"\]\(([^)]+)\)", self.readme)
        self.assertTrue(links)
        for link in links:
            self.assertTrue(link.startswith("https://"), link)


class StructureSelection(unittest.TestCase):
    """The shape is drawn like any other slot, and the date is out of every mode but one."""

    def setUp(self):
        self.pools = grammar.build_pools()

    def run_cli(self, argv, stdin=None):
        out, err = io.StringIO(), io.StringIO()
        stdout, stderr, original = sys.stdout, sys.stderr, sys.stdin
        sys.stdout, sys.stderr = out, err
        if stdin is not None:
            sys.stdin = stdin
        try:
            main.main(argv)
        finally:
            sys.stdout, sys.stderr, sys.stdin = stdout, stderr, original
        return out.getvalue(), err.getvalue()

    def rolls_for(self, target_bits=77.5, index=1):
        lines = []
        candidates = grammar.eligible_structures(self.pools, target_bits)
        lines.append(str(index) * dice.dice_needed(len(candidates)))
        structure = candidates[index - 1]
        for position, _ in enumerate(structure):
            pool = grammar.pool_for(structure, position, self.pools)
            lines.append(str(index) * dice.dice_needed(len(pool)))
        return io.StringIO("\n".join(lines) + "\n")

    def test_the_reported_entropy_includes_the_selection(self):
        _, err = self.run_cli([])
        worth = grammar.selection_bits(self.pools, 77.5)
        self.assertIn(f"possible sentence shapes, which adds {worth:.2f} bits", err)

    def test_words_fixes_the_shape_so_the_selection_is_worth_nothing(self):
        _, err = self.run_cli(["--words", "13"])
        self.assertNotIn("sentence shapes", err)

    def test_random_mode_does_not_print_a_date(self):
        _, err = self.run_cli([])
        self.assertNotIn("date key", err)

    def test_dice_mode_does_not_print_a_date(self):
        _, err = self.run_cli(["--mode", "dice"], self.rolls_for())
        self.assertNotIn("date key", err)

    def test_derived_mode_still_prints_the_date(self):
        os.environ["PASSPHRASE_SECRET"] = "hunter2"
        try:
            _, err = self.run_cli(["--mode", "derived", "--label", "mail"])
        finally:
            del os.environ["PASSPHRASE_SECRET"]
        self.assertIn("date key", err)

    def test_derived_mode_is_still_reproducible(self):
        os.environ["PASSPHRASE_SECRET"] = "hunter2"
        try:
            first, _ = self.run_cli(["--mode", "derived", "--label", "mail", "--quiet"])
            second, _ = self.run_cli(["--mode", "derived", "--label", "mail", "--quiet"])
            other, _ = self.run_cli(["--mode", "derived", "--label", "bank", "--quiet"])
        finally:
            del os.environ["PASSPHRASE_SECRET"]
        self.assertEqual(first, second)
        self.assertNotEqual(first, other)

    def test_dice_mode_rolls_the_structure_before_the_words(self):
        prompts = io.StringIO()
        structure = main.roll_structure(self.pools, 77.5, prompts, self.rolls_for())
        self.assertIn("structure: roll", prompts.getvalue())
        self.assertIn(structure, grammar.eligible_structures(self.pools, 77.5))

    def test_dice_mode_takes_its_shape_off_the_table_not_the_clock(self):
        candidates = grammar.eligible_structures(self.pools, 77.5)
        first = main.roll_structure(self.pools, 77.5, io.StringIO(), self.rolls_for(index=1))
        self.assertEqual(first, candidates[0])
        out, _ = self.run_cli(["--mode", "dice", "--quiet"], self.rolls_for(index=1))
        self.assertEqual(len(out.split()), len(candidates[0]))

    def test_a_roll_outside_the_accepted_range_is_re_prompted(self):
        options = self.pools["preposition"]        # 60 entries, 36 of 216 rerolled
        count, span, accepted = dice.reach(len(options))
        self.assertLess(accepted, span, "this test needs a list that rerolls")
        prompts = io.StringIO()
        rejected = "".join(str(d) for d in dice.index_to_roll(accepted, count))
        source = io.StringIO(f"{rejected}\n" + "1" * count + "\n")
        self.assertEqual(main.roll_choice("preposition", options, prompts, source), options[0])
        self.assertIn("roll again", prompts.getvalue())

    def test_the_selection_matches_what_the_cli_reports(self):
        _, err = self.run_cli([])
        count = len(grammar.eligible_structures(self.pools, 77.5))
        self.assertIn(f"1 of {count} possible", err)


class PlannedLengths(unittest.TestCase):
    """`--words N` plans a sentence rather than looking one up.

    The mapping this replaced knew one arrangement per length, and six of the
    sixteen slots. The planner measures every arrangement of the length and keeps
    the richest one that stays inside the chunk ceiling and shows the slot the
    length is asked for, so the figures below are a floor rather than a coincidence.
    """

    # Bits and chunks each length was worth under the mapping this replaced, mixed
    # case. Recorded so the change can be read as a change: no length may come out
    # of the planner worth less, or cost the reader more, than it used to.
    BEFORE = {
        2: (21.68, 2), 3: (27.85, 2), 4: (39.19, 3), 5: (50.53, 4), 6: (55.70, 4),
        7: (61.61, 4), 8: (72.95, 5), 9: (78.12, 5), 10: (89.46, 6), 11: (95.36, 6),
        12: (106.70, 7), 13: (111.87, 7), 14: (123.21, 8), 15: (129.12, 8),
        16: (140.46, 9), 17: (145.63, 9), 18: (156.97, 10), 19: (162.88, 10),
        20: (174.22, 11), 21: (179.39, 11), 22: (190.73, 12), 23: (196.63, 12),
        24: (207.97, 13),
    }

    def setUp(self):
        self.pools = grammar.build_pools()

    def test_every_length_is_exactly_that_many_words(self):
        """Slots and words are the same count, which is the whole promise of --words."""
        stream = derive.RandomStream()
        for length in range(grammar.MINIMUM, 25):
            structure = grammar.structure_of_length(length)
            self.assertEqual(len(structure), length)
            phrase = grammar.render(structure, grammar.compose(structure, self.pools, stream))
            self.assertEqual(len(phrase.split()), length, "-".join(structure))

    def test_no_length_is_worth_less_than_it_was(self):
        for length, (before, _) in self.BEFORE.items():
            bits = grammar.structure_bits(grammar.structure_of_length(length), self.pools)
            self.assertGreaterEqual(bits, before - 0.005, f"--words {length}")

    def test_no_length_costs_the_reader_more_than_it_did(self):
        """Bits bought with extra content words are bits the reader pays to recall."""
        for length, (_, before) in self.BEFORE.items():
            if length == grammar.DAY_LENGTH:
                continue  # the one length that spends a chunk more, on purpose
            structure = grammar.structure_of_length(length)
            self.assertLessEqual(grammar.chunks(structure), before, f"--words {length}")

    def test_exactly_one_length_costs_a_chunk_more_than_it_did(self):
        """And it is the one that seats a day name. Nothing else moved."""
        dearer = [length for length, (_, before) in self.BEFORE.items()
                  if grammar.chunks(grammar.structure_of_length(length)) > before]
        self.assertEqual(dearer, [grammar.DAY_LENGTH])
        structure = grammar.structure_of_length(grammar.DAY_LENGTH)
        self.assertIn("day", [grammar.base_slot(slot) for slot in structure])
        self.assertEqual(grammar.chunks(structure),
                         self.BEFORE[grammar.DAY_LENGTH][1] + 1)

    def test_the_ceiling_binds_every_planned_length(self):
        for length in range(grammar.PLANNED, 25):
            self.assertLessEqual(grammar.chunks(grammar.structure_of_length(length)),
                                 grammar.chunk_ceiling(length), f"--words {length}")

    def test_the_slot_a_length_is_asked_to_show_is_shown(self):
        for length in range(grammar.PLANNED, 25):
            drawn = {grammar.base_slot(slot)
                     for slot in grammar.structure_of_length(length)}
            self.assertIn(grammar.shown_slot(length), drawn, f"--words {length}")

    def test_the_short_lengths_are_written_out_rather_than_planned(self):
        for length, structure in grammar.SHORTEST.items():
            self.assertEqual(grammar.structure_of_length(length), structure)
            self.assertIsNone(grammar.shown_slot(length))

    def test_a_length_names_one_structure(self):
        for length in (7, 13, 21):
            self.assertEqual(grammar.structure_of_length(length),
                             grammar.structure_of_length(length))

    def test_every_planned_length_can_be_rolled_by_hand(self):
        for length in range(grammar.MINIMUM, 25):
            structure = grammar.structure_of_length(length)
            lines = ["1" * dice.dice_needed(len(grammar.pool_for(structure, index, self.pools)))
                     for index, slot in enumerate(structure)]
            words = main.roll_phrase(structure, self.pools, io.StringIO(),
                                     io.StringIO("\n".join(lines) + "\n"))
            self.assertEqual(len(words), length, "-".join(structure))

    def test_a_width_changes_the_draw_and_nothing_else(self):
        """The renderer reads the list a slot draws from, not how the slot was spelled.

        A width narrows which names are in play. It must not change the grammar, so a
        widthed proper noun still carries its own number to the verb after it.
        """
        singular = grammar.render(("proper*1", "verb"), [("Nairobi", grammar.SINGULAR), "sing"])
        plural = grammar.render(("proper*1", "verb"), [("Alps", grammar.PLURAL), "sing"])
        self.assertEqual(singular, "Nairobi sings")
        self.assertEqual(plural, "Alps sing")
        self.assertEqual(grammar.base_slot("proper*1"), "proper")
        self.assertEqual(grammar.slot_width("proper*1"), 1)
        self.assertEqual(grammar.slot_width("verb"), 1)
        self.assertEqual(grammar.chunks(("proper*1", "verb")), 2)

    def test_a_proper_noun_is_drawn_at_a_width_the_length_can_count(self):
        """The slot is reachable because the draw is narrowed, not because it is padded.

        A phrase cannot be planned to a length without knowing how many words the
        name in it will take, and 852 of the 1296 entries are more than one word. The
        width in the slot makes that knowable; the phrase still draws one name.
        """
        widths = {slot for length in range(grammar.MINIMUM, 25)
                  for slot in grammar.structure_of_length(length)
                  if grammar.base_slot(slot) == "proper"}
        self.assertTrue(widths)
        for slot in widths:
            pool = grammar.drawn_from(slot, self.pools)
            self.assertTrue(pool, slot)
            for name, _ in pool:
                self.assertEqual(len(name.split()), grammar.slot_width(slot), name)
            self.assertLess(len(pool), len(self.pools["proper"]))


class ReachableSlots(unittest.TestCase):
    """Every list the repository carries must be reachable from the command line."""

    def setUp(self):
        self.pools = grammar.build_pools()

    def test_the_default_draw_reaches_every_slot(self):
        eligible = grammar.eligible_structures(self.pools, 77.5)
        used = {grammar.base_slot(slot) for structure in eligible for slot in structure
                if not grammar.repeats(slot)}
        self.assertEqual(used, set(self.pools),
                         f"unreachable: {sorted(set(self.pools) - used)}")

    # The two slots --words cannot reach. Each spends a word on an auxiliary that buys
    # no bits, so the planner -- which takes the most bits a length will carry -- can
    # never prefer one, and SHOWS cannot seat one either: every entry there has to be
    # free at its length, and an auxiliary never is. They are shape-only, like the
    # repeat frame, and --shape is where they are reached.
    SHAPE_ONLY = {"perfect", "progressive"}

    def test_words_reaches_every_slot(self):
        built = {grammar.base_slot(slot) for length in range(grammar.MINIMUM, 25)
                 for slot in grammar.structure_of_length(length)}
        self.assertEqual(built, set(self.pools) - self.SHAPE_ONLY,
                         f"unreachable from --words: {sorted(set(self.pools) - built)}")

    def test_an_auxiliary_costs_a_word_and_buys_no_bits(self):
        """Why the planner passes them over, asserted rather than asserted about."""
        for slot in sorted(self.SHAPE_ONLY):
            self.assertGreater(grammar.slot_width(slot), grammar.slot_width("verb"))
            self.assertEqual(grammar.structure_bits((slot,), self.pools),
                             grammar.structure_bits(("verb",), self.pools))

    def test_a_shape_reaches_each_of_them(self):
        shown = {grammar.base_slot(slot) for name in grammar.SHAPES
                 for slot in grammar.grow(name)}
        self.assertLessEqual(self.SHAPE_ONLY, shown)

    def test_candidates_are_the_structures_plus_the_grown_shapes(self):
        candidates = grammar.candidate_structures()
        for structure in grammar.STRUCTURES:
            self.assertIn(structure, candidates)
        for name in grammar.SHAPES:
            self.assertIn(grammar.grow(name), candidates)

    def test_candidates_carry_no_duplicates(self):
        candidates = grammar.candidate_structures()
        self.assertEqual(len(set(candidates)), len(candidates))

    def test_candidates_are_stable_across_calls(self):
        self.assertEqual(grammar.candidate_structures(), grammar.candidate_structures())

    def test_every_candidate_composes_and_renders(self):
        stream = derive.RandomStream()
        for structure in grammar.candidate_structures():
            phrase = grammar.render(structure, grammar.compose(structure, self.pools, stream))
            self.assertGreaterEqual(len(phrase.split()), len(structure), "-".join(structure))
            self.assertTrue(phrase[:1].isupper(), phrase)

    def test_a_repeat_slot_is_echoed_rather_than_rolled(self):
        structure = grammar.SHAPES["answer"]
        self.assertTrue(any(grammar.repeats(slot) for slot in structure))
        lines = ["1" * dice.dice_needed(len(grammar.pool_for(structure, index, self.pools)))
                 for index, slot in enumerate(structure) if not grammar.repeats(slot)]
        words = main.roll_phrase(structure, self.pools, io.StringIO(),
                                 io.StringIO("\n".join(lines) + "\n"))
        self.assertEqual(len(words), len(structure))
        self.assertEqual(words[5], words[1])

    def test_every_candidate_can_be_rolled_by_hand(self):
        for structure in grammar.candidate_structures():
            lines = ["1" * dice.dice_needed(len(grammar.pool_for(structure, index, self.pools)))
                     for index, slot in enumerate(structure) if not grammar.repeats(slot)]
            words = main.roll_phrase(structure, self.pools, io.StringIO(),
                                     io.StringIO("\n".join(lines) + "\n"))
            self.assertEqual(len(words), len(structure), "-".join(structure))


class NamedShapes(unittest.TestCase):
    def setUp(self):
        self.pools = grammar.build_pools()

    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        stdout, stderr = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = out, err
        try:
            main.main(argv)
        finally:
            sys.stdout, sys.stderr = stdout, stderr
        return out.getvalue(), err.getvalue()

    def test_every_shape_is_selectable(self):
        for name in grammar.SHAPES:
            out, _ = self.run_cli(["--shape", name, "--quiet"])
            self.assertGreaterEqual(len(out.split()), len(grammar.grow(name)), name)

    def test_a_named_shape_adds_no_selection_bits(self):
        _, err = self.run_cli(["--shape", "aunt"])
        self.assertNotIn("sentence shapes", err)

    def test_the_listing_names_every_shape_and_its_baseline(self):
        out, _ = self.run_cli(["--shapes"])
        for name, baseline in grammar.BASELINES.items():
            self.assertIn(name, out)
            self.assertIn(baseline, out)

    def test_the_listing_counts_the_words_it_shows(self):
        """The count is of the phrase on the row, not of the longer one --shape prints."""
        out, _ = self.run_cli(["--shapes"])
        rows = re.findall(r"^(\w+) +(\d+) +[\d.]+  (.+)$", out, re.MULTILINE)
        self.assertEqual({name for name, _, _ in rows}, set(grammar.SHAPES))
        for name, words, baseline in rows:
            self.assertEqual(int(words), len(baseline.split()), name)

    def test_the_readme_quotes_the_listing(self):
        out, _ = self.run_cli(["--shapes"])
        root = Path(__file__).resolve().parent.parent
        for page in (root / "README.md", root / "docs" / "design.md"):
            text = page.read_text()
            for row in out.splitlines():
                if row.startswith(("shape ", "signal ", "aunt ", "petty ", "answer ", "bits ")):
                    self.assertIn(row, text, page.name)

    def test_shape_and_words_together_are_refused(self):
        with self.assertRaises(SystemExit):
            self.run_cli(["--shape", "aunt", "--words", "13"])

    def test_an_unknown_shape_is_refused(self):
        with self.assertRaises(SystemExit):
            main.parse_args(["--shape", "nonesuch"])


class ContentListPurity(unittest.TestCase):
    """Predicate position is reachable now, so a determiner in these lists shows."""

    DETERMINERS = {"a", "all", "an", "another", "any", "both", "each", "every", "few", "her",
                   "his", "its", "many", "more", "my", "no", "our", "several", "some", "that",
                   "the", "their", "these", "this", "those", "your"}

    def setUp(self):
        self.pools = grammar.build_pools(mixed_case=False)

    def test_no_determiner_sits_in_a_content_list(self):
        for slot in ("adjective", "adverb", "noun", "verb", "mass"):
            found = sorted(self.DETERMINERS & set(self.pools[slot]))
            self.assertEqual(found, [], f"determiners in the {slot} list: {found}")

    def test_the_lists_are_still_dice_clean_after_the_swaps(self):
        for slot in ("adjective", "adverb"):
            count, span, accepted = dice.reach(len(self.pools[slot]))
            self.assertEqual(len(self.pools[slot]), 6 ** 4, slot)
            self.assertEqual(accepted, span, slot)


class CompositionAffix(unittest.TestCase):
    """--affix bolts on the classes a phrase of words has none of."""

    def run_cli(self, argv, stdin=None):
        out, err = io.StringIO(), io.StringIO()
        stdout, stderr, original = sys.stdout, sys.stderr, sys.stdin
        sys.stdout, sys.stderr = out, err
        if stdin is not None:
            sys.stdin = stdin
        try:
            main.main(argv)
        finally:
            sys.stdout, sys.stderr, sys.stdin = stdout, stderr, original
        return out.getvalue(), err.getvalue()

    # Spelled out rather than derived from UNSAFE. Checking SYMBOLS against the
    # constant it is built from cannot fail -- dropping a mark from UNSAFE would let
    # it into the set and take it out of the check in the same edit. Widening or
    # narrowing the set has to be a deliberate change here too.
    SHIPPED = "!#$%&()*+-.:=?@[]^_{}~"

    def test_the_symbol_set_is_safe_punctuation_and_nothing_else(self):
        self.assertEqual(affix.SYMBOLS, self.SHIPPED)
        self.assertTrue(set(affix.SYMBOLS) <= set(string.punctuation))
        self.assertEqual(len(affix.SYMBOLS), len(set(affix.SYMBOLS)))
        for mark in "'\"`\\<>|;/, ":
            self.assertNotIn(mark, affix.SYMBOLS, mark)

    def test_the_symbol_set_is_smaller_than_the_class_model_and_says_so(self):
        """entropy counts 33 symbols because it counts the space. An affix cannot."""
        self.assertEqual(entropy.CHARACTER_CLASSES["symbols"], 33)
        self.assertEqual(len(string.punctuation), 32)
        self.assertLess(len(affix.SYMBOLS), len(string.punctuation))

    def test_the_bits_are_the_product_of_the_three_alphabets(self):
        sizes = [len(characters) for _, characters in affix.ALPHABETS]
        self.assertEqual(sizes, [26, 10, len(affix.SYMBOLS)])
        self.assertAlmostEqual(affix.bits(), log2(26 * 10 * len(affix.SYMBOLS)))

    def test_a_draw_takes_one_character_from_each_class_in_order(self):
        stream = derive.KeyStream("secret", "context")
        for _ in range(50):
            drawn = affix.draw(stream)
            self.assertEqual(len(drawn), len(affix.ALPHABETS))
            for character, (_, characters) in zip(drawn, affix.ALPHABETS):
                self.assertIn(character, characters)

    def test_every_class_a_policy_asks_for_is_present(self):
        out, _ = self.run_cli(["--words", "13", "--affix", "--quiet"])
        phrase = out.strip()
        self.assertTrue(any(c.islower() for c in phrase), phrase)
        self.assertTrue(any(c.isupper() for c in phrase), phrase)
        self.assertTrue(any(c.isdigit() for c in phrase), phrase)
        self.assertTrue(any(c in affix.SYMBOLS for c in phrase), phrase)

    def test_the_affix_does_not_change_the_phrase_it_is_added_to(self):
        """Drawn after the words, so asking for one cannot move the phrase under you."""
        os.environ["PASSPHRASE_SECRET"] = "steady"
        try:
            argv = ["--mode", "derived", "--words", "9", "--at", "2026-03-04", "--quiet"]
            plain, _ = self.run_cli(argv)
            affixed, _ = self.run_cli(argv + ["--affix"])
        finally:
            del os.environ["PASSPHRASE_SECRET"]
        self.assertTrue(affixed.strip().startswith(plain.strip()))
        self.assertEqual(len(affixed.strip()), len(plain.strip()) + len(affix.ALPHABETS))

    def test_the_word_count_survives_the_affix(self):
        """No separator, so --words N still promises N."""
        for length in (5, 9, 13):
            out, _ = self.run_cli(["--words", str(length), "--affix", "--quiet"])
            self.assertEqual(len(out.split()), length, out)

    def test_a_derived_affix_is_reproducible(self):
        os.environ["PASSPHRASE_SECRET"] = "steady"
        try:
            argv = ["--mode", "derived", "--words", "7", "--at", "2026-03-04",
                    "--label", "mail", "--affix", "--quiet"]
            first, _ = self.run_cli(argv)
            second, _ = self.run_cli(argv)
            elsewhere = ["bank" if part == "mail" else part for part in argv]
            other, _ = self.run_cli(elsewhere)
        finally:
            del os.environ["PASSPHRASE_SECRET"]
        self.assertEqual(first, second)
        self.assertNotEqual(first, other)

    def test_the_reported_entropy_gains_exactly_the_affix(self):
        plain, without = self.run_cli(["--words", "13"])
        affixed, with_ = self.run_cli(["--words", "13", "--affix"])
        before = float(re.search(r"entropy +([\d.]+) bits", without).group(1))
        after = float(re.search(r"entropy +([\d.]+) bits", with_).group(1))
        self.assertAlmostEqual(after - before, affix.bits(), places=1)

    def test_normalizing_text_does_not_cost_the_affix_anything(self):
        """26 uppercase letters are 26 distinct letters once folded."""
        _, without = self.run_cli(["--words", "13"])
        _, with_ = self.run_cli(["--words", "13", "--affix"])
        before = float(re.search(r"^ +([\d.]+) bits .*ignores capitals", without, re.MULTILINE).group(1))
        after = float(re.search(r"^ +([\d.]+) bits .*ignores capitals", with_, re.MULTILINE).group(1))
        self.assertAlmostEqual(after - before, affix.bits(), places=1)

    def test_rolling_an_affix_costs_three_rolls(self):
        pools = grammar.build_pools()
        structure = grammar.structure_of_length(2)
        rolls = ["1" * dice.dice_needed(len(grammar.pool_for(structure, index, pools)))
                 for index, _ in enumerate(structure)]
        rolls += ["1" * dice.dice_needed(len(characters)) for _, characters in affix.ALPHABETS]
        out, _ = self.run_cli(["--mode", "dice", "--words", "2", "--affix", "--quiet"],
                              stdin=io.StringIO("\n".join(rolls) + "\n"))
        # Every roll is all ones, so every draw is the first entry of its list.
        self.assertTrue(out.strip().endswith(
            "".join(characters[0] for _, characters in affix.ALPHABETS)), out)

    def test_the_affix_is_off_unless_asked_for(self):
        out, _ = self.run_cli(["--words", "13", "--quiet"])
        self.assertFalse(any(c.isdigit() for c in out), out)


if __name__ == "__main__":
    unittest.main()


class Verification(unittest.TestCase):
    """`--verify` prices a phrase the generator did not draw. See verify.py."""

    def setUp(self):
        self.pools = grammar.build_pools()

    def drawn(self, structure, seed):
        stream = derive.KeyStream(seed, "verify")
        return grammar.render(structure, grammar.compose(structure, self.pools, stream))

    def reading_of(self, phrase, word):
        for reading in verify.read(phrase).words:
            if reading.word == word:
                return reading
        self.fail(f"{word!r} is not a word of {phrase!r}")

    def test_every_phrase_the_generator_builds_reads_back_whole(self):
        """No word of a generated phrase is left in no list.

        The contract that makes the rest of it trustworthy. Every inflection the
        renderer can write -- a plural, a conjugation, either participle, an "an", a
        supplied auxiliary, a compound name -- has to be readable back, and a new one
        that is not shows up here rather than as a silently understated figure.
        """
        for structure in grammar.candidate_structures():
            for seed in range(6):
                phrase = self.drawn(structure, f"{structure}-{seed}")
                report = verify.read(phrase)
                unread = [word.word for word in report.words if word.reading is None]
                self.assertEqual(unread, [], phrase)

    def test_no_phrase_is_priced_above_what_it_was_drawn_for(self):
        """The ceiling is a ceiling, against the one phrase whose worth is known."""
        for mixed_case in (True, False):
            pools = grammar.build_pools(mixed_case=mixed_case)
            for structure in grammar.candidate_structures():
                drawn = grammar.structure_bits(structure, pools)
                for seed in range(6):
                    phrase = self.drawn(structure, f"{structure}-{seed}")
                    report = verify.read(phrase, mixed_case=mixed_case)
                    self.assertLessEqual(report.bits, drawn + 1e-9, phrase)

    def test_the_smallest_list_a_word_could_come_from_wins(self):
        """An attacker takes the cheapest reading, so the report takes it too."""
        overlaps = (("copula", "verb"), ("conjunction", "preposition"),
                    ("subordinator", "preposition"))
        for cheap, dear in overlaps:
            shared = set(self.pools[cheap]) & set(self.pools[dear])
            self.assertTrue(shared, f"{cheap} and {dear} no longer overlap")
            self.assertLess(len(self.pools[cheap]), len(self.pools[dear]))
            for word in sorted(shared):
                reading = self.reading_of(f"the {word} the", word)
                self.assertEqual(reading.reading, cheap, word)

    def test_a_word_in_no_list_is_counted_as_nothing(self):
        stranger = "xylophonics"
        self.assertNotIn(stranger, {word for pool in self.pools.values() for word in pool})
        report = verify.read(f"the {stranger}")
        self.assertEqual(report.unread, 1)
        self.assertEqual(report.words[-1].reading, None)
        self.assertEqual(report.words[-1].bits, 0.0)

    def test_a_word_that_can_be_read_is_never_dropped_to_lower_the_total(self):
        """Fewest bits alone would read every phrase as nothing at all.

        Which is why the reading is chosen on two keys and this one comes first.
        Drop it and the cheapest reading of any phrase is the empty one, worth zero
        bits, and the mode reports every passphrase as trivial.
        """
        phrase = "the watchful eye of mother"
        report = verify.read(phrase)
        self.assertEqual(report.unread, 0)
        self.assertGreater(report.bits, 0.0)

    def test_an_auxiliary_the_grammar_supplies_is_worth_nothing(self):
        """A perfect, a progressive and a negative cost what the plain verb costs."""
        plain = verify.read("the paper fades").bits
        for phrase in ("the paper has faded", "the paper is fading",
                       "the paper does not fade", "the paper has not faded"):
            self.assertAlmostEqual(verify.read(phrase).bits, plain, msg=phrase)

    def test_the_sentence_capital_is_not_worth_a_bit(self):
        """The first word draws from half a list, exactly as the generator does."""
        word = "camels"
        first = self.reading_of(f"{grammar.upper_first(word)} kick carbon", word.capitalize())
        later = self.reading_of(f"the {word} kick carbon", word)
        self.assertAlmostEqual(later.bits - first.bits, 1.0)

    def test_a_phrase_typed_without_its_capital_reads_the_same(self):
        """The capital in first position carries nothing, so it is not asked for."""
        for phrase in sorted(grammar.BASELINES.values()):
            bare = verify.read(phrase)
            capitalized = verify.read(grammar.upper_first(phrase))
            self.assertAlmostEqual(bare.bits, capitalized.bits, msg=phrase)
            self.assertEqual(bare.unread, capitalized.unread, phrase)

    def test_a_compound_proper_noun_is_one_draw(self):
        names = [name for name, _ in self.pools["proper"] if len(name.split()) > 1]
        self.assertTrue(names)
        for name in (names[0], max(names, key=lambda n: len(n.split()))):
            report = verify.read(f"we visit {name}")
            self.assertEqual(report.words[-1].word, name)
            self.assertEqual(report.words[-1].reading, "proper")
            self.assertAlmostEqual(report.words[-1].bits,
                                   entropy.bits_for([len(self.pools["proper"])]))

    def test_a_word_the_phrase_already_used_is_worth_nothing(self):
        """Saying it again adds nothing, because the generator has a slot that agrees.

        A repeat draws no word and is worth no bits, so a phrase that echoes itself
        has to price at what the phrase said once. Charge for the echo and the report
        rises above what this tool would itself have charged, which is the one
        direction a ceiling may not move in.
        """
        once = verify.read("the watchful eye of mother")
        twice = verify.read("the watchful eye of mother of mother")
        self.assertAlmostEqual(twice.bits, once.bits)
        self.assertEqual([word.reading for word in twice.words[-2:]],
                         [verify.ECHO, verify.ECHO])

    def test_an_echo_is_recognized_through_a_change_of_number(self):
        """"=1" repeats a drawn noun, and the determiner can number it either way."""
        report = verify.read("those zippers sound your zipper")
        self.assertEqual([word.reading for word in report.words][-1], verify.ECHO)
        self.assertAlmostEqual(report.words[1].bits, report.bits - report.words[0].bits
                               - report.words[2].bits - report.words[3].bits)

    def test_an_is_read_as_the_a_it_renders(self):
        """"an" is a spelling of a drawn "a", so it prices as the determiner it is."""
        article = entropy.bits_for([len(self.pools["article"])])
        for phrase in ("an eye", "a camel"):
            self.assertAlmostEqual(verify.read(phrase).words[0].bits, article, msg=phrase)

    def test_punctuation_does_not_hide_a_word(self):
        plain = verify.read("the watchful eye of mother")
        punctuated = verify.read('"The watchful eye, of mother."')
        self.assertEqual(punctuated.unread, 0)
        self.assertAlmostEqual(punctuated.bits, plain.bits)

    def test_normalizing_text_still_finds_a_proper_noun(self):
        """Its capital was never drawn, so flattening it costs nothing.

        The folded table lowers its keys rather than its pools, which is what keeps
        this true -- a proper noun is worth 1296 either way, and only the lists whose
        case was a drawn bit lose one.
        """
        name = self.pools["proper"][0][0]
        folded = verify.read(f"we visit {name.lower()}", mixed_case=False)
        self.assertEqual(folded.unread, 0)
        self.assertAlmostEqual(folded.words[-1].bits,
                               entropy.bits_for([len(self.pools["proper"])]))

    def test_normalizing_text_costs_a_bit_for_every_content_word(self):
        phrase = "The crafty camels kick carbon quickly"
        mixed = verify.read(phrase)
        folded = verify.read(phrase, mixed_case=False)
        content = sum(1 for word in mixed.words if word.reading in grammar.CASED)
        self.assertEqual(content, 5)
        self.assertAlmostEqual(mixed.bits - folded.bits, content)

    def test_an_empty_phrase_reads_as_nothing(self):
        report = verify.read("   ")
        self.assertEqual(report.words, ())
        self.assertEqual(report.bits, 0.0)


class Apostrophes(unittest.TestCase):
    """The mark nothing here emits and people type anyway. See verify.split_apostrophe."""

    def words_of(self, phrase, **options):
        return [word.word for word in verify.read(phrase, **options).words]

    def assertReadsAs(self, typed, canonical):
        for mixed_case in (True, False):
            self.assertEqual(verify.read(typed, mixed_case=mixed_case),
                             verify.read(canonical, mixed_case=mixed_case), typed)

    def test_the_table_holds_every_pair_the_grammar_can_contract(self):
        expected = {
            "i'm": "i am", "i've": "i have", "he's": "he is", "she's": "she is",
            "it's": "it is", "we're": "we are", "we've": "we have",
            "they're": "they are", "they've": "they have", "you're": "you are",
            "you've": "you have", "amn't": "am not", "isn't": "is not",
            "aren't": "are not", "hasn't": "has not", "haven't": "have not",
            "doesn't": "does not", "don't": "do not",
        }
        self.assertEqual({typed: " ".join(pair)
                          for typed, pair in verify.contractions().items()}, expected)

    def test_a_contraction_reads_as_the_words_it_stands_for(self):
        for typed, pair in verify.contractions().items():
            canonical = " ".join(pair)
            self.assertReadsAs(typed, canonical)
            self.assertReadsAs(f"because {typed} quiet", f"because {canonical} quiet")
            self.assertReadsAs(grammar.upper_first(typed), grammar.upper_first(canonical))

    def test_its_and_it_is_stay_different_words(self):
        """The collision that rules out deleting the mark: both spellings are entries."""
        self.assertEqual(self.words_of("it's"), ["it", "is"])
        self.assertEqual(self.words_of("its"), ["its"])
        self.assertNotEqual(verify.read("it's").bits, verify.read("its").bits)

    def test_a_contraction_outside_the_table_is_not_stripped_into_a_word(self):
        for typed, stripped in (("we'll", "well"), ("she'd", "shed"), ("I'll", "Ill")):
            self.assertEqual(verify.read(f"the {stripped}").unread, 0, stripped)
            report = verify.read(f"the {typed}")
            self.assertEqual(report.unread, 1, typed)
            self.assertEqual(report.words[-1].word, typed)

    def test_a_possessive_reads_as_the_word_without_its_mark(self):
        self.assertReadsAs("the great mountain's fade", "the great mountains fade")
        self.assertReadsAs("the camels' garden", "the camels garden")
        self.assertReadsAs("'the watchful eye'", "the watchful eye")

    def test_an_s_that_spells_no_entry_is_the_auxiliary(self):
        """No list holds a plural of a name, so "'s" after one can only be "is"."""
        name = next(name for name, _ in grammar.build_pools()["proper"]
                    if len(name.split()) > 1)
        self.assertReadsAs(f"because {name}'s fading", f"because {name} is fading")

    def test_the_cheaper_reading_of_an_s_wins(self):
        """"snow" is a mass noun of 432 and "snows" a verb of 2592. Reading the dearer
        one would price "the snow's fading" above what the generator drew it for."""
        self.assertLess(verify.read("the snow is").bits, verify.read("the snows").bits)
        self.assertReadsAs("the snow's fading", "the snow is fading")

    def test_contracting_a_generated_phrase_does_not_change_its_price(self):
        """The ceiling holds through a contraction, over every shape that can take one."""
        pools = grammar.build_pools()
        pairs = {" ".join(pair): typed for typed, pair in verify.contractions().items()}
        pattern = re.compile(r"\b(" + "|".join(pairs) + r")\b", re.IGNORECASE)
        contracted = 0
        structures = list(grammar.candidate_structures()) + [
            (subject, slot + polarity) for subject in ("pronoun", "mass", "bare_plural")
            for slot in ("copula", "perfect", "progressive", "verb")
            for polarity in ("", grammar.NEGATION)
            if polarity == "" or slot in grammar.NEGATIVE_WORDS]
        for structure in structures:
            for seed in range(6):
                stream = derive.KeyStream(f"{structure}-{seed}", "apostrophes")
                phrase = grammar.render(structure, grammar.compose(structure, pools, stream))
                typed = pattern.sub(
                    lambda match: match.group()[0] + pairs[match.group().lower()][1:], phrase)
                typed = re.sub(r"(\w) (?:is|has)\b", r"\1's", typed)
                contracted += typed != phrase
                self.assertAlmostEqual(verify.read(typed).bits,
                                       verify.read(phrase).bits, msg=typed)
                self.assertEqual(verify.read(typed).unread, 0, typed)
        self.assertGreater(contracted, 0)

    def test_a_curly_apostrophe_is_the_same_mark(self):
        for typed in ("don't", "the mountain's", "the camels'", "we'll"):
            self.assertReadsAs(typed.replace("'", "\u2019"), typed)

    def test_accepting_the_mark_does_not_fold_case(self):
        """Case is worth a bit and is --lowercase's to give up, not the apostrophe's."""
        self.assertEqual(self.words_of("the Mountain's fade")[1], "Mountains")
        self.assertEqual(self.words_of("Don't fade")[0], "Do")

    def test_no_affix_can_carry_an_apostrophe(self):
        for _, characters in affix.ALPHABETS:
            self.assertNotIn(verify.APOSTROPHE, characters)
            self.assertNotIn(verify.CURLY_APOSTROPHE, characters)


class VerifyCli(unittest.TestCase):
    def run_verify(self, phrase, *extra):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            main.main(["--verify", *extra])
        return out.getvalue(), err.getvalue()

    def setUp(self):
        self.stdin = sys.stdin

    def tearDown(self):
        sys.stdin = self.stdin

    def feed(self, phrase):
        sys.stdin = io.StringIO(phrase + "\n")

    def test_the_figure_is_never_printed_without_its_ceiling(self):
        """The one thing the mode must not do is read as a verdict."""
        for extra in ((), ("--quiet",), ("--lowercase",)):
            self.feed("crafty quiet camels kick carbon quickly")
            out, err = self.run_verify(None, *extra)
            self.assertIn("at most", out, extra)
            self.assertNotIn("at most", err, extra)
            self.assertIn(main.CEILING[0], err, extra)

    def test_the_table_names_a_list_for_every_word(self):
        self.feed("crafty quiet camels kick carbon quickly")
        out, _ = self.run_verify(None)
        rows = [line.split() for line in out.splitlines() if line and "at most" not in line]
        self.assertEqual([row[0] for row in rows],
                         "crafty quiet camels kick carbon quickly".split())
        self.assertEqual([row[1] for row in rows],
                         ["adjective", "adjective", "noun", "verb", "mass", "adverb"])

    def test_quiet_drops_the_table_and_keeps_the_figure(self):
        self.feed("crafty quiet camels kick carbon quickly")
        loud, _ = self.run_verify(None)
        self.feed("crafty quiet camels kick carbon quickly")
        quiet, _ = self.run_verify(None, "--quiet")
        self.assertEqual(quiet, "".join(line + "\n" for line in loud.splitlines()
                                        if line.startswith("at most")))

    def test_the_normalized_figure_is_reported_too(self):
        """What the phrase is worth to a system that flattens its case, as generating
        a phrase reports as well. --lowercase has already taken it, so there it is the
        only figure rather than a second one."""
        phrase = "crafty quiet camels kick carbon quickly"
        self.feed(phrase)
        mixed, _ = self.run_verify(None)
        folded = verify.read(phrase, mixed_case=False)
        self.assertLess(folded.bits, verify.read(phrase).bits)
        self.assertIn(f"at most {folded.bits:.1f} bits", mixed)
        self.assertEqual(mixed.count("at most"), 2)
        self.feed(phrase)
        lowered, _ = self.run_verify(None, "--lowercase")
        self.assertEqual(lowered.count("at most"), 1)
        self.assertIn(f"at most {folded.bits:.1f} bits", lowered)

    def test_a_phrase_typed_at_a_terminal_is_never_echoed(self):
        """A phrase somebody is weighing up is a passphrase, so it is read like one."""

        class Terminal(io.StringIO):
            def isatty(self):
                return True

        prompts = []
        original = main.getpass
        main.getpass = lambda prompt: prompts.append(prompt) or "the watchful eye"
        try:
            typed = main.read_phrase(Terminal("read off the screen instead"))
        finally:
            main.getpass = original
        self.assertEqual(typed, "the watchful eye")
        self.assertEqual(len(prompts), 1)

    def test_a_word_in_no_list_is_reported_as_understating(self):
        self.feed("the xylophonics of mother")
        _, err = self.run_verify(None)
        self.assertIn("1 of 4 words are in no list", err)

    def test_verify_does_not_also_build_a_phrase(self):
        for conflicting in (["--words", "8"], ["--shape", "camels"]):
            self.feed("crafty quiet camels")
            with self.assertRaises(SystemExit):
                self.run_verify(None, *conflicting)

    def test_an_empty_phrase_is_an_error_not_a_zero(self):
        self.feed("")
        with self.assertRaises(SystemExit):
            self.run_verify(None)
