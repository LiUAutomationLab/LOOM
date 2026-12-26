"""Bounded, process-local reuse of successful pure MT calls.

Keys contain typed inputs, lexical call identity and transitive MT definitions.
Only Studio requests opt in. Nothing is persisted and MT remains authoritative.
"""
from collections import OrderedDict,Counter
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib,io,json,os,pickle,threading
from mtstudio.language import held_results

_enabled=ContextVar('mt_call_reuse',default=False)
_store=OrderedDict();_lock=threading.RLock();_bytes=0;_generation=0
MAX_BYTES=128*1024*1024
MAX_ENTRIES=12000   # a bicycle makes about 10000 calls in one evaluation: with fewer slots every pass pushed out what the last one saved, and going back to a value just tried rebuilt everything
MAX_ENTRY=8*1024*1024   # a bicycle wheel's call is 3.6 MB (its spokes' moved meshes): with 2 MB both wheels were made again on every edit
GUARD=os.environ.get('MT_GUARD_SHARED')=='1'   # tests: the shared trace rows are read-only (kernel.solid_copy.read_only)
VERSION='pure-mt-call-v4'   # v2: meshes without a build spec are keyed by mesh_mark; v3: a sketch's plane says how far it is defined; v4: written by orjson, non-finite numbers tagged


@contextmanager
def reuse_calls(enabled=True):
    token=_enabled.set(enabled)
    try:yield
    finally:_enabled.reset(token)


# A model opened from its held results answers with one call, the whole model (make_output), and none of the calls inside it come into
# this process's reuse: the first edit then ran every one of them (Table 50 of 50, a bicycle about 30 s; speed audit SPD-001). The warm-up
# after an open (studio/call_warmup) builds the model again inside inner_calls_only(): the root call is not answered from what is kept
# (nor kept again: it is there already), so the calls inside it run and are kept, each answered from the held results where it can be.
_inner_only=ContextVar('mt_call_inner_only',default=False)
ROOT_PATH='make_output'


@contextmanager
def inner_calls_only():
    token=_inner_only.set(True)
    try:yield
    finally:_inner_only.reset(token)


# Graphics-only (lightweight) components (audit AS-030, 2026-12-08). A component the file marks `lightweight` is not built again while
# something else is edited or driven: its top-level call (`make_output.<name>`) answers with the results it gave the last time it was
# built, without hashing its inputs or running it, even when its inputs changed (it is then out of date, as a SolidWorks lightweight
# part is, until it is resolved: unmarked, it builds again). Editing the component's own lines (its class or bindings: the `mark` the file
# gives for it) builds it again: only components not being edited stay as they were. Its mates still run, so it still moves with them.
# PF-057 round 4 (2026-12-09): what they gave is also held in the file's project (held_results.read_kept / write_kept, `.mt-held/kept`), so
# after a restart the frozen features (and graphics-only parts) answer from disk instead of building with what changed meanwhile. That copy
# is filed under the frozen part of the model: the file, the call's path and the marks (own lines) of every module kept in this file, so a
# change to any frozen line builds them again (in memory only the module's own lines count, as before).
_light=ContextVar('mt_lightweight',default=None)
_last_light=OrderedDict()      # (file, instance path, own lines, class text) -> (results, trace, the call's key) of its last real build
_stale=ContextVar('mt_lightweight_stale',default=None)
MAX_LIGHT=256
ROOT_CALL='make_output.'


@contextmanager
def lightweight(file,names):
    """Builds inside use the kept results for these top-level modules of `file` (see above). names: {module: mark} (the text of its own
    lines), or a list of names (no mark). Gives the list of those shown out of date: what they read has changed since (filled by light_is_old)."""
    marks=dict(names) if isinstance(names,dict) else {name:'' for name in names or ()}
    token=_light.set((str(file),marks) if marks else None);stale=[];noting=_stale.set(stale)
    try:yield stale
    finally:_light.reset(token);_stale.reset(noting)


def _light_name(path):
    scope=_light.get()
    if scope is None or not isinstance(path,str) or not path.startswith(ROOT_CALL):return None,None
    name=path[len(ROOT_CALL):]
    return (scope,name) if name in scope[1] else (None,None)


LIGHT_HELD='kept-v2'     # v2: with the call's key, so a part shown out of date is known after a restart too
_light_held=OrderedDict()      # held keys this process has written (or read): each is written once


def light_held_key(scope,path,version=''):
    """The key of a kept call's copy in the project: the file, the call's path and the marks of every module kept in that file (the
    frozen part of the model). Never the absolute path of the library, so a copied project finds it."""
    return hashlib.sha256(key_bytes([LIGHT_HELD,scope[0],path,sorted(scope[1].items()),version])).digest()


def _hold_light(scope,path,kept,version=''):
    """Write a kept call to the project once per held key (pickled now: it is done once per file and frozen part, not per build)."""
    if not held_results.active():return
    key=light_held_key(scope,path,version)
    with _lock:
        if key in _light_held:return
        _light_held[key]=True
        while len(_light_held)>4*MAX_LIGHT:_light_held.popitem(last=False)
    data=_pickled((kept[0],list(kept[1]),kept[2]),held_results.MAX_ENTRY)
    if data is not None:held_results.write_kept(key,data)


def _read_light(scope,path,version=''):
    """(results, trace, key) of a kept call held in the project, or None."""
    if not held_results.active():return None
    key=light_held_key(scope,path,version)
    data=held_results.read_kept(key)
    if data is None:return None
    try:
        results,trace,call_key=pickle.loads(data)
    except Exception:          # from another version: only a cache
        return None
    with _lock:_light_held[key]=True
    return results,tuple(trace),call_key


def light_hit(path,version=''):
    """(results, trace) for a lightweight module's call, a private copy of what it gave last; None when it is not lightweight or has not been built.
    `version`: the text of its class and of the classes under it, so an edit of the part's own file opens it (gap audit AS-149).
    Not in this process (a restart): the copy held in the project for the same frozen part of the model, if there is one."""
    scope,name=_light_name(path)
    if scope is None:return None
    memory_key=(scope[0],path,scope[1][name],version)
    with _lock:kept=_last_light.get(memory_key)
    if kept is None:
        kept=_read_light(scope,path,version)
        if kept is None:return None
        with _lock:
            _last_light[memory_key]=kept
            while len(_last_light)>MAX_LIGHT:_last_light.popitem(last=False)
    else:
        _hold_light(scope,path,kept,version)      # another frozen line changed since it was held: held again under the new frozen part
    return private_copy(kept[0]),kept[1]


def is_light(path):
    return _light_name(path)[0] is not None


def light_is_old(path,key,version=''):
    """Note a part shown as last built while what it reads has changed since (its call has another key now). key None: not known, not noted."""
    scope,name=_light_name(path)
    held=getattr(key,'held',None);noted=_stale.get()
    if scope is None or held is None or noted is None:return
    with _lock:kept=_last_light.get((scope[0],path,scope[1][name],version))
    if kept is not None and kept[2] is not None and kept[2]!=held and name not in noted:noted.append(name)


def remember_light(path,results,trace,key=None,version=''):
    """Keep what a lightweight module's call gave (its first build after it was marked, or a build while it was not kept yet)."""
    scope,name=_light_name(path)
    if scope is None:return
    memory_key=(scope[0],path,scope[1][name],version)
    kept=(private_copy(results),tuple(trace),getattr(key,'held',None))
    with _lock:
        _last_light[memory_key]=kept
        _last_light.move_to_end(memory_key)
        while len(_last_light)>MAX_LIGHT:_last_light.popitem(last=False)
    _hold_light(scope,path,kept,version)


def clear():
    global _bytes,_generation,_unpacked_bytes
    with _lock:_store.clear();_unpacked.clear();_too_big.clear();_held_big.clear();_last_light.clear();_light_held.clear();_bytes=0;_unpacked_bytes=0;_generation+=1


def generation():
    """Changes whenever the cache is emptied: what was built before it is no longer kept."""
    return _generation


def cache_info():
    with _lock:return {'entries':len(_store),'bytes':_bytes,'max_bytes':MAX_BYTES,'max_entries':MAX_ENTRIES}


MESH_ARRAYS=frozenset({'vertices','triangles'})
_NUMBERS=(float,int)


def mesh_mark(array):
    """A solid's mesh list as ['mesh', length, hash] in a key, or None when it is not a list of numbers or of number triples. A solid with no build
    spec (a cylinder, a sphere: its fields say what it is, its mesh is made from them) carried its whole mesh into every key that held it: 5.8 MB of
    the 15 MB of JSON a bicycle edit hashed. The store lives only in this process, and hash() of numbers is the same in every run anyway; two
    different meshes with the same 64-bit hash and length (and the same bounds and fields beside them) is not a case to plan for."""
    if type(array) is not list:return None
    try:
        if not array:return ['mesh',0,0]
        first=array[0]
        if type(first) is list:
            if not first or type(first[0]) not in _NUMBERS:return None
            return ['mesh',len(array),hash(tuple(map(tuple,array)))]
        if type(first) not in _NUMBERS:return None
        return ['mesh',len(array),hash(tuple(array))]
    except TypeError:     # something in it is not a number (a list inside a triple, a dict): walked as before
        return None


def typed(value):
    from mtstudio.language.mt_compute import Datum
    if isinstance(value,Datum):return [value.type,typed(value.value)]
    if isinstance(value,dict):
        # A solid's mesh is a function of its build spec (kept in the key) and the display quality (also in the key): hashing
        # a million numbers per call to say the same thing made reuse slower than recomputing.
        if 'build' in value and 'vertices' in value:return {k:typed(v) for k,v in value.items() if k not in MESH_ARRAYS}
        if 'vertices' in value:return {k:(mesh_mark(v) or typed(v)) if k in MESH_ARRAYS else typed(v) for k,v in value.items()}
        return {k:typed(v) for k,v in value.items()}
    if isinstance(value,list):return [typed(v) for v in value]
    if type(value) is float and value-value!=0.0:return non_finite(value)
    return value


def non_finite(number):
    """NaN and the infinities in a key: orjson writes them as null, which would make them the same key as a missing value."""
    return ['non-finite',repr(number)]


try:
    import orjson as _orjson
except ImportError:
    _orjson=None


class CallKey(bytes):
    """A call key (the bytes the memory store files a call under) that also carries `held`: the key the project's copy uses."""


def key_bytes(identity):
    """The bytes a call key hashes. orjson, sorted keys: json.dumps(sort_keys=True) of a bicycle's 15 MB of call identities was two
    thirds of making the keys. The store lives in this process only, so the bytes only have to be the same for the same identity in
    it; what orjson does not take (an integer beyond 64 bits) goes through json.dumps, under a prefix of its own."""
    if _orjson is not None:
        try:return _orjson.dumps(identity,option=_orjson.OPT_SORT_KEYS|_orjson.OPT_NON_STR_KEYS)
        except (TypeError,ValueError):pass
    return b'json:'+json.dumps(identity,sort_keys=True,separators=(',',':')).encode()


def typed_with_methods(value,classes,found):
    """`typed(value)` and, in the same walk, the names of the selectable classes that Method values and {'method': ...} records in it name
    (appended to `found`, in the order met). Same result as typed() followed by two more walks, with fewer calls: a bicycle key walks about 1M nodes."""
    from mtstudio.language.mt_compute import Datum
    def walk(item):
        kind=type(item)
        if kind is float:return item if item-item==0.0 else non_finite(item)
        if kind is str or kind is int or item is None or kind is bool:return item
        if kind is list:return [walk(child) for child in item]
        if kind is dict:
            if 'build' in item and 'vertices' in item:result={k:walk(v) for k,v in item.items() if k not in MESH_ARRAYS}
            elif 'vertices' in item:result={k:(mesh_mark(v) or walk(v)) if k in MESH_ARRAYS else walk(v) for k,v in item.items()}
            else:result={k:walk(v) for k,v in item.items()}
            candidate=result.get('method')
            if isinstance(candidate,str):
                name=candidate.split('<',1)[0]
                if name in classes:found.append(name)
            return result
        if isinstance(item,Datum):
            if item.type.startswith('Method<'):
                candidate=item.value if isinstance(item.value,str) else item.value.get('method')
                if isinstance(candidate,str):
                    name=candidate.split('<',1)[0]
                    if name in classes:found.append(name)
            return [item.type,walk(item.value)]
        if isinstance(item,dict):return walk(dict(item))
        if isinstance(item,list):return walk(list(item))
        return item
    return walk(value)


def nodes(value):
    if isinstance(value,dict):
        yield value
        for child in value.values():yield from nodes(child)
    elif isinstance(value,list):
        for child in value:yield from nodes(child)


_OWN={}          # id(a catalog method) -> (that method, (the digest of its JSON, the class names it names, sorted)[, its JSON when guarded])
_OWN_LOCK=threading.Lock()
OWN_ENTRIES=8192


class DefinitionChanged(AssertionError):
    pass


def own_fingerprint(definition):
    """(sha256 of the definition's JSON, the names it depends on, sorted): the part of a call key that is the definition itself. A catalog
    method is never changed once its catalog is compiled, and compile_catalog hands the same method records to every compile while their
    file is unchanged, so this is worked out once per record, not on every edit (writing 800 definitions out as JSON was a twentieth of a
    bicycle edit). MT_GUARD_SHARED=1 (the tests) writes the JSON out again on every use and raises DefinitionChanged if a record was changed."""
    kept=_OWN.get(id(definition))
    if kept is not None and kept[0] is definition:
        if GUARD and json.dumps(definition,sort_keys=True,separators=(',',':'))!=kept[2]:
            raise DefinitionChanged('a catalog method was changed after its call keys were made: '+str(definition.get('id')))
        return kept[1]
    from mtstudio.language.mt_types import split_type
    own=json.dumps(definition,sort_keys=True,separators=(',',':'))
    dependencies=set()
    for node in nodes(definition):
        if node.get('class'):dependencies.add(split_type(node['class'])[0])
        if node.get('kind')=='ref':dependencies.add('.'.join(node['path']))
    answer=(hashlib.sha256(own.encode()).hexdigest(),tuple(sorted(dependencies)))
    with _OWN_LOCK:
        if len(_OWN)>=OWN_ENTRIES:
            for stale in list(_OWN)[:OWN_ENTRIES//4]:_OWN.pop(stale,None)
        _OWN[id(definition)]=(definition,answer,own) if GUARD else (definition,answer)
    return answer


class CallReuse:
    def __init__(self,catalog):
        self.enabled=_enabled.get();self.catalog=catalog;self.fingerprints={}
        self.classes={m.get('qualified_class'):m for m in catalog['methods'] if m.get('qualified_class')
                      and not m.get('specialized_class') and (m.get('selectable') or m.get('type_parameters'))}
        self.stats={'executed_calls':0,'reused_calls':0,'replayed_trace_calls':0,'executed_operations':Counter()}

    def fingerprint(self,definition,seen=frozenset()):
        name=definition.get('specialized_class') or definition.get('qualified_class') or definition['id']
        if name in self.fingerprints:return self.fingerprints[name]
        own,dependencies=own_fingerprint(definition)
        if name in seen:return own
        classes=self.classes
        # Static method selections in bindings/configuration are ordinary MT refs.
        hashes=[self.fingerprint(classes[child],seen|{name}) for child in dependencies if child in classes]
        digest=hashlib.sha256((own+'|'+ '|'.join(hashes)).encode()).hexdigest()
        self.fingerprints[name]=digest;return digest

    def key(self,definition,inputs,path,declared_at,always=False):
        if not self.enabled and not always:return None      # always: for a graphics-only part, told out of date by its key
        # A call given a list of solids is not kept: hashing the list costs more than gathering it again from its producing calls,
        # which are kept. A call that makes a list of solids is (a chain pitch's plates, roller and pin): its key is only its inputs,
        # and a hit shares the solids' mesh lists and build specs (private_copy). Leaving those out made a bicycle edit run 112 chain
        # pitch bodies again (three quarters of its MT expressions) to gather 3,000 kept calls into the same parts.
        signature=definition.get('method_signature',{})
        def solid_list(p):return p['type'].startswith('List<') and p['type'].replace('List<','').replace('>','')=='Solid'
        def filled(name):   # an optional list of solids (the targets a new body merges into) that was not given costs nothing to hash and must not turn reuse off for every primitive
            value=inputs.get(name);value=getattr(value,'value',value)
            return bool(value)
        if any(solid_list(p) and filled(p['name'])
               for direction in ['value_inputs','geometry_inputs'] for p in signature.get(direction,[])):
            return None
        # A caller-selected Method is also a source dependency, including a
        # bound method's context. Its typed value remains part of the input key.
        classes=self.classes
        dynamic=[]
        typed_inputs=typed_with_methods(inputs,classes,dynamic)    # one walk: the typed copy and the Method values in it (three separate walks were a third of the key's cost)
        dynamic=[self.fingerprint(classes[name]) for name in dynamic]
        from mtstudio.kernel.geometry_kernel import MESH_QUALITY   # a different display quality is a different mesh
        identity=[VERSION,MESH_QUALITY.get(),path,declared_at,self.fingerprint(definition),sorted(dynamic),typed_inputs]
        body=key_bytes(identity)
        # The key in memory names the library (two libraries in one process are apart) and is the same whether or not a project is
        # held, so every route that builds a file (open, edit, analysis) finds the others' calls. The project's own copy
        # (held_results) is filed under a key without the library's absolute path, so a project copied to another machine finds it.
        key=CallKey(hashlib.sha256(str(self.catalog['source_root']).encode()+b'|'+body).digest())
        key.held=hashlib.sha256(b'held|'+body).digest()
        key.root=path==ROOT_PATH
        return key

    def get(self,key):
        """(results, trace) of a kept call. An entry is unpickled once, when it is first hit, and kept unpacked (within MAX_UNPACKED_BYTES):
        later hits get the very same trace rows (a tuple of rows nobody writes into: they are only read, copied by
        point_line_evaluator._light and encoded) and a private copy of the results (private_copy: a caller adds provenance to them).
        A bicycle edit replays 9,300 of its 9,900 trace rows; unpickling them and the results again on every edit was most of get, and
        rows that stay the same objects let the reply's light copies be kept per row (point_line_evaluator._light_rows)."""
        if key is None:return None
        if getattr(key,'root',False) and _inner_only.get():return None      # the warm-up: run what is inside the model (inner_calls_only)
        with _lock:
            data=_store.get(key)
            if data is not None:
                _store.move_to_end(key)
                kept=_unpacked.get(key)
                if kept is not None:_unpacked.move_to_end(key)
        if data is None:
            data=held_results.read(getattr(key,'held',key))       # the project's own copy (a fresh process, another machine)
            if data is None:return None
            with _lock:
                if key not in _store and len(data)<=MAX_ENTRY:_insert(key,data)
            kept=None
        if kept is None:
            value=pickle.loads(data)
            if type(value) is tuple and len(value)==2 and type(value[1]) is list:    # what mt_compute keeps: (results, trace)
                trace=tuple(value[1])
                if GUARD:
                    from mtstudio.kernel.solid_copy import read_only
                    trace=tuple(read_only(row) for row in trace)
                kept=(value[0],trace)
            else:kept=(value,None)
            with _lock:
                if _store.get(key) is data:_remember_unpacked(key,kept,len(data))
        if kept[1] is None:return private_copy(kept[0])
        return private_copy(kept[0]),kept[1]

    def put(self,key,value,site=None,seconds=0.0):
        """Keep a call's (results, trace). `site` (the class and the instance path of the call) names where it was made: a call that was
        too big to keep there is not pickled again (a whole bicycle is 29 MB, and each edit pickled MAX_ENTRY bytes of it to find that out);
        every RETRY_TOO_BIG-th call there is tried again, in case it got smaller. What is kept never changes what a call gives."""
        global _bytes
        if key is None:return
        if getattr(key,'root',False) and _inner_only.get():return       # kept already: the warm-up only fills the calls inside it
        if site is not None:
            with _lock:
                skipped=_too_big.get(site)
                if skipped is not None:
                    if skipped<RETRY_TOO_BIG:
                        _too_big[site]=skipped+1;return
                    del _too_big[site]
        held=held_results.active() and seconds>=held_results.min_seconds()     # a call that took long is also held in the project, which may be larger than memory allows
        if held and site is not None:
            # A call too big for memory that is only held in the project (a whole bicycle, 29 MB): pickling it was a fifth of every edit,
            # for a file nobody reads until the project is opened by a fresh process. Once a site is known to be that big, a snapshot is
            # taken here (_held_bytes: nearly free) and pickled and held a moment later by held_results.write_later, the newest value per
            # site (a slider drag holds its last value once). Every RETRY_TOO_BIG-th call there is pickled here again, in case it now fits
            # in memory.
            with _lock:
                skipped=_held_big.get(site)
                if skipped is not None:
                    if skipped<RETRY_TOO_BIG:_held_big[site]=skipped+1
                    else:del _held_big[site]
            if skipped is not None and skipped<RETRY_TOO_BIG:
                held_results.write_later(getattr(key,'held',key),_held_bytes(value,site),seconds,site)
                return
        buffer=_Bounded(held_results.MAX_ENTRY if held else MAX_ENTRY)
        try:pickle.Pickler(buffer,protocol=pickle.HIGHEST_PROTOCOL).dump(value)
        except _TooBig:     # over the limit: not kept, and found out after at most that many bytes
            if site is not None and not held:
                with _lock:
                    _too_big[site]=0
                    while len(_too_big)>MAX_TOO_BIG:_too_big.pop(next(iter(_too_big)))
            return
        data=buffer.getvalue()
        if held:held_results.write(getattr(key,'held',key),data,seconds)
        if len(data)>MAX_ENTRY:       # held in the project, too big for memory
            if site is not None:
                with _lock:
                    _held_big[site]=0
                    while len(_held_big)>MAX_TOO_BIG:_held_big.pop(next(iter(_held_big)))
            return
        with _lock:
            _insert(key,data)


def _insert(key,data):
    """Keep pickled call results in memory (with _lock held)."""
    global _bytes
    if key in _store:_forget(key)
    _store[key]=data;_bytes+=len(data)
    while _bytes>MAX_BYTES or len(_store)>MAX_ENTRIES:
        _forget(next(iter(_store)))


_too_big={}          # (class, instance path) of a call that was too big to keep -> calls there since it was found too big
_held_big={}         # the same, for calls held in the project but too big for memory (their pickling is put off: put)
RETRY_TOO_BIG=16


CHANGED_AFTER_PUT=[]   # MT_GUARD_SHARED=1: sites whose results or trace rows were written into after put (see _held_bytes)


def _pickled(value,limit):
    buffer=_Bounded(limit)
    try:pickle.Pickler(buffer,protocol=pickle.HIGHEST_PROTOCOL).dump(value)
    except _TooBig:return None
    return buffer.getvalue()


def _held_bytes(value,site=None):
    """What held_results.write_later calls, later and on its own thread: the pickled bytes of a call's (results, trace), or None if they
    are over the held limit. The results are copied now (private_copy: their callers add provenance to them; meshes and build specs are
    shared, so it is nearly free); the trace rows are not (copying the bicycle's 9,265 rows cost as much as pickling them): a row is
    finished when its call returns and is only read afterwards, like the kept rows CallReuse.get hands out. MT_GUARD_SHARED=1 (the tests)
    pickles the snapshot now as well, holds those bytes and notes the site in CHANGED_AFTER_PUT if the later pickling differs."""
    results,trace=value if type(value) is tuple and len(value)==2 and type(value[1]) is list else (value,None)
    snapshot=(private_copy(results),list(trace)) if trace is not None else private_copy(results)
    eager=_pickled(snapshot,held_results.MAX_ENTRY) if GUARD else None
    def encode():
        data=_pickled(snapshot,held_results.MAX_ENTRY)
        if GUARD and data!=eager:
            CHANGED_AFTER_PUT.append(site);return eager
        return data
    return encode
MAX_TOO_BIG=4096


class _TooBig(Exception):
    pass


class _Bounded(io.BytesIO):
    """Where put pickles an entry: stops the pickling as soon as it passes the limit (pickle writes in 64 KB frames)."""
    def __init__(self,limit=None):
        super().__init__();self.limit=limit or MAX_ENTRY
    def write(self,data):
        if self.tell()+len(data)>self.limit:raise _TooBig
        return super().write(data)


_PLAIN_ITEMS=frozenset({str,int,float,bool,type(None)})


def private_copy(value,memo=None):
    """A copy of kept results to hand out, as pickle.loads of them would give (shared records stay shared within the copy, so
    provenance added through one reference shows through the other, as before), except that a solid's mesh lists and build spec are
    shared with the kept original (kernel.solid_copy: nobody writes into them). About thirty times faster than unpickling the
    results again, which turned each Datum back into an object through its constructor."""
    from mtstudio.language.mt_compute import Datum
    from mtstudio.kernel.solid_copy import shared_keys
    if memo is None:memo={}
    def copy(item):
        kind=type(item)
        if kind is str or kind is int or kind is float or item is None or kind is bool:return item
        found=memo.get(id(item))
        if found is not None:return found
        if kind is Datum:
            result=memo[id(item)]=Datum(item.type,None)
            result.value=copy(item.value)
        elif kind is dict:
            result=memo[id(item)]={}
            shared=shared_keys(item)
            for name,child in item.items():result[name]=child if name in shared else copy(child)
        elif kind is list:
            if _PLAIN_ITEMS.issuperset(map(type,item)):   # numbers and text (samples, coordinates): copied in one go, not item by item
                result=memo[id(item)]=item[:]
            else:
                result=memo[id(item)]=[]
                result.extend(copy(child) for child in item)
        elif kind is tuple:
            result=memo[id(item)]=tuple(copy(child) for child in item)
        else:
            result=memo[id(item)]=pickle.loads(pickle.dumps(item,protocol=pickle.HIGHEST_PROTOCOL))
        return result
    return copy(value)


# The entries that were hit, unpickled, by key, within their own budget (counted in pickled bytes; the unpacked objects take a few
# times that). Emptied with the store, and an entry that leaves the store takes its unpacked form with it.
_unpacked=OrderedDict();_unpacked_bytes=0
MAX_UNPACKED_BYTES=48*1024*1024


def _remember_unpacked(key,kept,size):
    global _unpacked_bytes
    if key in _unpacked:return
    _unpacked[key]=(*kept,size);_unpacked_bytes+=size
    while _unpacked_bytes>MAX_UNPACKED_BYTES and _unpacked:
        _,(_,_,removed)=_unpacked.popitem(last=False);_unpacked_bytes-=removed


def _forget(key):
    """Drop a kept call (with _lock held)."""
    global _bytes,_unpacked_bytes
    _bytes-=len(_store.pop(key))
    kept=_unpacked.pop(key,None)
    if kept is not None:_unpacked_bytes-=kept[2]
