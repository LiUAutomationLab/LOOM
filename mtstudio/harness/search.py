"""Small shared text search (BM25 with weighted fields) for the harness's knowledge tools.

No service and no model: a few thousand short documents rank in milliseconds. Words are split on camelCase and dots, so
`ExtrudeClosedProfile` is found by "extrude profile" and `Geometry.Solids.Box` by "solids box". A passage must cover most of the
query's words to count at all: one shared word is not an answer.
"""
from __future__ import annotations

import math
import re

WORD = re.compile(r'[^\W\d_][^\W_]*')   # any letter first (å, ä, ö too), then letters and digits
CAMEL = re.compile(r'[A-Z]+(?![a-z])|[A-Z]?[a-z]+|[0-9]+')
STOP = frozenset('a an and are as at be but by can do does for from how i if in into is it its me my of on or so that the then this to was what when where which why will with you your like please tell help about there some any just would could should have has make made use'.split())
SAME = {'colour': 'color', 'create': 'make', 'build': 'make', 'cube': 'box', 'turn': 'rotate', 'resize': 'scale'}   # words that ask the same thing


def words(text: str, *, keep_stop: bool = False) -> list[str]:
    """Lower-case words, camelCase and dotted names split, stop words dropped."""
    result = []
    for token in WORD.findall(text or ''):
        parts = CAMEL.findall(token) if token.isascii() else [token]   # camelCase is split in ASCII names; 'Säkerhet' stays one word
        if token.isascii() and any(c.isdigit() for c in token) and token.lower() not in [part.lower() for part in parts]:
            parts = [token, *parts]   # a code such as M6, R1 or ISO4762 is a word too: split, M6 was two one-letter parts and never found
        for part in parts:
            part = SAME.get(part.lower(), part.lower())
            if len(part) > 1 and (keep_stop or part not in STOP):
                result.append(part)
    return result


def rank(query: str, documents: list[tuple], *, limit: int = 5, coverage: float = 0.6, minimum: float = 0.0) -> list[tuple]:
    """Rank documents for a query. Each document is (key, fields) where fields is [(text, weight), ...].

    Returns [(key, score)] best first, only for documents that contain at least `coverage` of the query's distinct words.
    """
    terms = sorted(set(words(query)))
    if not terms:
        return []
    bags = []
    for _, fields in documents:
        bag: dict[str, float] = {}
        for text, weight in fields:
            for word in words(text):
                bag[word] = bag.get(word, 0.0) + weight
        bags.append(bag)
    total = max(len(bags), 1)
    average = sum(sum(bag.values()) for bag in bags) / total or 1.0
    frequency = {term: sum(1 for bag in bags if term in bag) for term in terms}
    needed = max(1, math.ceil(coverage * len(terms)))
    scored = []
    for (key, _), bag in zip(documents, bags):
        present = [term for term in terms if term in bag]
        if len(present) < needed:
            continue
        length = sum(bag.values())
        score = 0.0
        for term in present:
            idf = math.log(1 + (total - frequency[term] + 0.5) / (frequency[term] + 0.5))
            count = bag[term]
            score += idf * count * 2.2 / (count + 1.2 * (0.25 + 0.75 * length / average))
        score *= len(present) / len(terms)   # a passage with all the words beats one with most of them
        if score > minimum:
            scored.append((key, round(score, 3)))
    scored.sort(key=lambda row: -row[1])
    return scored[:limit]
