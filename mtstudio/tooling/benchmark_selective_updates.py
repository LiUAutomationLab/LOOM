"""Reproducible local B3 timings; no MT source or saved model is changed."""
from mtstudio.paths import REPO_ROOT
from pathlib import Path
import copy,json,time,ctypes
from mtstudio.studio.studio_source_editing import authored_workspace
from mtstudio.studio.studio_configuration import edit_configuration,parameter_default_span
from mtstudio.language.mt_call_cache import clear,reuse_calls,cache_info


def working_set():
    class Memory(ctypes.Structure):
        _fields_=[('size',ctypes.c_ulong),('faults',ctypes.c_ulong),
            *[(name,ctypes.c_size_t) for name in ['peak','working','pagedPeak','paged','nonpagedPeak','nonpaged','pagefile','peakPagefile']]]
    try:
        value=Memory();value.size=ctypes.sizeof(value)
        process=ctypes.windll.kernel32.GetCurrentProcess
        process.restype=ctypes.c_void_p
        query=ctypes.windll.psapi.GetProcessMemoryInfo
        query.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_ulong]
        if query(process(),ctypes.byref(value),value.size):return {'working_set_mb':value.working/1e6,'peak_working_set_mb':value.peak/1e6}
    except (AttributeError,OSError):pass
    return {}


def measure(root):
    path='User Library/B3SlopedRoof/B3SlopedRoof.mt';base=(root/path).read_text(encoding='utf8');rows=[]
    for count,runs in [(2,3),(5,8),(8,12)]:
        source=base
        for name,value in [('trussCount',count),('runCount',runs)]:
            _,start,end=parameter_default_span(source,name);source=source[:start]+'default '+str(value)+source[end:]
        clear()
        with reuse_calls():
            before=authored_workspace(root,path,source)
            start=time.perf_counter()
            changed=edit_configuration(root,{'source_path':path,'source':source,'parameter':'jointRadius','expression':'.046 m'})
            cached=time.perf_counter()-start
        # Both timed changes introduce a new radius. Comparing a cold native
        # radius to an already meshed one would incorrectly favor the latter.
        start=time.perf_counter()
        fresh=edit_configuration(root,{'source_path':path,'source':source,'parameter':'jointRadius','expression':'.048 m'})
        full_seconds=time.perf_counter()-start
        full=authored_workspace(root,path,changed['source'])
        wire=changed['wireframe']
        rows.append({'truss_count':count,'runs':runs,'actual_solids':len(wire['meshes']),
            'triangles':sum(len(m['triangles']) for m in wire['meshes']),
            'reuse_new_radius_seconds':cached,'full_other_new_radius_seconds':full_seconds,
            'exact_full_match':wire==full['wireframe'],'cache':cache_info(),
            'stats':changed['evaluation_stats'],**working_set()})
        print(json.dumps(rows[-1]),flush=True)
        del before,changed,fresh,full
    return rows


if __name__=='__main__':
    from tests.removed_models import library_with_removed_models
    result=measure(library_with_removed_models())   # the sloped roof is kept with the tests' models
    Path('output/selective-b3-scaling.json').write_text(json.dumps(result,indent=2),encoding='utf8')
