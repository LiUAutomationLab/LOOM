"""One class finder for the step agent, the Chat panel's code agent and the helper's knowledge graph (docs/harness/19, item 6).

Before this, three finders gave three answers for the same words: the step agent's `fits()` (words, synonyms, library use, meaning), the
helper graph's page search (it found the class page for 1 of 20 everyday tasks) and the code agent's library search. Now they all rank
classes the same way, with `step_agent.fits`: the class's short name split into words ("HoleSolid": hole, solid), its summary and useWhen,
the synonyms people use (join is union, round is fillet), how often the library uses it, and meaning when an embedding model answers.

    find(words, root)               the qualified names that fit, best first (classes one call can use, then any other class by its words)
"""
from __future__ import annotations

import re
import threading
from pathlib import Path

LIBRARY = Path(__file__).resolve().parents[2] / 'model_library'
_warming: dict = {}

# The modelling kit every CAD user knows. Searching by a feature's plain words misses it (docs/harness/21: "a ball on top" found
# BallJoint and IsoScrew, not Sphere; "all joined into one solid" never found BooleanUnion, with aliases or meaning search), so the
# describe stage and the step agent offer it beside what the search finds.
CORE_KIT = ('Geometry.Sketches.Sketch', 'Geometry.Solids.ExtrudeClosedProfile', 'Geometry.Solids.RevolveProfile', 'Geometry.Solids.Box',
            'Geometry.Solids.Cylinder', 'Geometry.Solids.Sphere', 'Geometry.Boolean.BooleanUnion', 'Geometry.Boolean.BooleanDifference',
            'Geometry.Operations.FilletEdges', 'Geometry.Operations.CircularPattern')


def ready(root=None) -> bool:
    """True when the classes are read (the first read of the whole library takes ~15 s; after it a search takes milliseconds)."""
    from mtstudio.harness import class_schema as cs, step_agent
    root = Path(root or LIBRARY)
    try:
        cs.class_files(root)
    except Exception:          # noqa: BLE001
        return False
    return step_agent._POOL.get('key') == cs._index.get('key')


def warm(root=None) -> None:
    """Read the classes in the background, once, so a helper question never waits for it."""
    from mtstudio.harness import step_agent
    root = Path(root or LIBRARY)
    thread = _warming.get(str(root))
    if (thread and thread.is_alive()) or ready(root):
        return

    def read():
        try:
            step_agent.callable_classes(root)
        except Exception:      # noqa: BLE001
            pass
    _warming[str(root)] = threading.Thread(target=read, name='class-finder-warm', daemon=True)
    _warming[str(root)].start()


def find(words: str, root=None, limit: int = 8, embed=None) -> list[str]:
    """The classes for these words, best first. Classes one call can use come from fits(); when fewer than `limit` fit, the rest of the
    library is searched by the same words (a class with a generic input still has a page and a use)."""
    from mtstudio.harness import step_agent
    root = Path(root or LIBRARY)
    try:
        found = [row['class'] for row in step_agent.fits(words, root, limit=limit, embed=embed)]
    except Exception:          # noqa: BLE001  (a library that does not read: the caller's own search still answers)
        found = []
    if len(found) < limit:
        found += [name for name in _by_words(words, root) if name not in found][:limit - len(found)]
    named = _by_alias(words, root)              # a class whose alias phrase is in the words, whole, comes first (class gap 8)
    found = named + [name for name in found if name not in named]
    return [name for name in _redirect(words, found, root) if runs(name, root)][:limit]


def runs(name: str, root=None) -> bool:
    """False for a class the kernel cannot run (a primitive naming an operation it does not have: ClosedProfile, RectangleProfile and
    12 more, docs/harness/21 class gap 2). The step agent hid them already; the describe stage and the finder offered them."""
    from mtstudio.harness import class_schema as cs, step_agent
    path = cs.class_files(Path(root or LIBRARY)).get(name)
    return path is None or step_agent._runs(path)


def _redirect(words: str, found: list[str], root: Path) -> list[str]:
    """A class's own notFor line sends the words on: "a hole on a side face: use CylinderAt ..." puts CylinderAt beside HoleSolid when the
    words are about a side face. The class says what to use instead, so the finder needs no rule of its own."""
    from mtstudio.harness import class_schema as cs, step_agent
    asked = set(step_agent._words(words))
    shorts = {name.rsplit('.', 1)[-1]: name for name in cs.class_files(root)}
    out = list(found)
    for name in found[:3]:
        try:
            misuse = cs.contract(name, root)['facts'].get('misuse') or []
        except Exception:      # noqa: BLE001
            continue
        for row in misuse:
            if len(asked & set(step_agent._words(row['when']))) >= 2:
                for short in re.findall(r'\b[A-Z][a-z0-9]+(?:[A-Z][a-z0-9]*)+\b', row['say']):
                    target = shorts.get(short)
                    if target and target != name:
                        if target in out:
                            out.remove(target)
                        out.insert(out.index(name), target)     # what the class says to use comes first
    return list(dict.fromkeys(out))


def _by_alias(words: str, root: Path) -> list[str]:
    """The classes one of whose aliases is in the words as a whole phrase, the longest alias first. Scored as loose words, an alias lost
    to common words: "all joined into one solid" (BooleanUnion's own alias) found MirrorSolid, "a round disc base" found the fillets
    (docs/harness/21, class gap 8)."""
    from mtstudio.harness import class_schema as cs, step_agent
    text = ' ' + ' '.join(step_agent._words(words)) + ' '
    scored = []
    for name in cs.class_files(root):
        try:
            aliases = cs.contract(name, root).get('aliases') or []
        except Exception:      # noqa: BLE001
            continue
        best = max((len(step_agent._words(alias)) for alias in aliases
                    if step_agent._words(alias) and f" {' '.join(step_agent._words(alias))} " in text), default=0)
        if best:
            scored.append((-best, name))
    return [name for _, name in sorted(scored)]


def _by_words(words: str, root: Path) -> list[str]:
    """Every Standard Library class whose short name, summary or useWhen shares the words (synonyms added), most shared first."""
    from mtstudio.harness import class_schema as cs, step_agent
    wanted = set()
    for word in step_agent._words(words):
        wanted.add(word)
        if word in step_agent.SYNONYMS:
            wanted.update(step_agent._words(step_agent.SYNONYMS[word]))
    scored = []
    for name in cs.class_files(root):
        try:
            contract = cs.contract(name, root)
        except Exception:      # noqa: BLE001
            continue
        title = set(step_agent._words(name.rsplit('.', 1)[-1]))
        body = set(step_agent._words(f"{contract['summary']} {contract['use_when']} {' '.join(contract.get('aliases') or [])}"))
        score = 2 * len(wanted & title) + len(wanted & body)
        if score:
            scored.append((-score, name))
    return [name for _, name in sorted(scored)]
