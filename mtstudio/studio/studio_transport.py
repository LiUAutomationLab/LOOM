"""Sharing of derived workspace data, and leaving out what the Studio window never reads, on the local Studio connection.

This is a transport projection, not an alternative model or evaluation cache. Repeated records are sent once and referenced (lossless).
The library catalog in a reply is trimmed: the method bodies (`mt_body`, `component_body`) are 75% of its 7 MB, the window never reads them
(tests/test_transport_lean.py fails if the UI source ever mentions them), and the server compiles its own catalog, never taking one back.
Ordinary API clients, which do not send the Studio's transport header, retain the unmodified JSON contract.
"""

# Fields of a catalog method that only the server uses. Do not add one the UI reads (the test scans ui/src for these names).
UI_OMITTED_METHOD_FIELDS=frozenset({'mt_body','component_body'})


def lean_catalog(catalog):
    """The catalog without the fields the window never reads. Records shared between 'templates' and 'methods' stay shared (one trimmed
    copy each), a method with nothing to drop is the very same object, and the original is not changed."""
    if not isinstance(catalog,dict):return catalog
    from mtstudio.studio.studio_delta import stable
    def method(item):
        if not isinstance(item,dict) or UI_OMITTED_METHOD_FIELDS.isdisjoint(item):return stable(item)
        return _kept_copy(item,lambda:{key:field for key,field in item.items() if key not in UI_OMITTED_METHOD_FIELDS})
    def template(item):
        if not (isinstance(item,dict) and isinstance(item.get('methods'),list)):return item
        return _kept_copy(item,lambda:{**item,'methods':[method(child) for child in item['methods']]})
    result=dict(catalog)
    if isinstance(catalog.get('methods'),list):result['methods']=[method(item) for item in catalog['methods']]
    if isinstance(catalog.get('templates'),list):result['templates']=[template(item) for item in catalog['templates']]
    result['omitted_fields']=sorted(UI_OMITTED_METHOD_FIELDS)      # so a reader of the reply can tell
    return result


# A catalog record is never changed once its catalog is compiled, and compile_catalog hands the same records to every compile while their file
# is unchanged (mt_call_cache.own_fingerprint relies on this too). So the trimmed copy of a record is made once and is the same object in
# every reply, and studio_delta names it once (stable) instead of writing 1,900 unchanged catalog records to JSON on every edit to name them.
_TRIMMED={}             # id(catalog record) -> (that record, its trimmed copy); the record is held so its id is not reused
TRIMMED_KEPT=20000


def _kept_copy(item,make):
    from mtstudio.studio.studio_delta import stable
    kept=_TRIMMED.get(id(item))
    if kept is not None and kept[0] is item:return kept[1]
    copy=stable(make())
    if len(_TRIMMED)>=TRIMMED_KEPT:
        for old in list(_TRIMMED)[:TRIMMED_KEPT//4]:_TRIMMED.pop(old,None)
    _TRIMMED[id(item)]=(item,copy)
    return copy


def _lean(workspace):
    return {**workspace,'catalog':lean_catalog(workspace['catalog'])} if isinstance(workspace.get('catalog'),dict) else workspace


def shared_workspace(value,delta=None):
    """The transport form of a reply. With 'delta' (a studio_delta.Request) the records the browser already holds are left out (see studio_delta)."""
    if not isinstance(value,dict):return value
    if isinstance(value.get('workspace'),dict):
        value={**value,'workspace':normalize_workspace(_lean(value['workspace']))}
    else:value=normalize_workspace(_lean(value))
    # An /evaluate reply has a wireframe and no geometry: it was sent as plain JSON, and still is, unless the browser names the replies it holds
    # (X-MT-Delta; only the calls in model.js WITH_DELTA do), so the solids it holds are left out of it as they are of the /edit reply.
    if not ('wireframe' in value and ('geometry' in value or delta is not None) or 'workspace' in value):return value
    value=place_instances(value)
    section,substitutes=None,{}
    if delta is not None:
        from mtstudio.studio import studio_delta
        value,section=studio_delta.apply(value,delta,substitutes=substitutes)
    encoded,refs=share(value,substitutes=substitutes)
    result={'mt_transport':'shared-workspace-v1','value':encoded,'refs':refs}
    if section is not None:result['delta']=section
    return result


def share(value,path=(),substitutes=None):
    """(value with repeated records replaced by None, [[where, first seen at], ...]) for a subtree placed at 'path'.
    `substitutes` ({id of an object: what to send in its place}, studio_delta.apply) puts the delta's copy of an object, with the records
    the browser holds left out, wherever else the object is held: it is then sent once and every place reads the one copy the browser
    restores. Only an object that is shared (more than three items) is replaced, so no copy is ever sent apart from the one restored."""
    seen={};refs=[]
    substitutes=substitutes or {}
    substitute=substitutes.get
    seen_get=seen.get;scalars=_SCALAR_TYPES.issuperset;kinds=(dict,list)

    # Where an item sits is kept as a linked cell (parent cell, key) and only turned into a list for the few records that turn out to
    # be shared: copying a path list for every one of the hundreds of thousands of children cost more than the rest of the walk.
    def encode(item,here):
        # Tiny values cost less than a reference path. Track larger records,
        # traces, native meshes and their already shared arrays by identity.
        if len(item)>3:
            if substitutes:item=substitute(id(item),item)
            previous=seen_get(id(item))
            if previous is not None:
                refs.append([_path_list(here),_path_list(previous)]);return None
            seen[id(item)]=here
        if isinstance(item,list):
            # A list of plain numbers or strings (a mesh's vertices and triangles, millions of them in a large
            # model) holds nothing to share: keep it as it is instead of visiting every element.
            if scalars(map(type,item)):return item
            return [encode(child,(here,index)) if isinstance(child,kinds) else child for index,child in enumerate(item)]
        return {key:encode(child,(here,key)) if isinstance(child,kinds) else child for key,child in item.items()}

    root=()
    for key in path:root=(root,key)
    return (encode(value,root) if isinstance(value,kinds) else value),refs


def _path_list(here):
    """The keys from the root down to a linked cell (see share)."""
    keys=[]
    while here:
        here,key=here
        keys.append(key)
    keys.reverse()
    return keys


_SCALAR_TYPES=frozenset({int,float,str,bool,type(None)})


def normalize_workspace(value):
    geometry=value.get('geometry');wire=value.get('wireframe')
    if isinstance(geometry,dict) and wire is not None and geometry.get('wireframe')==wire:
        return {**value,'geometry':{**geometry,'wireframe':wire}}
    return value


# ---- instances (docs/benchmarks/ASSEMBLY_BUNDLES_2026-11-26.md): a shown solid that is a moved copy of another (geometry_kernel PLACEMENT) is sent
# as the unmoved mesh's vertices, the same list object for every copy (so `share` sends it once and studio_delta names it once), and
# 'instance': {'mesh': its name, 'm': the 3 x 4 matrix rows}. The browser puts the vertices through the matrix (workspaceTransport.js
# placeInstances); the matrix is the truth. Only the Studio's transport does this: the workspace itself, and every other client, keep world vertices.
INSTANCE_CHECK=3e-6      # metres a checked vertex may differ from the solid's own (both are rounded to a micrometre)


def place_instances(value):
    lists,wires={},{}
    def swapped(holder):
        wire=holder.get('wireframe') if isinstance(holder,dict) else None
        if not (isinstance(wire,dict) and isinstance(wire.get('meshes'),list)):return holder
        meshes=wire['meshes']
        if id(meshes) not in lists:lists[id(meshes)]=_instanced(meshes)
        if lists[id(meshes)] is meshes:return holder
        if id(wire) not in wires:wires[id(wire)]={**wire,'meshes':lists[id(meshes)]}    # the wireframe at both its places stays one object
        return {**holder,'wireframe':wires[id(wire)]}
    if not isinstance(value,dict):return value
    if isinstance(value.get('workspace'),dict):
        workspace=value['workspace']
        out=swapped(workspace)
        if isinstance(out.get('geometry'),dict):out={**out,'geometry':swapped(out['geometry'])}
        return {**value,'workspace':out} if out is not workspace else value
    out=swapped(value)
    if isinstance(out.get('geometry'),dict):out={**out,'geometry':swapped(out['geometry'])}
    return out


_INSTANCED={}            # id(shown mesh row) -> (that row, its instance form or the row itself); the row is held so its id is not reused
INSTANCED_KEPT=2048       # about two replies of a large model: a row holds its world vertex list, so a longer memory keeps old meshes alive


def _instanced(meshes):
    """The mesh list with each moved copy in its instance form, or the very same list when none is."""
    out=[_instance_row(row) for row in meshes]
    return out if any(a is not b for a,b in zip(out,meshes)) else meshes


def _instance_row(row):
    if not isinstance(row,dict) or not isinstance(row.get('placement'),dict) or type(row.get('vertices')) is not list:return row
    kept=_INSTANCED.get(id(row))
    if kept is not None and kept[0] is row:return kept[1]
    made=_make_instance(row)
    if len(_INSTANCED)>=INSTANCED_KEPT:
        for old in list(_INSTANCED)[:INSTANCED_KEPT//4]:_INSTANCED.pop(old,None)
    _INSTANCED[id(row)]=(row,made)
    return made


def _make_instance(row):
    from mtstudio.kernel.geometry_kernel import local_mesh
    from mtstudio.language.point_line_evaluator import _rounded
    placement=row['placement'];name=placement.get('mesh');m=placement.get('m')
    vertices=row['vertices']
    if not isinstance(m,list) or len(m)!=12 or not vertices:return row
    local=local_mesh(name)
    if local is None:local=_derived_local(name,vertices,m)     # a solid read back whole (held results, the solid store): no base in memory
    if local is None or len(local)!=len(vertices):return row
    # the matrix must give this solid's vertices: checked on three of them (first, middle, last) against the vertices it already has
    for index in {0,len(local)//2,len(local)-1}:
        x,y,z=local[index]
        for axis in range(3):
            if abs(m[4*axis]*x+m[4*axis+1]*y+m[4*axis+2]*z+m[4*axis+3]-vertices[index][axis])>INSTANCE_CHECK:return row
    out={key:item for key,item in row.items() if key not in ('vertices','placement')}
    out['vertices']=_rounded(local)
    out['instance']={'mesh':placement['mesh'],'m':[round(value,12) for value in m]}
    return out


_DERIVED={}              # mesh name -> its vertices worked out from the first copy seen (the rigid matrix undone), rounded to a micrometre
DERIVED_KEPT=4096


def _derived_local(name,vertices,m):
    """The unmoved mesh a copy names, from that copy's own vertices: R^T (v - t) for the rigid matrix [R | t]. Made once per name, so every copy
    sends the same list; each copy is still checked against its own vertices (_make_instance)."""
    if not isinstance(name,str):return None
    kept=_DERIVED.get(name)
    if kept is not None:return kept
    import numpy
    matrix=numpy.array(m,dtype=float).reshape(3,4)
    rotation,shift=matrix[:,:3],matrix[:,3]
    if not numpy.allclose(rotation@rotation.T,numpy.eye(3),atol=1e-9):return None
    local=numpy.round((numpy.asarray(vertices,dtype=float)-shift)@rotation,6).tolist()
    if len(_DERIVED)>=DERIVED_KEPT:_DERIVED.pop(next(iter(_DERIVED)))
    _DERIVED[name]=local
    return local
