"""Spec packs: the tables the fabricate tools read (pipe sizes, cable types, flanges, hole fits, drills, machining data) as JSON in `Standard Library/Specs`.

A file of the same name in `User Library/Specs` adds its entries to the built-in ones (an entry with the same name replaces it), so a shop adds its own standards, drills or
cutting data without touching the library. `spec_names` lists a pack's names for the drop-down of an input: `domain specNames("hole_fits")`."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

SPECS = Path(__file__).resolve().parents[2] / 'model_library' / 'Standard Library' / 'Specs'
USER_SPECS = Path(__file__).resolve().parents[2] / 'model_library' / 'User Library' / 'Specs'


@lru_cache(maxsize=None)
def _load(name, stamp):
    built_in = SPECS / name
    pack = json.loads(built_in.read_text(encoding='utf-8')) if built_in.is_file() else {}   # a pack may exist only in the User Library (compiled from a document)
    user = USER_SPECS / name
    if user.is_file():   # a file of the same name in the User Library's Specs folder adds its own entries to the built-in ones
        try:
            extra = json.loads(user.read_text(encoding='utf-8'))
        except ValueError as error:
            raise ValueError(f'User Library/Specs/{name} is not valid JSON: {error}')
        if not isinstance(extra, dict):
            raise ValueError(f'User Library/Specs/{name} must be an object with one entry per name')
        pack = {**pack, **extra}
    return pack


def _pack(name):
    user = USER_SPECS / name
    return _load(name, user.stat().st_mtime_ns if user.is_file() else 0)


def spec_names(pack, optional=False):
    """The names a spec pack offers (its keys), for the drop-down of an input: `domain specNames("pipe_sizes", "optional")`, where "optional" adds the empty choice."""
    name = str(pack).strip()
    if not name.replace('_', '').isalnum():
        raise ValueError(f'specNames needs the name of a spec pack, for example "pipe_sizes" (got {pack!r})')
    return ([''] if optional else []) + list(_pack(name + '.json'))


def optional_pack(name):
    """A pack that may not exist at all ({} then): the built-in file and the User Library's, merged as `_pack` does."""
    return _pack(name) if ((SPECS / name).is_file() or (USER_SPECS / name).is_file()) else {}
