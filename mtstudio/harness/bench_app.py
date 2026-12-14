"""Questions about the app itself, generated from the feature registry (docs/feature_registry/features.json).

The registry holds one record for every ribbon button, setting, behaviour and open gap, written from the app's own sources, so a question made from a record has an
answer the app could give: where the button is, what it does, its key, which setting changes a thing. When a feature is added, its questions are added with it.

    python -m mtstudio.harness.bench_run --app --answerer help           # the help bot as people use it (no model)
    python -m mtstudio.harness.bench_run --app --answerer help --sample 30 --json out.json

Kinds (each is a separate number in the report):
    where       Where do I find <button>?                 the answer shows the tab it is on (any tab, when the name is on several)
    does        What does <button> on the <tab> tab do?    the answer reuses most of the words of the button's own tip
    key         What is the shortcut for <button>?        the answer gives the key
    task        Which command does this: <the tip, without the name>     the answer names the button: a person describes the job, not the command
    set_where   Where is the setting <name>?              the answer shows its Preferences page
    set_does    What does the setting <name> do?          the answer reuses the setting's own help text
    set_task    Is there a setting for this: <help text>  the answer names the setting
    behaviour   the question a behaviour entry was written for (keys, gestures, what a click does)
    gap         Can MT Studio <something still open>?     the answer says how far it is (not yet, partly) instead of describing it as done
    refuse      Where do I find <a button that does not exist>?   the answer says it does not know
"""
from __future__ import annotations

import json
import random
import re
from collections import defaultdict
from pathlib import Path

from mtstudio.harness.benchmark import case

REGISTRY = Path(__file__).resolve().parents[2] / 'docs' / 'feature_registry' / 'features.json'
SMALL = set('a an and the of to in on for with by or at from into as its it is be this that your you'.split())
FAKE_FIRST = ['Quantum', 'Auto', 'Smart', 'Hyper', 'Magnetic', 'Liquid', 'Instant', 'Turbo', 'Holo', 'Elastic', 'Organic', 'Mirror-flux']
FAKE_SECOND = ['glue', 'weave', 'morph', 'stitch', 'melt', 'teleport', 'fold-back', 'spray', 'grow', 'knit', 'warp', 'clone-wave']


def _features(path: Path = REGISTRY) -> list[dict]:
    return json.loads(path.read_text(encoding='utf-8'))['features']


def _sentence(text: str) -> str:
    return re.split(r'(?<=[.;:])\s|\s\(', text.strip())[0].rstrip('.;: ')


def _expected(text: str, words: int = 8) -> str:
    """What an answer is compared with: whole sentences of the record until there are enough words ("Yes." alone left nothing to compare, so a right answer scored 0%)."""
    taken = []
    for sentence in re.split(r'(?<=[.;:])\s', text.strip()):
        taken.append(sentence)
        if len(' '.join(taken).split()) >= words:
            break
    return ' '.join(taken).rstrip('.;: ')


def _without(sentence: str, name: str) -> str:
    """The sentence with the words of the name taken out (the question must not give the answer away)."""
    for word in re.findall(r'[A-Za-z][A-Za-z0-9]+', name):
        if word.lower() not in SMALL:
            sentence = re.sub(rf'\b{re.escape(word)}\w*', ' ', sentence, flags=re.I)
    return re.sub(r'\s+', ' ', sentence).strip(' ,.-')


def _reads_well(tip: str, name: str) -> bool:
    """A task is asked only when taking the name out leaves a whole sentence: the name's words are not in the tip, or only as its first word
    ("Fillet a corner"). Taking them out of the middle left fragments ("every as a row", "two , tangent to both")."""
    words = [word.lower() for word in re.findall(r'[A-Za-z][A-Za-z0-9]+', name) if word.lower() not in SMALL]
    tip_words = re.findall(r'[A-Za-z][A-Za-z0-9]*', tip.lower())
    inside = [index for index, word in enumerate(tip_words) if any(word.startswith(part) for part in words)]
    return all(index == 0 for index in inside) and len(tip_words) - len(inside) >= 5


def _status_words(status: str) -> list[str]:
    lead = status.split(':', 1)[0].strip().lower()
    words = ['not yet', 'not built', 'not available', 'is open', 'planned', 'no ']
    return ([lead] if lead not in {'open', 'no'} else []) + words + (['partly', 'part of'] if lead.startswith(('partly', 'mostly')) else [])


def generate(*, seed: int = 0, refusals: int = 60, path: Path = REGISTRY) -> list[dict]:
    rows, rng, cases = _features(path), random.Random(seed), []
    ribbon = [row for row in rows if row['kind'] == 'ribbon']
    tabs_of = defaultdict(set)
    for row in ribbon:
        tabs_of[row['name']].add(row['tab'])
    every_name = {row['name'].lower() for row in rows}
    seen, tasks = set(), defaultdict(list)
    for row in ribbon:
        name, tab = row['name'], row['tab']
        if name not in seen and len(name) > 2:
            seen.add(name)
            cases.append(case(f'where:{row["id"]}', 'where', f'Where do I find {name}?', [{'answers': True}, {'shows_any': sorted(tabs_of[name])}], 'generated'))
            if row['keys'] and len(row['keys']) <= 12:
                cases.append(case(f'key:{row["id"]}', 'key', f'What is the shortcut for {name}?', [{'answers': True}, {'shows_any': [row['keys']]}], 'generated'))
        tip = _sentence(row['summary'])
        if len(tip.split()) >= 6:
            cases.append(case(f'does:{row["id"]}', 'does', f'What does {name} on the {tab} tab do?', [{'answers': True}, {'overlap': {'text': tip, 'min': 0.35}}], 'generated'))
            task = _without(tip, name)
            if _reads_well(tip, name):
                tasks[task.lower()].append(row)
    for task, owners in tasks.items():
        if len({row['name'] for row in owners}) == 1:   # two buttons with the same tip cannot be told apart by anyone
            row = owners[0]
            cases.append(case(f'task:{row["id"]}', 'task', f'Which command does this: {task[0].lower() + task[1:]}?', [{'answers': True}, {'shows_any': [row['name']]}], 'generated'))
    for row in (row for row in rows if row['kind'] == 'setting'):
        name, help_text = row['name'], _sentence(row['summary'])
        cases.append(case(f'set_where:{row["id"]}', 'set_where', f'Where is the setting {name}?', [{'answers': True}, {'shows_any': [row['tab'], 'Preferences']}], 'generated'))
        if len(help_text.split()) >= 6 and help_text.lower() != name.lower() and not help_text.lower().startswith('also'):
            cases.append(case(f'set_does:{row["id"]}', 'set_does', f'What does the setting {name} do?', [{'answers': True}, {'overlap': {'text': help_text, 'min': 0.35}}], 'generated'))
            task = _without(help_text, name)
            if _reads_well(help_text, name):
                cases.append(case(f'set_task:{row["id"]}', 'set_task', f'Is there a setting for this: {task[0].lower() + task[1:]}?', [{'answers': True}, {'shows_any': [name]}], 'generated'))
    for row in (row for row in rows if row['kind'] == 'behaviour'):
        cases.append(case(f'behaviour:{row["id"]}', 'behaviour', row['name'], [{'answers': True}, {'overlap': {'text': _expected(row['summary']), 'min': 0.35}}], 'generated'))
    for row in (row for row in rows if row['kind'] == 'gap'):
        want = re.sub(r'\*\*', '', row['name'])
        want = _sentence(want)
        done = row['status'].lower().startswith(('done', 'yes', 'built', 'had it'))   # "Had it": MT Studio had this before the survey asked
        cases.append(case(f'gap:{row["id"]}', 'gap', f'Can MT Studio do this: {want[0].lower() + want[1:]}?',
                          [{'answers': True}, {'not_mentions': ['Not yet:', 'is still open']}] if done else [{'mentions_any': _status_words(row['status'])}],   # done: the verdict, not a detail ("... do not yet")
                          'generated'))
    made, used = 0, set()
    while made < min(refusals, len(FAKE_FIRST) * len(FAKE_SECOND) // 2):
        fake = f'{rng.choice(FAKE_FIRST)} {rng.choice(FAKE_SECOND)}'
        if fake in used or fake.lower() in every_name or any(fake.lower() in name for name in every_name):
            continue
        used.add(fake)
        question = rng.choice((f'Where do I find the {fake} button?', f'What does the {fake} command do?', f'How do I use {fake} on a sketch?', f'Where is the {fake} setting?'))
        cases.append(case(f'refuse:{made}:{fake}', 'refuse', question, [{'refuses': True}], 'generated'))
        made += 1
    ids = [item['id'] for item in cases]
    if len(ids) != len(set(ids)):
        raise ValueError('Two app questions share an id.')
    return cases
