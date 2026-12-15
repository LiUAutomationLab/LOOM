"""The selector words, written once: the words a `selector` input takes to name faces or edges of a solid, and the pick words that name
one edge or one corner by the faces that meet there (user, 2026-12-10: a grammar table for each small language, like sketch_grammar.py).

The kernel reads its word lists from here (geometry_kernel.FACE_SELECTORS and SELECTORS), so a word and its meaning cannot drift apart;
mt_reference gives them to models, and `check` names the nearest word for one the kernel would refuse.

    selector = word { ',' word }          a union: every face (edge) that any word names; `at` points then pick the nearest of them
    pick     = 'edge:' face '/' face      the edge where two faces meet (knowledge objects, the pick dialog)
             | 'corner:' face '/' face '/' face
"""
from __future__ import annotations

import difflib
from dataclasses import dataclass


@dataclass(frozen=True)
class Word:
    word: str
    meaning: str


FACE_WORDS = [
    Word('all', 'every face'), Word('planar', 'every flat face'), Word('curved', 'every face that is not flat'),
    Word('cylindrical', 'every cylindrical face (hole walls, round bosses)'), Word('top', 'the faces at the top of the solid (highest z)'),
    Word('bottom', 'the faces at the bottom of the solid (lowest z)'), Word('vertical', 'every flat face that stands upright'),
    Word('horizontal', 'every flat face that lies level'),
    Word('normal:+x', 'every flat face that points +x'), Word('normal:-x', 'every flat face that points -x'),
    Word('normal:+y', 'every flat face that points +y'), Word('normal:-y', 'every flat face that points -y'),
    Word('normal:+z', 'every flat face that points up (+z)'), Word('normal:-z', 'every flat face that points down (-z)'),
]
EDGE_WORDS = [
    Word('all', 'every edge'), Word('straight', 'every straight edge'), Word('circular', 'every circular edge (arcs and circles)'),
    Word('holes', 'the round edges that bound a hole (not the arcs of a fillet)'), Word('convex', 'straight edges on an outside corner'),
    Word('concave', 'straight edges in an inside corner'), Word('parallel-x', 'straight edges along x'),
    Word('parallel-y', 'straight edges along y'), Word('parallel-z', 'straight edges along z'),
    Word('top', 'the edges at the top of the solid (highest z)'), Word('bottom', 'the edges at the bottom of the solid (lowest z)'),
]
PICK_FORMS = [
    Word('edge:<face>/<face>', 'the one edge where two faces meet, each named by a face word (top, bottom, normal:±x/y/z, vertical, '
         'horizontal, curved), e.g. edge:top/normal:-y'),
    Word('corner:<face>/<face>/<face>', 'the one corner where three faces meet, e.g. corner:top/normal:-x/normal:-y'),
]
KINDS = {'face': FACE_WORDS, 'edge': EDGE_WORDS}


def words(kind: str) -> tuple[str, ...]:
    return tuple(row.word for row in KINDS[kind])


def check(selector: str, kind: str) -> dict:
    """Whether every word of a comma-separated selector is one the kernel reads for faces or edges; the nearest word for one it is not."""
    known = words(kind)
    given = [part.strip().lower() for part in str(selector or '').split(',') if part.strip()]
    unknown = [word for word in given if word not in known]
    near = {word: (difflib.get_close_matches(word, known, n=1, cutoff=0.5) or [''])[0] for word in unknown}
    return {'ok': not unknown, 'unknown': unknown, 'near': near, 'words': list(known)}


def refusal(word: str, kind: str) -> str:
    """The kernel's message for a word it does not read: the nearest word, then every word with its meaning."""
    near = check(word, kind)['near'].get(word.strip().lower())
    return (f"Unknown {kind} selector {word!r}." + (f' Did you mean {near!r}?' if near else '') + ' Use one or more of (comma separated): '
            + '; '.join(f'{row.word} ({row.meaning})' for row in KINDS[kind]))
