"""Bounded, process-local reuse of successful pure MT calls.

Keys contain typed inputs, lexical call identity and transitive MT definitions.
Only Studio requests opt in. Nothing is persisted and MT remains authoritative.
"""
from collections import OrderedDict,Counter
from contextlib import contextmanager
from contextvars import ContextVar
import hashlib,json,pickle,threading

_enabled=ContextVar('mt_call_reuse',default=False)
_store=OrderedDict();_lock=threading.RLock();_bytes=0
MAX_BYTES=64*1024*1024
MAX_ENTRY=2*1024*1024
MAX_ENTRIES=16384
VERSION='pure-mt-call-v2'
# Native mesh/B-rep payloads are read-only. Keys carry their content digest
# instead of the arrays themselves, hashed once per object and evaluation.
PAYLOAD=frozenset({'vertices','triangles','native_brep'})


@contextmanager
def reuse_calls(enabled=True):
    token=_enabled.set(enabled)
    try:yield
    finally:_enabled.reset(token)


def clear():
    global _bytes
    with _lock:_store.clear();_bytes=0


def cache_info():
    with _lock:return {'entries':len(_store),'bytes':_bytes,'max_bytes':MAX_BYTES,'max_entries':MAX_ENTRIES}


def typed(value,digest=None):
    from mt_compute import Datum
    if isinstance(value,Datum):return [value.type,typed(value.value,digest)]
    if isinstance(value,dict):
        return {k:digest(v) if digest is not None and k in PAYLOAD and isinstance(v,(list,str)) else typed(v,digest) for k,v in value.items()}
    if isinstance(value,list):return [typed(v,digest) for v in value]
    return value


def nodes(value):
    if isinstance(value,dict):
        yield value
        for child in value.values():yield from nodes(child)
    elif isinstance(value,list):
        for child in value:yield from nodes(child)


class CallReuse:
    def __init__(self,catalog):
        self.enabled=_enabled.get();self.catalog=catalog;self.fingerprints={};self.payloads={}
        self.classes={m.get('qualified_class'):m for m in catalog['methods'] if m.get('qualified_class')
                      and not m.get('specialized_class') and (m.get('selectable') or m.get('type_parameters'))}
        self.stats={'executed_calls':0,'reused_calls':0,'replayed_trace_calls':0,'executed_operations':Counter()}

    def fingerprint(self,definition,seen=frozenset()):
        from mt_types import split_type
        name=definition.get('specialized_class') or definition.get('qualified_class') or definition['id']
        if name in self.fingerprints:return self.fingerprints[name]
        own=json.dumps(definition,sort_keys=True,separators=(',',':'))
        if name in seen:return hashlib.sha256(own.encode()).hexdigest()
        classes=self.classes
        dependencies=set()
        for node in nodes(definition):
            if node.get('class'):dependencies.add(split_type(node['class'])[0])
            if node.get('kind')=='ref':dependencies.add('.'.join(node['path']))
        # Static method selections in bindings/configuration are ordinary MT refs.
        hashes=[self.fingerprint(classes[child],seen|{name}) for child in sorted(dependencies) if child in classes]
        digest=hashlib.sha256((own+'|'+ '|'.join(hashes)).encode()).hexdigest()
        self.fingerprints[name]=digest;return digest

    def payload_digest(self,value):
        entry=self.payloads.get(id(value))
        if entry is None or entry[0] is not value:
            data=value.encode() if isinstance(value,str) else json.dumps(value,separators=(',',':')).encode()
            entry=(value,'sha256:'+hashlib.sha256(data).hexdigest());self.payloads[id(value)]=entry
        return entry[1]

    def key(self,definition,inputs,path,declared_at):
        if not self.enabled:return None
        # Gathering large solid lists is cheaper than hashing/copying their mesh
        # payloads. Reuse their individual producing calls instead.
        signature=definition.get('method_signature',{})
        # All-piece native Booleans are expensive producers, not list-gathering
        # wrappers. Let the existing entry-size bound decide whether to reuse
        # their checked results (usually one to four frame pieces).
        native_parts=definition.get('operation') in {'booleanIntersectionParts','booleanDifferenceParts'}
        if not native_parts and any(p['type'].startswith('List<') and p['type'].replace('List<','').replace('>','')=='Solid'
               for direction in ['value_inputs','geometry_inputs','outputs'] for p in signature.get(direction,[])):
            return None
        # A caller-selected Method is also a source dependency, including a
        # bound method's context. Its typed value remains part of the input key.
        classes=self.classes
        dynamic=[]
        typed_inputs=typed(inputs,self.payload_digest)
        for node in nodes(typed_inputs):
            candidate=node.get('method')
            if isinstance(candidate,str) and candidate.split('<',1)[0] in classes:dynamic.append(self.fingerprint(classes[candidate.split('<',1)[0]]))
        def methods(value):
            from mt_compute import Datum
            if isinstance(value,Datum):
                if value.type.startswith('Method<'):
                    candidate=value.value if isinstance(value.value,str) else value.value.get('method')
                    if isinstance(candidate,str) and candidate.split('<',1)[0] in classes:dynamic.append(self.fingerprint(classes[candidate.split('<',1)[0]]))
                methods(value.value)
            elif isinstance(value,dict):
                for name,child in value.items():
                    if name not in PAYLOAD:methods(child)
            elif isinstance(value,list):
                for child in value:methods(child)
        methods(inputs)
        identity=[VERSION,self.catalog['source_root'],path,declared_at,self.fingerprint(definition),sorted(dynamic),typed_inputs]
        return hashlib.sha256(json.dumps(identity,sort_keys=True,separators=(',',':')).encode()).digest()

    def get(self,key):
        if key is None:return None
        with _lock:
            data=_store.get(key)
            if data is not None:_store.move_to_end(key)
        return pickle.loads(data) if data is not None else None

    def put(self,key,value):
        global _bytes
        if key is None:return
        data=pickle.dumps(value,protocol=pickle.HIGHEST_PROTOCOL)
        if len(data)>MAX_ENTRY:return
        with _lock:
            if key in _store:_bytes-=len(_store.pop(key))
            _store[key]=data;_bytes+=len(data)
            while _bytes>MAX_BYTES or len(_store)>MAX_ENTRIES:
                _,removed=_store.popitem(last=False);_bytes-=len(removed)
