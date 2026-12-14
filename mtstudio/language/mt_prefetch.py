"""Work a `for each` loop will ask for, started before the loop runs (mtstudio.kernel.weld_prefetch).

Only weld contacts for now: a loop whose body welds with WeldAtContact or ContactWeldBead names the two solids of each pair in bindings
that the loop's variable decides (`weld.solidA = members[fromMember[j]]`). Those bindings are evaluated for every item first; a binding
that reads something made inside the loop body cannot be, and that item is simply not prefetched. Only an interactive Studio build with
native workers prefetches (MT_WELD_PREFETCH=0 turns it off); whatever goes wrong here, the loop runs as it would have.
"""
from __future__ import annotations

WELD_CLASSES = frozenset({'WeldAtContact', 'ContactWeldBead'})


def prefetch_welds(runtime, statement, items, context):
    import os
    from mtstudio.kernel import native_workers
    if os.environ.get('MT_WELD_PREFETCH') == '0' or not native_workers.interactive() or len(items) < 2:
        return 0
    try:
        rows = _weld_rows(runtime, statement['body'])
        if not rows:
            return 0
        keys = []
        for item in items:
            local = {**context, statement['variable']: item}
            for row, definition in rows:
                key = _pair(runtime, row, definition, local)
                if key is not None:
                    keys.append(key)
        from mtstudio.kernel import weld_prefetch
        return weld_prefetch.submit(keys)
    except Exception:          # only a speed-up
        return 0


def _weld_rows(runtime, body):
    from mtstudio.language.mt_composites import method_class
    found = []
    for row in body:
        if row.get('kind') != 'module':
            continue
        try:
            definition = method_class(runtime.catalog, row['class'])
        except (ValueError, KeyError):
            continue
        if definition.get('mt_name') in WELD_CLASSES:
            found.append((row, definition))
    return found


def _pair(runtime, row, definition, local):
    """The contact pair key (geometry_contact_weld._pair_key) this weld module will search for, or None when its inputs cannot be known yet."""
    from mtstudio.kernel.geometry_contact_weld import _pair_key
    from mtstudio.kernel.geometry_kernel import _num, spec_of
    from mtstudio.language.mt_compute import plain
    bindings = row.get('bindings') or {}
    if 'solidA' not in bindings or 'solidB' not in bindings:
        return None
    defaults = {p['id']: p for p in definition.get('configuration', [])}

    def value(name, kind):
        if name in bindings:
            return plain(runtime.argument(bindings[name], kind, local))
        parameter = defaults.get(name) or {}
        if parameter.get('default') is None:
            return None
        return plain(runtime.argument(parameter['default'], kind, {}))
    try:
        a, b = value('solidA', 'Solid'), value('solidB', 'Solid')
        size = value('size', 'Length')
        avoid = value('avoid', 'List<Solid>') or []
        spec = {'a': spec_of(a), 'b': spec_of(b), 'size': _num(size, 'size', positive=True), 'avoid': [spec_of(x) for x in avoid]}
    except Exception:
        return None
    return _pair_key(spec)
