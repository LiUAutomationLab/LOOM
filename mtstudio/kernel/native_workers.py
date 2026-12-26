"""Interruptible native work for interactive Studio builds.

Each lease belongs to one request. A blocked Open CASCADE call holds the
worker's GIL; the Studio server can still report progress or stop that worker.

Open CASCADE holds the interpreter for as long as a call runs, so one long call made in the server's own process stops every request
(2026-12-15: a mirror step's check on a box of 640 flat faces froze the Studio for minutes, and Stop could not end it). Besides the builds
a person waits for (`interactive`), anything the server does with a heavy body goes to a worker (`serving`): a step that takes one
(geometry_kernel.run_kernel), a solid's facts and mesh, and an exact shape a pick, a check or an export asks for (geometry_kernel._shape_cached).
"""
import atexit
import multiprocessing
import os
import queue
import threading


_slots = queue.LifoQueue()
_workers = []
_enabled = False
_channel = None
_last_stage = None
LIMIT = min(2, os.cpu_count() or 1)
# Pure native features with a substantial geometry build and no file output.
BRANCH_OPERATIONS = frozenset({
    'booleanUnion', 'booleanDifference', 'booleanIntersection', 'filletEdges',
    'filletEdgesVariable', 'chamferEdges', 'threadedRod', 'threadOnFace',
    'shellSolid', 'wrapOnFace', 'blendSurface', 'boundarySurface', 'matchSurface',
    'loftSketches', 'guidedLoft', 'loftSolid', 'sweepProfile', 'sweepSections',
    'thickenSurface', 'offsetSolid', 'extrudeCut', 'extrudeCutThroughAll',
    'linearFeaturePattern', 'circularFeaturePattern', 'pathFeaturePattern',
})


def enable():
    global _enabled
    if not _enabled:
        for _ in range(LIMIT):
            _slots.put(None)
        _enabled = True
        atexit.register(close)


def serving():
    """Is this the Studio server's own process, which must go on answering: heavy work belongs in a worker, in a build or not."""
    return _enabled


# A body with this many faces is heavy: a boolean on it takes a quarter of a second or more. A round trip to a worker is about 3 ms.
HEAVY_FACES = 60
HEAVY_SPEC = 6000       # characters of a build spec whose solid has not been made yet (so its faces are not known)
# Steps that only place, mark or list bodies: nothing long is done with their shape, and an assembly has hundreds of them.
LIGHT_OPERATIONS = frozenset({
    'placeOnPath', 'mateFaces', 'asBuiltJoint', 'placeByMatrix', 'translateSolid', 'placeSolid', 'mateSolid', 'mateSolids', 'rigidJoint',
    'revoluteJoint', 'sliderJoint', 'cylindricalJoint', 'ballJoint', 'planarJoint', 'pinSlotJoint', 'screwJoint', 'originJoint', 'explodeSolid',
    'rotateSolid', 'mirrorSolid', 'groundMove', 'moveCopy', 'constrainSolid', 'mateSet', 'alignSolid', 'layOnFace', 'universalJoint',
    'generalJoint', 'pathMate', 'mateInside', 'jointOrigin', 'originPoint', 'coordinateSystem', 'partLink', 'gearRatio', 'gearPair', 'rackPinion',
    'assignMaterial', 'bodyAppearance', 'faceAppearance', 'setProperty', 'surfaceFinish', 'datumFeature', 'geometricTolerance',
    'assignPlasticRule', 'bodyOfSolid', 'bodyCount', 'portAt', 'portIn', 'explodeTrail',
    'componentPattern', 'componentMirror', 'patternAtPoints', 'rectangularPattern', 'harnessBundles',
})


def _faces(value):
    if isinstance(value, dict):
        return int(value.get('face_count') or 0) if 'build' in value else 0
    if isinstance(value, (list, tuple)):
        return sum(_faces(each) for each in value[:200] if isinstance(each, dict))
    return 0


def heavy(operation, raw):
    """Does this step do geometry on bodies with so many faces that it belongs in a worker?"""
    return operation not in LIGHT_OPERATIONS and sum(_faces(value) for value in raw.values()) >= HEAVY_FACES


def interactive():
    from mtstudio.language.mt_cancel import CURRENT
    return _enabled and CURRENT.get() is not None


def stage(label):
    global _last_stage
    if _channel is not None and label != _last_stage:
        _last_stage = label
        _channel.send(('stage', label))


# The Open CASCADE modules most steps use: a worker started ahead of time (prestart) loads them while it waits, about a second.
WARM_IMPORTS = ('TopoDS', 'TopExp', 'TopAbs', 'gp', 'Geom', 'BRep', 'BRepBuilderAPI', 'BRepPrimAPI', 'BRepAlgoAPI', 'BRepFilletAPI',
                'BRepOffsetAPI', 'BRepCheck', 'BRepGProp', 'BRepBndLib', 'BRepMesh', 'BinTools', 'ShapeUpgrade', 'ShapeFix')


def _serve(channel, warm=False):
    global _channel, _last_stage
    from mtstudio.kernel import geometry_kernel as kernel, pick_memory
    if warm:
        import importlib
        for name in WARM_IMPORTS:
            try:
                importlib.import_module('OCP.' + name)
            except ImportError:
                pass
        from mtstudio.kernel import geometry_mesh      # noqa: F401
        from mtstudio.language import held_results     # noqa: F401
    _channel = channel
    while True:
        try:
            task, args, root, quality, deferred, picks, held, makers, scope = channel.recv()
        except (EOFError, OSError):
            return
        kernel.STEP_ROOT = root
        _last_stage = None
        kernel.MESH_QUALITY.set(quality)
        kernel.DEFER_MESH.set(deferred)
        pick_memory.restore(picks)
        pick_memory.SCOPE.set(scope)
        if makers is not None:     # the MT steps the Studio knows made which build specs (face_provenance), new since the last task
            from mtstudio.kernel import face_provenance
            face_provenance.load(*makers)
        notes = []
        pick_memory.REANCHORED.set(notes)
        try:
            if task == 'difference':       # the preview's removed and added material (mtstudio.kernel.preview_difference)
                from mtstudio.kernel import preview_difference
                fn = preview_difference.compute
            elif task == 'shape':          # an exact shape the server's own process needs, as OCC binary
                fn = lambda key: kernel._shape_to_bytes(kernel._shape_cached(key))
            elif task == 'contact':        # a weld pair's contact search, shapes in and beads out as OCC binary (mtstudio.kernel.weld_prefetch)
                from mtstudio.kernel import weld_prefetch
                fn = weld_prefetch.search_bytes
            else:
                fn = {'mesh': kernel._solid_cached, 'mesh_quiet': kernel._mesh_quiet, 'facts': kernel._solid_facts, 'operation': kernel.run_kernel}[task]
            from mtstudio.language import held_results
            with held_results.holding_folder(held):      # the project the Studio process holds, so the worker reads and writes its tier too
                value = fn(*args)
            channel.send(('result', (value, notes, pick_memory.changes(picks))))
        except Exception as exc:
            channel.send(('error', str(exc)))


def _stop(worker):
    process, channel = worker
    channel.close()
    if process.is_alive():
        process.terminate()
    process.join()
    process.close()


def close():
    while _workers:
        _stop(_workers.pop())


def _spawn(warm=False):
    ctx = multiprocessing.get_context('spawn')
    parent, child = ctx.Pipe()
    process = ctx.Process(target=_serve, args=(child, warm), daemon=True)
    try:
        process.start()
    except OSError:
        parent.close()
        raise
    finally:
        child.close()
    worker = process, parent
    _workers.append(worker)
    return worker


_warming = False


def spare_ready():
    """Are two workers started and idle, so that one can mesh a solid while the other goes on with the build (geometry_kernel._prefetch_mesh)?
    When only one has ever been started, the second is started in the background (it takes a second or two to import Open CASCADE) and the
    answer is no for now: a build never waits for a worker that has not started."""
    global _warming
    if not _enabled:
        return False
    with _slots.mutex:
        idle = sum(1 for slot in _slots.queue if slot is not None)
        empty = None in _slots.queue
    if idle >= 2:
        return True
    if empty and not _warming:
        _warming = True
        threading.Thread(target=_warm, daemon=True, name='native-worker-warm').start()
    return False


def _warm():
    global _warming
    try:
        with _slots.mutex:
            if None not in _slots.queue:
                return
            _slots.queue.remove(None)       # the empty slot is ours until a worker fills it
        worker = None
        try:
            worker = _spawn()
        finally:
            _slots.put(worker)
    except Exception:
        pass
    finally:
        _warming = False


def prestart():
    """Start every worker not yet started, each loading Open CASCADE while it waits: the first heavy step of a fresh Studio then finds one
    ready instead of starting it (speed audit SPD-027). Meant for the server's start, on its own thread:
        threading.Thread(target=native_workers.prestart, daemon=True, name='native-worker-prestart').start()
    Does nothing before enable(). Returns how many it started."""
    started = 0
    while _enabled:
        with _slots.mutex:
            if None not in _slots.queue:
                break
            _slots.queue.remove(None)       # the empty slot is ours until a worker fills it
        worker = None
        try:
            worker = _spawn(warm=True)
            started += 1
        except Exception:
            pass
        finally:
            _slots.put(worker)
        if worker is None:
            break
    return started


_makers_sent = {}      # worker process id -> the face_provenance mark it was last sent


def _makers_for(process):
    """The step records this worker has not been sent ((rows, fresh)), or None when it has them all: a pick it resolves can then say
    which MT step made each face (pick_memory). Sent with the task, as the pick memory is."""
    from mtstudio.kernel import face_provenance
    rows, mark, fresh = face_provenance.export(_makers_sent.get(process.pid))
    return ((rows, fresh) if rows or fresh else None), mark


def run(task, label, *args):
    from mtstudio.kernel import geometry_kernel as kernel, pick_memory
    from mtstudio.language.mt_cancel import CURRENT, BuildCancelled, Token, stopped
    token = CURRENT.get() or Token('')      # outside a build (a check, an export): nothing to report to, but it can still be stopped
    def check():
        if stopped():
            raise BuildCancelled('Build cancelled')
    while True:
        check()
        try:
            worker = _slots.get(timeout=.05)
            break
        except queue.Empty:
            continue
    ident = threading.get_ident()
    try:
        if worker is None:
            worker = _spawn()
        process, channel = worker
        token.operation(ident, label)
        from mtstudio.language import held_results
        makers, mark = _makers_for(process)
        channel.send((task, args, kernel.STEP_ROOT, kernel.MESH_QUALITY.get(), kernel.DEFER_MESH.get(), pick_memory.snapshot(), held_results.folder(), makers, pick_memory.SCOPE.get()))
        _makers_sent[process.pid] = mark      # only once it is on its way
        while True:
            check()
            if channel.poll(.04):
                kind, value = channel.recv()
                if kind == 'stage':
                    token.operation(ident, value)
                    continue
                if kind == 'error':
                    raise ValueError(value)
                result, notes, changes = value
                check()
                pick_memory.merge(changes)
                if pick_memory.REANCHORED.get() is not None:
                    pick_memory.REANCHORED.get().extend(notes)
                return result
    except (BuildCancelled, EOFError, OSError) as exc:
        if worker is not None:
            _workers.remove(worker)
            _stop(worker)
            worker = None
        if isinstance(exc, BuildCancelled):
            raise
        raise ValueError('The native geometry worker stopped during ' + label) from exc
    finally:
        token.operation(ident, None)
        _slots.put(worker)
