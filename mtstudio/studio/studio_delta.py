"""Leave out of a workspace reply the big records the browser already holds, so an edit that moves one wheel does not send all 941 solids again.

The browser names itself with a header, `X-MT-Delta: <client>.<ack>[.<held>...]`, where `ack` is the number of the last reply it fully read
(0 for none) and `held` the other replies it keeps. For the lists that carry the weight (the solids' meshes, the program trace, the catalog
templates, the lists of solids per port) the reply gives each record a fingerprint (a hash of its JSON) and sends a record only when its
fingerprint was in none of those replies. The parameter origins /evaluate writes into a solid's provenance are left out of its fingerprint and
sent beside it (ORIGINS), so an /evaluate reply names its solids as the /edit reply of the same build does. A record that is left out is `null` in the list and the
reply's `delta` section says which fingerprint belongs there; the browser takes the record from the reply it kept.
Only replies the browser acknowledged count, so a reply that was lost, read late or dropped never causes a hole: the server just sends more.
A reply without the header and a reply with no wireframe are sent whole, as before; a client that has acknowledged nothing gets every
record, each once.

What changed is sent, but not what it holds that did not (a one-parameter Bicycle /edit was 8.4 MB, 4.5 MB of it unchanged):
- a changed record of the program trace or the body graph has its own lists of records named too (NESTED: a call's solids, a node's calls);
- a record that comes twice in one reply is sent the first time only (a moved wheel is the result of three calls and of its port);
- a moved solid's triangles (or vertices) that a held solid has are taken from that one ('arrays', _take_arrays);
- a list reached at two places of the reply (the wireframe at 'wireframe' and 'geometry.wireframe') is named once;
- a list's names that are as in a held reply are sent as the ones that differ ('base', 'changed': _against_base), its origins as 'same_extra';
- a few whole values that seldom change (FIELDS: the source map, the saved text, the graph's edges) are named as records;
- an object copied here to leave records out is sent as that copy wherever else the reply holds it (`substitutes`, studio_transport.share);
- a solid that only moved is sent as the held solid it moved from and the move, when the browser's float64 arithmetic gives its very
  vertices (_moved, checked here with numpy operation for operation; a Bicycle wheelbase edit: 1.9 MB of vertices);
- a changed record of a list that is not NESTED (a call's solids, a port's, the meshes) is sent as what differs from the version held at
  the same place ('patch', _patch_record; the moved wheel as each call made it, 1.1 MB of the same edit).
A Bicycle wheelbase edit is 1.9 MB (4.5 MB before these two), and the browser ends up with the whole reply bit for bit
(tests/test_studio_delta.py compares numbers by their 64 bits and objects by their keys in order).

A model opened from the saved reply (workspace_cache) is sent whole too, but it names its records like any other reply: the cache keeps the
fingerprints of the saved body beside it (`lists_of_body`, worked out when it is saved), and the reply is given a new number for this browser
(`register`) and the 'delta' section (`attach`). So the first edit after opening leaves out what did not change, as later edits do.
"""
from __future__ import annotations

import hashlib
import itertools
import threading
from collections import OrderedDict

try:
    import orjson
except ImportError:      # fingerprints need a fast serialiser; without one nothing is left out
    orjson = None

NAMING = 4               # how records are named (lists_of_body); a saved reply named another way is named again (workspace_cache)
MIN_BYTES = 512          # a smaller record costs less to send than its fingerprint
KEEP_REPLIES = 4         # replies remembered per client (the browser keeps the same number)
KEEP_CLIENTS = 8
_counter = itertools.count(1)
_lock = threading.Lock()
_clients: 'OrderedDict[str, OrderedDict[int, dict]]' = OrderedDict()

# Where the heavy lists sit inside a workspace (a dict with 'geometry', 'wireframe', 'catalog').
LISTS = (('geometry', 'wireframe', 'meshes'), ('geometry', 'wireframe', 'program_trace'), ('wireframe', 'meshes'),
         ('wireframe', 'program_trace'), ('catalog', 'templates'), ('catalog', 'methods'), ('body_graph', 'nodes'),
         ('geometry', 'wireframe', 'port_results', 'make_output'), ('wireframe', 'port_results', 'make_output'),
         ('body_graph', 'contract', 'evaluated_outputs'))
# A list that is a value in one of these objects (a port's solids in port_results, a class result in evaluated_outputs) is named record by
# record too, at its own path (path + its key).
# A record of these lists that is sent (it changed) has its own lists of records named too, at their own paths (path + index + field + key):
# a changed call of the program trace carries the solids it took and made ('inputs', 'outputs'), and most of them did not change (the
# Bicycle's top call holds all 941 solids, 1.6 MB, and changes whenever one wheel moves). A body graph node holds its calls and their results:
# a text that grew by one character moves every node's span, and the Bicycle's 119 nodes (3.5 MB) were all sent again. A field that is an
# object has each of its lists named; a field that is a list is named itself.
NESTED = {'program_trace': ('inputs', 'outputs'), 'nodes': ('runtime_calls', 'evaluated_outputs')}
# A solid that is sent (it moved) often keeps its triangles, or all its lists: an array of ARRAYS that a record the browser holds has is
# left out too (null), and the list's 'arrays' says which held record to take it from ({index or key: {field: that record's fingerprint}}).
MIN_ARRAY_BYTES = 128
# Whole values that stay the same from one edit to the next and are named as one record each ({where: keys of that object}): the text's
# map of where each name is written, the text as saved, the body graph's edges (150 kB of a Bicycle edit, sent again with every change).
# Not the values the window compares by identity (recipe, geometry: acceptedSourcePreview), which a held copy would make equal.
FIELDS = (((), ('source_map', 'saved_source')), (('body_graph',), ('edges',)))


class Request:
    """What the header says: who is asking, the last reply they read (`ack`) and every reply they still hold (`held`, `ack` among them)."""
    def __init__(self, client: str, ack: int, held=()):
        self.client, self.ack = client, ack
        self.held = tuple(dict.fromkeys((ack, *held)))


def parse(header):
    """`<client>.<ack>[.<held>...]`: a browser names the last reply it read and then the others it keeps (workspaceTransport.js
    deltaHeader); one that names only the last is read as before."""
    if not header or orjson is None:
        return None
    client, _, rest = header.partition('.')
    if not client or len(client) > 64 or not client.replace('-', '').isalnum():
        return None
    numbers = [int(part) if part.isdigit() and len(part) < 12 else 0 for part in rest.split('.')[:2 * KEEP_REPLIES]]
    return Request(client, numbers[0], [number for number in numbers[1:] if number])


def fingerprint(item, keep=True, store=False):
    """A short name for a record's content, or None when it is too small to be worth naming (or not a record).
    A shown solid's vertex and triangle lists (most of a reply's bytes) are named by a hash of their own JSON, kept per list object
    (_array_name: a solid's lists are made once and shared by its copies, kernel.solid_copy), and the record by the rest of its JSON and
    those names; rows of the call trace that point_line_evaluator keeps are named once (kept_fingerprint). The name still depends on the
    content alone, so a record read back from a saved reply (lists_of_body) is named as it was when it was sent.
    With `store`, the JSON the name was worked out from is kept under it (_RAW), so a later version of the record can be sent as what
    differs from this one (_patch)."""
    if not isinstance(item, dict):
        return None
    kept = _STABLE.get(id(item))
    if kept is not None and kept[0] is item and kept[1] is not _UNNAMED and kept[2] == (keep, store):
        if GUARD and _fingerprint(item, keep, False) != kept[1]:
            raise RuntimeError('a record named as stable was changed after it was named: ' + str(item.get('id')))
        return kept[1]
    from mtstudio.language.point_line_evaluator import kept_fingerprint
    fp = kept_fingerprint(item, lambda record: _fingerprint(record, keep, store))
    if kept is not None and kept[0] is item:
        kept[1], kept[2] = fp, (keep, store)
    return fp


# Records that are never changed once made (a catalog record and its trimmed copy: studio_transport.lean_catalog), named once:
# id -> [the record, its name or _UNNAMED, the (keep, store) it was named with]. MT_GUARD_SHARED=1 (the tests) names them again on every
# use and raises if a name changed.
_STABLE: dict = {}
STABLE_KEPT = 40000
_UNNAMED = object()
import os as _os
GUARD = _os.environ.get('MT_GUARD_SHARED') == '1'


def stable(item):
    """Mark a record as never changed from now on (see _STABLE); returns it."""
    if isinstance(item, dict):
        kept = _STABLE.get(id(item))
        if kept is None or kept[0] is not item:
            if len(_STABLE) >= STABLE_KEPT:
                for old in list(_STABLE)[:STABLE_KEPT // 4]:
                    _STABLE.pop(old, None)
            _STABLE[id(item)] = [item, _UNNAMED, None]
    return item


ARRAYS = ('vertices', 'triangles')


def _fingerprint(item, keep=True, store=False):
    arrays = [(key, item[key]) for key in ARRAYS if type(item.get(key)) is list]
    try:
        if not arrays:
            raw = rest = orjson.dumps(item, option=orjson.OPT_NON_STR_KEYS)
            size = len(raw)
        else:
            names = [_array_name(array, keep) for _, array in arrays]
            rest = orjson.dumps({key: value for key, value in item.items() if key not in ARRAYS}, option=orjson.OPT_NON_STR_KEYS)
            raw = b'|'.join([rest, *[key.encode() + b':' + name for (key, _), (name, _) in zip(arrays, names)]])
            size = len(rest) + sum(length for _, length in names)
    except (TypeError, ValueError):
        return None
    if size < MIN_BYTES:
        return None
    fp = hashlib.blake2b(raw, digest_size=12).hexdigest()
    if store:
        _keep_raw(fp, rest, tuple(item) if arrays else None, tuple(key for key in ARRAYS if key in item))   # all left out of `rest`
    return fp


# What a record held by a browser was, by its name, so the next version of it (a moved wheel as the mate call made it: the same record
# but for its bounds and the place in its build) is sent as what differs ('patch', _patch): {fp: (its JSON without its ARRAYS, its keys in
# order when it has ARRAYS, the keys of those)}. Only records of the lists that are not NESTED (a call's solids, a port's solids, the meshes),
# whose JSON fingerprint() writes anyway; the oldest go first past RAW_BYTES.
RAW_BYTES = 48_000_000
_RAW: 'OrderedDict[str, tuple]' = OrderedDict()
_raw_size = [0]
_store_lock = threading.Lock()


def _keep_raw(fp, rest, keys, arrays):
    with _store_lock:
        if fp in _RAW:
            _RAW.move_to_end(fp)
            return
        _RAW[fp] = (rest, keys, arrays)
        _raw_size[0] += len(rest)
        while _raw_size[0] > RAW_BYTES and _RAW:
            _, (dropped, _, _) = _RAW.popitem(last=False)
            _raw_size[0] -= len(dropped)


_ABSENT = object()       # an ARRAYS field of a stored record: not in its JSON, so always sent (or taken) anew


def _stored(fp):
    """The record a name was worked out from (its ARRAYS as _ABSENT), or None when it is no longer kept."""
    with _store_lock:
        kept = _RAW.get(fp)
        if kept is not None:
            _RAW.move_to_end(fp)
    if kept is None:
        return None
    rest, keys, arrays = kept
    value = orjson.loads(rest)
    if keys is None:
        return value if isinstance(value, dict) else None
    return {key: (_ABSENT if key in arrays else value[key]) for key in keys} if all(key in arrays or key in value for key in keys) else None


_ARRAYS = {}             # id(list) -> (that list, (its name, its JSON length)); the list is held so its id is not reused
ARRAY_NAMES = 8192       # a large model shows about a thousand solids, two lists each


def _array_name(array, keep=True):
    kept = _ARRAYS.get(id(array))
    if kept is not None and kept[0] is array:
        return kept[1]
    raw = orjson.dumps(array, option=orjson.OPT_NON_STR_KEYS)
    named = (hashlib.blake2b(raw, digest_size=16).digest(), len(raw))
    if not keep:           # lists read back from a saved reply: named, not held
        return named
    if len(_ARRAYS) >= ARRAY_NAMES:
        for stale in list(_ARRAYS)[:ARRAY_NAMES // 4]:
            _ARRAYS.pop(stale, None)
    _ARRAYS[id(array)] = (array, named)
    return named


# What /evaluate adds to a solid's provenance (studio_parameter_controls.generated_parameter_origins) and the /edit reply of the same build
# does not have. A record is named and sent without them, and the delta section carries them beside it ('extra': {index or key: {field:
# value}}), which the browser puts back once the record is in place; so the solids of an /evaluate reply are named as those of the /edit
# reply (and of the previous /evaluate), and a moved wheel is not sent twice.
ORIGINS = ('configuration_dependencies', 'parameter_origin')


def split(item):
    """(the record without ORIGINS in its provenance, {field: value} taken out); (item, None) when it has none."""
    provenance = item.get('provenance') if isinstance(item, dict) else None
    if not isinstance(provenance, dict) or not any(key in provenance for key in ORIGINS):
        return item, None
    return ({**item, 'provenance': {key: value for key, value in provenance.items() if key not in ORIGINS}},
            {key: provenance[key] for key in ORIGINS if key in provenance})


def _dig(root, path):
    for key in path:
        if isinstance(root, dict):
            root = root.get(key)
        elif isinstance(root, list) and isinstance(key, int) and 0 <= key < len(root):
            root = root[key]
        else:
            return None
    return root


def apply(value, request, remember=True, keep=True, substitutes=None, arrays_out=None):
    """(value with the records the browser holds left out, the 'delta' section to send); (value, None) when the reply has no part in this.
    `value` is the reply as the transport has it (a workspace, or {'workspace': workspace}); it is not changed. With a dict `substitutes`,
    {id of an object: its copy with records left out} is put in it for every object on the way to a list that was named: the same object
    held at another place of the reply (a trace call in a body graph node's runtime_calls) is to be sent as that copy, which the transport
    then sends once and the browser restores once (studio_transport.share)."""
    if request is None or not isinstance(value, dict):
        return value, None
    nested = isinstance(value.get('workspace'), dict)
    root = value['workspace'] if nested else value
    if not isinstance(root.get('wireframe') or _dig(root, ('geometry', 'wireframe')), dict):
        return value, None
    # Every reply the browser says it holds counts, and it keeps their records by fingerprint whichever list they came in
    # (workspaceTransport.js restoreHeld): an /edit reply after an /evaluate one takes its solids from the /evaluate reply and its catalog
    # from the /edit reply before it. A number this server does not remember (or another client's) adds nothing.
    with _lock:
        generations = _clients.get(request.client) or {}
        held = [(generation, generations[generation]) for generation in request.held if generation in generations]
    have = set().union(*(names for _, (kept_lists, _, _) in held for names in kept_lists.values()))
    have_arrays = {}                      # an array's name -> the fingerprint of a held record that has it
    for _, (_, arrays, _) in held:
        have_arrays.update(arrays)
    new_root, copies, reduced, kept = dict(root), {}, {}, {}      # copies: id of a parent -> its copy; reduced: id of a list -> (list, fingerprints)
    lists, splits, paths, arrays_kept, sent = [], {}, list(LISTS), {}, set()
    for path in paths:                    # grows: a port's list of solids in port_results is named record by record too
        source = _dig(root, path)
        if not isinstance(source, (list, dict)) or not source:
            continue
        name = '.'.join(map(str, path))
        here = _path_key((['workspace'] if nested else []) + list(path))
        first = id(source) not in reduced
        # a list of records that hold no lists of records named apart (a call's solids, a port's, the meshes): what each record was is
        # kept (fingerprint's store), and a changed one is sent as moved or patched from the version the browser holds at this place
        leaf = path[0] != 'catalog' and path[-1] not in NESTED and path[-1] != 'runtime_calls'
        if first:
            pairs = enumerate(source) if isinstance(source, list) else source.items()
            items, fps, extra, taken, patches = ([] if isinstance(source, list) else {}), ([] if isinstance(source, list) else {}), {}, {}, {}
            for key, item in pairs:
                if id(item) not in splits:        # a record in two lists stays one record (the transport sends it once)
                    splits[id(item)] = split(item)
                record, origins = splits[id(item)]
                fp = fingerprint(record, keep, store=leaf)
                if fp is None:
                    record = item                 # not named: sent as it is
                elif origins:
                    extra[str(key)] = origins
                if fp is not None and (remember or arrays_out is not None):
                    record = _take_arrays(record, fp, fp in have, have_arrays, arrays_kept, taken, key, keep, store=leaf)
                if fp is not None and fp not in have:
                    # sent once: a record that comes again further on in this reply (a moved wheel is the result of three calls and of
                    # its port) is left out there, and the browser takes it from where it came first (restoreHeld reads in this order)
                    if fp in sent:
                        record = None
                    elif remember:
                        sent.add(fp)
                        if leaf and held and isinstance(record, dict):
                            bases = _bases(held, here, key)
                            triangles = (taken.get(str(key)) or {}).get('triangles')
                            if triangles is not None:     # the same triangles: perhaps only moved
                                record = _move_vertices(record, fp, [*bases, triangles], taken, key)
                            patch = _patch_record(record, fp, bases) if bases else None
                            if patch is not None:
                                patches[str(key)] = patch
                                record = None
                record = None if fp is not None and fp in have else record
                if isinstance(source, list):      # fingerprints in step with the list
                    items.append(record); fps.append(fp)
                else:                             # a dict: fingerprints by key
                    items[key] = record; fps[key] = fp
            reduced[id(source)] = (items, fps, extra, taken, patches)
            copies[id(source)] = items        # the reduced copy is also where its lists go (below)
        items, fps, extra, taken, patches = reduced[id(source)]
        # The same list reached again (the wireframe sits at 'wireframe' and 'geometry.wireframe'): the transport sends it once and the
        # browser reads both places as one list (studio_transport.share: an object of more than three items is shared), so naming it
        # again would only send its fingerprints twice (0.5 MB of a Bicycle edit). A short one is not shared: it is named at each place.
        again = not first and len(source) > 3
        if not again and isinstance(source, dict):
            paths.extend(path + (key,) for key, item in source.items() if isinstance(item, list) and item)
        if not again and isinstance(source, list) and path[-1] in NESTED:
            for index, item in enumerate(items):          # a record sent: its own lists of records, named (NESTED)
                if not isinstance(item, dict):
                    continue
                for field in NESTED[path[-1]]:
                    child = item.get(field)
                    if isinstance(child, list) and child:
                        paths.append(path + (index, field))
                    elif isinstance(child, dict):
                        paths.extend(path + (index, field, key) for key, value in child.items() if isinstance(value, list) and value)
        node, original = new_root, root
        for key in path[:-1]:
            original = original[key]
            if id(original) not in copies:
                copies[id(original)] = dict(original) if isinstance(original, dict) else list(original)
            node[key] = copies[id(original)]
            node = node[key]
        node[path[-1]] = items
        if again:
            continue
        named = {fp for fp in (fps.values() if isinstance(fps, dict) else fps) if fp}
        if not named and any(isinstance(key, int) for key in path):
            continue                      # a list inside a sent record (NESTED) with nothing named in it: nothing left out, nothing to say
        kept[name] = named
        lists.append({'path': (['workspace'] if nested else []) + list(path), 'fps': fps, **({'extra': extra} if extra else {}),
                      **({'arrays': taken} if taken else {}), **({'patch': patches} if patches else {})})
    for parent, keys in FIELDS:            # whole values, named one by one under their object (FIELDS)
        holder = _dig(root, parent)
        if not isinstance(holder, dict):
            continue
        fps = {key: _value_fingerprint(holder[key]) for key in keys if holder.get(key)}
        fps = {key: fp for key, fp in fps.items() if fp}
        if not fps:
            continue
        node, original = new_root, root
        for key in parent:
            original = original[key]
            if id(original) not in copies:
                copies[id(original)] = dict(original)
            node[key] = copies[id(original)]
            node = node[key]
        for key, fp in fps.items():
            if fp in have or fp in sent:
                node[key] = None
            elif remember:
                sent.add(fp)
        kept['#' + '.'.join(parent)] = set(fps.values())
        lists.append({'path': (['workspace'] if nested else []) + list(parent), 'fps': fps})
    if not lists:
        return value, None
    if not remember:
        if arrays_out is not None:
            arrays_out.update((name.hex(), fp) for name, fp in arrays_kept.items())
        return value, {'gen': 0, 'lists': lists}
    if substitutes is not None:            # every other place that holds one of these objects holds its copy (see shared_workspace)
        for original_id, copy in copies.items():
            substitutes[original_id] = copy
    orders = {_path_key(entry['path']): (entry['fps'], entry.get('extra')) for entry in lists}
    generation = _remember(request, kept, arrays_kept, orders)
    return ({**value, 'workspace': new_root} if nested else new_root), {'gen': generation, 'lists': [_against_base(entry, held) for entry in lists]}


def _value_fingerprint(value):
    """The name of a whole value (FIELDS), or None when it is too small to be worth naming."""
    try:
        raw = orjson.dumps(value, option=orjson.OPT_NON_STR_KEYS)
    except (TypeError, ValueError):
        return None
    return hashlib.blake2b(raw, digest_size=12).hexdigest() if len(raw) >= MIN_BYTES else None


def _path_key(path):
    return '.'.join(map(str, path))


def _other_place(key):
    """The key of the same list at the wireframe's other place (geometry.wireframe.<rest> or wireframe.<rest>), or None."""
    prefix = 'workspace.' if key.startswith('workspace.') else ''
    rest = key[len(prefix):]
    if rest.startswith('geometry.wireframe.'):
        return prefix + rest[len('geometry.'):]
    if rest.startswith('wireframe.'):
        return prefix + 'geometry.' + rest
    return None


def _against_base(entry, held):
    """The entry as sent: when a held reply named a list at the same place with the same length (or the same keys), only the
    fingerprints that differ from it ('base': that reply, 'changed': {index or key: fp}), and its parameter origins as 'same_extra'
    when they are those of that reply. The 9,265 names of a Bicycle's trace (0.25 MB) were sent whole with every edit and /evaluate."""
    fps, extra, key = entry['fps'], entry.get('extra'), _path_key(entry['path'])
    for generation, (_, _, orders) in held:
        # the same place, or the same list at its other place: an /evaluate reply has the wireframe alone, the /edit reply before it
        # named its lists under geometry.wireframe (and the copy at 'wireframe' is the same list, not named again)
        at = next((place for place in (key, _other_place(key)) if place and place in orders), None)
        order = orders.get(at) if at else None
        if order is None or type(order[0]) is not type(fps) or len(order[0]) != len(fps):
            continue
        base, base_extra = order
        if isinstance(fps, list):
            changed = {str(index): fp for index, (fp, was) in enumerate(zip(fps, base)) if fp != was}
        else:
            if list(base) != list(fps):
                continue
            changed = {name: fp for name, fp in fps.items() if base[name] != fp}
        if len(changed) * 2 > len(fps):
            return entry                  # mostly changed: the whole list is as short
        compact = {key_: value for key_, value in entry.items() if key_ not in ('fps', 'extra')}
        compact.update({'base': generation, 'changed': changed, **({'base_path': at.split('.')} if at != key else {})})
        if extra and extra == base_extra:
            compact['same_extra'] = True
        elif extra:
            compact['extra'] = extra
        return compact
    return entry


def _take_arrays(record, fp, held, have_arrays, arrays_kept, taken, key, keep=True, store=False):
    """The record with each of its ARRAYS that a held record has left out (None), noted in `taken` ({key: {field: that record's
    fingerprint}}); every array of a named record is noted in `arrays_kept` as held by it from this reply on. With `store`, the
    record's vertices are kept under its name (_VERTICES), so a solid that later only moved can be sent as moved from this one."""
    if not isinstance(record, dict):
        return record
    for field in ARRAYS:
        array = record.get(field)
        if type(array) is not list or not array:
            continue
        name, length = _array_name(array, keep)
        if not held and length >= MIN_ARRAY_BYTES:
            holder = have_arrays.get(name)
            if holder is not None and holder != fp:
                record = {**record, field: None}
                taken.setdefault(str(key), {})[field] = holder
        arrays_kept.setdefault(name, fp)
        if store and field == 'vertices' and length >= MIN_ARRAY_BYTES:
            _keep_vertices(fp, array, keep)
    return record


# A solid that only moved (the same triangles, every vertex put through one rotation and shift: a wheel when the wheelbase changes) is
# sent as the solid the browser holds that it moved from and the move, not as its new vertices (1.9 MB of a Bicycle edit): 'arrays' then
# says {key: {'vertices': {'from': fp, 't': [a shift] or 'm': [12 numbers, the rows of a 3x4 matrix], 's': 1e6, 'fix': {index:
# vertex}}}}. The browser works each vertex out in float64 as workspaceTransport.js movedVertices does: x' = x + t0, or
# ((m0*x + m1*y) + m2*z) + m3 (and the other two rows), then, with 's', rounded to 1/s as point_line_evaluator._rounded rounds the vertices sent (floor, and up from a half). The
# server works the same numbers out with numpy, in the same order (_as_browser): only the vertices that come out bit for bit as the
# solid's own are left to the browser; the others are sent as they are ('fix'), and when more than one in MAX_FIXES of them would be,
# the vertices are sent whole. So the browser holds the very numbers the whole reply gives it.
VERTEX_RECORDS = 2048    # a large model shows about a thousand solids
MAX_FIXES = 8
SCALES = (1e6, None)
_VERTICES: 'OrderedDict[str, object]' = OrderedDict()   # fp of a named solid -> its vertices (the list sent, or a float64 array of it)
_NUMBER_TYPES = frozenset({float, int})


def _keep_vertices(fp, array, keep):
    with _store_lock:
        if fp in _VERTICES:
            _VERTICES.move_to_end(fp)
            return
    if not keep:                          # read back from a saved reply: kept as numbers, not as the lists read
        try:
            import numpy
            array = numpy.asarray(array, dtype=numpy.float64)
        except (ImportError, TypeError, ValueError):
            return
    with _store_lock:
        _VERTICES[fp] = array
        while len(_VERTICES) > VERTEX_RECORDS:
            _VERTICES.popitem(last=False)


def _held_vertices(fp):
    """The vertices of a solid the browser holds as a float64 array (kept so once worked out), or None."""
    with _store_lock:
        held = _VERTICES.get(fp)
    if held is None or not isinstance(held, list):
        return held
    try:
        import numpy
        held = numpy.asarray(held, dtype=numpy.float64)
    except (ImportError, TypeError, ValueError):
        return None
    with _store_lock:
        if fp in _VERTICES:
            _VERTICES[fp] = held
    return held


def _as_browser(held, move, scale):
    """The vertices workspaceTransport.js movedVertices makes from `held` (an n x 3 float64 array), operation for operation: `move` is
    a shift (3 numbers: x + t0) or a turn and shift (12, the rows of a 3x4 matrix: ((m0*x + m1*y) + m2*z) + m3)."""
    import numpy
    x, y, z = held[:, 0], held[:, 1], held[:, 2]
    out = numpy.empty_like(held)
    for row in range(3):
        if len(move) == 3:
            value = held[:, row] + move[row]
        else:
            a, b, c, d = move[4 * row:4 * row + 4]
            value = a * x + b * y
            value = value + c * z
            value = value + d
        if scale is not None:
            scaled = value * scale
            whole = numpy.floor(scaled)
            whole = whole + (scaled - whole >= 0.5)
            whole = numpy.where(whole == 0, numpy.copysign(0.0, scaled), whole)    # 0 keeps the sign of what was rounded
            value = whole / scale
        out[:, row] = value
    return out


def _moved(new, held):
    """{'m', 's', 'fix'} that makes the vertex list `new` from `held` (vertices the browser holds) in the browser, exactly; None when
    no rigid move does that for all but a few of them (_as_browser, MAX_FIXES)."""
    try:
        import numpy
    except ImportError:
        return None
    if len(new) != len(held) or len(new) < 8:
        return None
    try:
        if set(map(len, new)) != {3} or not _NUMBER_TYPES.issuperset(map(type, itertools.chain.from_iterable(new))):
            return None                   # three numbers each: a bool or a string would not come back as a number
        target = numpy.fromiter(itertools.chain.from_iterable(new), dtype=numpy.float64, count=3 * len(new)).reshape(-1, 3)
        source = numpy.asarray(held, dtype=numpy.float64)
    except (TypeError, ValueError):
        return None
    if target.shape != source.shape or target.ndim != 2 or target.shape[1] != 3:
        return None
    if not (numpy.isfinite(target).all() and numpy.isfinite(source).all()):
        return None
    shift = target - source
    extent = max(float(numpy.ptp(target, axis=0).max()), 1.0)
    fits = []
    if float(numpy.ptp(shift, axis=0).max()) <= 1e-4 * extent:      # moved along: the same matrix, a shift
        mean = shift.mean(axis=0)
        for offset in (numpy.round(mean * 1e6) / 1e6, mean):
            # a shift of 0 is sent as -0.0: x + -0.0 is x for every x, -0.0 too (-0.0 + 0.0 is 0.0)
            fits.append(('t', [float(value) if value != 0 else -0.0 for value in offset]))
    else:                                 # turned: the best rotation (Kabsch)
        centre_source, centre_target = source.mean(axis=0), target.mean(axis=0)
        u, _, wt = numpy.linalg.svd((source - centre_source).T @ (target - centre_target))
        sign = 1.0 if numpy.linalg.det(wt.T @ u.T) > 0 else -1.0
        rotation = wt.T @ numpy.diag([1.0, 1.0, sign]) @ u.T
        offset = centre_target - rotation @ centre_source
        if float(numpy.abs(source @ rotation.T + offset - target).max()) > 1e-4 * extent:
            return None
        fits.append(('m', [float(value) for row in range(3) for value in (*rotation[row], offset[row])]))
    wanted, best = target.view(numpy.int64), None
    for kind, move in fits:
        for scale in SCALES:
            wrong = numpy.flatnonzero((_as_browser(source, move, scale).view(numpy.int64) != wanted).any(axis=1))
            if best is None or len(wrong) < len(best[3]):
                best = (kind, move, scale, wrong)
            if not len(wrong):
                break
        if not len(best[3]):
            break
    kind, move, scale, wrong = best
    if len(wrong) * MAX_FIXES > len(new):
        return None
    return {kind: move, **({'s': scale} if scale is not None else {}), **({'fix': {str(index): new[index] for index in wrong.tolist()}} if len(wrong) else {})}


def _move_vertices(record, fp, sources, taken, key):
    """The record with its vertices left out when one of `sources` (fps of solids the browser holds) moved gives them (_moved)."""
    vertices = record.get('vertices')
    if type(vertices) is not list or len(vertices) < 8:
        return record
    for source in sources:
        held = _held_vertices(source) if source != fp else None
        spec = _moved(vertices, held) if held is not None else None
        if spec is not None:
            taken.setdefault(str(key), {})['vertices'] = {'from': source, **spec}
            return {**record, 'vertices': None}
    return record


# A record that changed is sent as what differs from the version of it the browser holds at the same place ('patch': {key: {'from':
# that version's fp, 'v': {field: its new value}, 'd': {field: a patch of that field}}}): the moved wheel as each call made it differs
# from before in its bounds and the place in its build, and the rest of it (1.4 kB, 600 of them in a Bicycle edit) was sent again.
# The browser copies the held record and puts the new values in (workspaceTransport.js patched); a patch is made only where the keys are
# the same and in the same order, and a value counts as unchanged only when its JSON is (so 0.0 and -0.0, 1 and 1.0 are not the same).
PATCH_SHARE = 0.75       # a patch is sent when it is smaller than this share of the record


def _same(was, value):
    if was is value:
        return True
    if type(was) is not type(value) or was != value:
        return False
    if type(value) in (dict, list, float):
        return orjson.dumps(was, option=orjson.OPT_NON_STR_KEYS) == orjson.dumps(value, option=orjson.OPT_NON_STR_KEYS)
    return True


def _patch(base, target):
    """{'v': {key: value}, 'd': {key: patch}} that turns `base` into `target`, or None when their keys (in order) or lengths differ."""
    if type(target) is dict:
        if type(base) is not dict or list(base) != list(target):
            return None
        pairs = target.items()
    elif type(target) is list:
        if type(base) is not list or len(base) != len(target):
            return None
        pairs = enumerate(target)
    else:
        return None
    values, deeper = {}, {}
    for key, value in pairs:
        was = base[key]
        if was is not _ABSENT and _same(was, value):
            continue
        sub = _patch(was, value) if was is not _ABSENT and type(value) in (dict, list) and value else None
        if sub is not None and len(orjson.dumps(sub)) < len(orjson.dumps(value, option=orjson.OPT_NON_STR_KEYS)):
            deeper[str(key)] = sub
        else:
            values[str(key)] = value
    return {**({'v': values} if values else {}), **({'d': deeper} if deeper else {})}


def _patch_record(record, fp, bases):
    """{'from', 'v', 'd'} turning one of `bases` (fps of the versions the browser holds at this place) into `record`, or None."""
    try:
        whole = None
        for base in bases:
            if base == fp:
                continue
            held = _stored(base)
            patch = _patch(held, record) if held is not None else None
            if patch is None:
                continue
            if whole is None:             # its JSON without its ARRAYS, as fingerprint() kept it
                with _store_lock:
                    kept = _RAW.get(fp)
                whole = len(kept[0]) if kept is not None else len(orjson.dumps(
                    {key: value for key, value in record.items() if type(value) is not list or key not in ARRAYS}, option=orjson.OPT_NON_STR_KEYS))
            if len(orjson.dumps(patch, option=orjson.OPT_NON_STR_KEYS)) < PATCH_SHARE * whole:
                return {'from': base, **patch}
    except (TypeError, ValueError):
        pass
    return None


def _bases(held, here, key):
    """The fps the replies the browser holds gave the record at this place (path `here`, index or key `key`), newest first."""
    found = []
    for _, (_, _, orders) in held:
        at = next((place for place in (here, _other_place(here)) if place and place in orders), None)
        if at is None:
            continue
        fps = orders[at][0]
        if isinstance(fps, list):
            base = fps[key] if isinstance(key, int) and 0 <= key < len(fps) else None
        else:
            base = fps.get(key) if isinstance(fps, dict) else None
        if base and base not in found:
            found.append(base)
    return found


def _remember(request, kept, arrays=None, orders=None):
    """A new reply number for this client, holding `kept` ({list name: fingerprints}), `arrays` ({array name: the fingerprint of a
    record of this reply that has it}) and `orders` ({path of a list as sent: (its fingerprints, its parameter origins)})."""
    generation = next(_counter)
    with _lock:
        generations = _clients.setdefault(request.client, OrderedDict())
        _clients.move_to_end(request.client)
        generations[generation] = (kept, arrays or {}, orders or {})
        while len(generations) > KEEP_REPLIES:
            generations.popitem(last=False)
        while len(_clients) > KEEP_CLIENTS:
            _clients.popitem(last=False)
    return generation


def lists_of_body(plain, arrays=None):
    """The 'lists' of the delta section for a saved reply body (shared transport JSON bytes), as `apply` names the records of the same
    reply: [{'path', 'fps'}]; None when the body is not a workspace in the shared transport. The body is read back and its shared records
    put back in place first (as the browser does), so each record is fingerprinted as it was before sending, and the next edit's reply,
    fingerprinted from memory, gives an unchanged record the same name (orjson writes a value read back from its own JSON byte for byte).
    With a dict `arrays`, the names of its solids' vertex and triangle lists go in it ({hex name: the record's fp}; register), so the
    first edit after opening takes a moved solid's triangles from the opened reply too."""
    if orjson is None:
        return None
    try:
        value = orjson.loads(plain)
    except (TypeError, ValueError):
        return None
    if not isinstance(value, dict) or value.get('mt_transport') != 'shared-workspace-v1' or 'delta' in value:
        return None
    root, refs = value.get('value'), value.get('refs')
    if not isinstance(root, dict) or not isinstance(refs, list):
        return None
    try:
        for destination, source in refs:           # the browser's hydrateWorkspace, in Python
            item = root
            for key in source:
                item = item[key]
            parent = root
            for key in destination[:-1]:
                parent = parent[key]
            parent[destination[-1]] = item
    except (KeyError, IndexError, TypeError, ValueError):
        return None
    _, section = apply(root, Request('', 0), remember=False, keep=False, arrays_out=arrays)
    return section['lists'] if section else None


def warm(plain):
    """Keep what the records of a saved reply body were (fingerprint's store, _VERTICES), read in the background after it is sent
    (register), so the first edit after opening a saved model sends its moved solids as moved and its changed records as patches too.
    About half a second for a bicycle; an edit that comes before it is done sends those records whole, as before."""
    def read():
        try:
            lists_of_body(plain, {})
        except Exception:                 # only an optimisation: the next edit sends more
            pass
    thread = threading.Thread(target=read, name='studio-delta-warm', daemon=True)
    thread.start()
    return thread


def register(request, lists, arrays=None):
    """The delta section for a reply sent whole whose records `lists` names (see lists_of_body), under a new number for this client."""
    kept = {}
    for entry in lists:
        path = entry['path'][1:] if entry['path'][:1] == ['workspace'] else entry['path']
        fps = entry['fps'].values() if isinstance(entry['fps'], dict) else entry['fps']
        kept['.'.join(map(str, path))] = {fp for fp in fps if fp}
    orders = {_path_key(entry['path']): (entry['fps'], entry.get('extra')) for entry in lists}
    held_arrays = {}                      # saved as {hex name: fp} (lists_of_body's `arrays`)
    for name, fp in (arrays or {}).items():
        try:
            held_arrays[bytes.fromhex(name)] = fp
        except (TypeError, ValueError):
            pass
    return {'gen': _remember(request, kept, held_arrays, orders), 'lists': lists}


def attach(plain, section):
    """The saved reply body with the delta section added, or None when it is not a body this can be added to."""
    if not plain.startswith(b'{"mt_transport"') or not plain.endswith(b'}'):
        return None
    return plain[:-1] + b',"delta":' + orjson.dumps(section) + b'}'
