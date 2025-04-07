import numpy as np
import random
# import re

import functions
from _adjectives import adjective
from _adverbs import adverb
from _articles import article
from _nouns import noun
from _prepositions import preposition
from _verbs import verb


sentence_structures = [
    'article-noun-verb-preposition-noun',
    'noun-verb-preposition-article-noun',
    'article-noun-verb-article-noun',
    'article-noun-verb-adjective-noun',
    'noun-verb-preposition-article-noun',
    'noun-verb-noun-preposition-noun',
    'noun-verb-article-adjective-noun',
    'noun-verb-adverb-preposition-noun',
]

word_lists = {
    "adjective": np.array(adjective),
    "adverb": np.array(adverb),
    "article": np.array(article),
    "noun": np.array(noun),
    "preposition": np.array(preposition),
    "verb": np.array(verb),
}

selected_structure = random.choice(sentence_structures)
print(selected_structure)

def generate_sentence(structure, word_lists):
    date_key_parts = functions.date_key.split()
    first_two_letters = [part[:2] for part in date_key_parts]
    first_three_letters = [part[:3] for part in date_key_parts]
    last_letter = date_key_parts[-1][0]

    sentence = []
    for i, word_type in enumerate(structure.split("-")):
        if i < 4:  # First four words
            filtered_words = [
                word for word in word_lists[word_type]
                if word.startswith(first_two_letters[i % len(first_two_letters)]) and not word.startswith(first_three_letters[i % len(first_three_letters)])
            ]
        else:  # Last word
            filtered_words = [
                word for word in word_lists[word_type]
                if word.startswith(last_letter)
            ]
        sentence.append(np.random.choice(filtered_words) if filtered_words else np.random.choice(word_lists[word_type]))
    return sentence

sentence = generate_sentence(selected_structure, word_lists)

print(' '.join(sentence))

print(functions.get_offset_date())

print(functions.date_key.split())
