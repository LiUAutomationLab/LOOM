"""Run in Rhino 8's Python 3 ScriptEditor, with Grasshopper loaded.

Select the capture config produced by prepare_b2_reference.py. This opens a
private copy of the PINNED OFFICIAL GH document, changes its input parameters,
solves that document and measures its actual outputs. It never constructs a
truss, sorts joints or changes the existing Rhino/GH documents.

This host adapter has not been executed until a Rhino capture exists. Local
tests validate its packet/schema; they cannot validate Rhino API execution.
"""
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_new(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf8') as out:
        json.dump(value, out, indent=2, allow_nan=False)
        out.write('\n')


def capture(config_path):
    import clr
    clr.AddReference('Grasshopper')
    import Grasshopper
    import Rhino
    import System
    config_path = Path(config_path).resolve()
    config = json.loads(config_path.read_text(encoding='utf8'))
    def local(name):
        return (config_path.parent / config[name]).resolve()
    repository = local('repository')
    sys.path.insert(0, str(repository))
    # Shared code below only serializes/measures existing results. export_mt
    # and local_invariants are deliberately never called by this adapter.
    from benchmark_b2_reference import SCHEMA, beam_measurement, measured_geometry, point_bounds, validate_record
    spec_path = local('cases')
    adapter_path = local('adapter')
    spec = json.loads(spec_path.read_text(encoding='utf8'))
    adapter = json.loads(adapter_path.read_text(encoding='utf8'))
    definition = local('definition')
    if sha256(definition) != adapter['definition_sha256']:
        raise ValueError('Official definition hash differs; do not adapt unknown GH files silently')
    active = Rhino.RhinoDoc.ActiveDoc
    if active is None or str(active.ModelUnitSystem) != 'Meters':
        raise ValueError('Use a new Rhino document in metres before capture; existing document units will not be changed')
    if active.ModelAbsoluteTolerance > spec['tolerances']['coordinate_abs']:
        raise ValueError('Set the new reference document absolute tolerance to 0.000001 m or smaller')
    if not Grasshopper.Kernel.GH_Document.EnableSolutions:
        raise ValueError('Grasshopper solver is disabled; enable it before reference capture')

    def xyz(point):
        return [float(point.X), float(point.Y), float(point.Z)]

    def bbox(geometry):
        box = geometry.GetBoundingBox(True)
        if not box.IsValid:
            raise ValueError('Native Rhino bounds are invalid')
        return xyz(box.Min) + xyz(box.Max)

    def unpack(param, name, trees):
        tree = param.VolatileData
        branches, values = [], []
        for i in range(tree.PathCount):
            branch = list(tree.Branches[i])
            branches.append({'path': [int(x) for x in tree.Paths[i].Indices], 'count': len(branch)})
            values.extend(item.ScriptVariable() for item in branch)
        trees[name] = branches
        if len(branches) != 1 or not values:
            raise ValueError('B2 expects one nonempty output branch: ' + name)
        return values

    def polyline(role, curve, centers):
        if isinstance(curve, Rhino.Geometry.Polyline):
            curve = curve.ToPolylineCurve()
        success, line = curve.TryGetPolyline()
        if not success:
            raise ValueError('GH did not produce a native polyline for ' + role)
        points = [xyz(p) for p in line]
        return beam_measurement(role, points, centers, float(curve.GetLength()), bbox(curve), curve.IsValid)

    def sphere(index, value):
        if isinstance(value, Rhino.Geometry.Surface):
            value = value.ToBrep()
        if not isinstance(value, Rhino.Geometry.Brep) or value.Surfaces.Count != 1:
            raise ValueError('GH joint is not a single-surface native sphere Brep')
        success, native = value.Surfaces[0].TryGetSphere()
        if not success:
            raise ValueError('GH joint surface cannot be measured as a native sphere')
        area = Rhino.Geometry.AreaMassProperties.Compute(value)
        volume = Rhino.Geometry.VolumeMassProperties.Compute(value)
        if area is None or volume is None:
            raise ValueError('Rhino did not compute native joint area/volume')
        try:
            return {'index': index, 'center': xyz(native.Center), 'radius': float(native.Radius),
                    'bounds': bbox(value), 'area': float(area.Area), 'volume': float(volume.Volume),
                    'valid': bool(value.IsValid), 'closed': bool(value.IsSolid)}
        finally:
            area.Dispose()
            volume.Dispose()

    for case in spec['cases']:
        target = local('output') / (case['id'] + '.json')
        if target.exists():
            raise ValueError('Reference exports are immutable; choose a new capture folder instead of replacing ' + str(target))
        loader = Grasshopper.Kernel.GH_DocumentIO()
        if not loader.Open(str(definition)):
            raise ValueError('Grasshopper failed to open the official definition')
        document = loader.Document
        try:
            objects = {str(obj.InstanceGuid).lower(): obj for obj in document.Objects}
            def obj(binding):
                found = objects.get(binding['id'])
                if found is None or str(found.Name).casefold() != binding['name'].casefold():
                    raise ValueError('Pinned GH component missing or renamed: ' + str(binding))
                return found
            def port(binding):
                value = obj(binding)
                return value.Params.Output[int(binding['port'])] if 'port' in binding else value
            p = case['parameters']
            line_input = obj(adapter['inputs']['baseline'])
            if line_input.SourceCount != 0:
                raise ValueError('Baseline input unexpectedly has external sources')
            line = Rhino.Geometry.Line(Rhino.Geometry.Point3d(0, 0, 0), Rhino.Geometry.Point3d(p['length'], 0, 0))
            line_input.SetPersistentData(Grasshopper.Kernel.Types.GH_Line(line))
            for name in ['runCount', 'height', 'jointRadius']:
                panel = obj(adapter['inputs'][name])
                if panel.SourceCount != 0:
                    raise ValueError('Input panel unexpectedly has external sources: ' + name)
                panel.UserText = str(p[name])
                panel.ExpireSolution(False)
            raw_beams = obj(adapter['raw_beams'])
            if [str(source.InstanceGuid).lower() for source in raw_beams.Sources] != adapter['raw_beam_source_ids']:
                raise ValueError('GH final beam source/order mapping has changed')
            document.Enabled = True
            document.NewSolution(True)

            # Inspect errors only in the upstream graph of measured outputs.
            # The tutorial also contains unrelated illustration/input objects.
            owners = dict(objects)
            for owner in document.Objects:
                if hasattr(owner, 'Params'):
                    for child in list(owner.Params.Input) + list(owner.Params.Output):
                        owners[str(child.InstanceGuid).lower()] = owner
            pending = [raw_beams, obj(adapter['joints']), obj(adapter['centers'])]
            visited, diagnostics = set(), []
            while pending:
                current = pending.pop()
                key = str(current.InstanceGuid).lower()
                if key in visited:
                    continue
                visited.add(key)
                for level in [Grasshopper.Kernel.GH_RuntimeMessageLevel.Error, Grasshopper.Kernel.GH_RuntimeMessageLevel.Warning]:
                    diagnostics.extend(str(message) for message in current.RuntimeMessages(level))
                inputs = list(current.Params.Input) if hasattr(current, 'Params') else [current]
                for item in inputs:
                    for source in item.Sources:
                        pending.append(owners[str(source.InstanceGuid).lower()])
            if diagnostics:
                raise ValueError('Reference solution diagnostics: ' + '; '.join(diagnostics))

            trees = {}
            centers = [xyz(point) for point in unpack(port(adapter['centers']), 'centers', trees)]
            beams = []
            for role in spec['beam_roles']:
                values = unpack(port(adapter['beams'][role]), role, trees)
                if len(values) != 1:
                    raise ValueError('Expected exactly one GH curve for ' + role)
                beams.append(polyline(role, values[0], centers))
            raw = unpack(raw_beams, 'raw_beams', trees)
            if len(raw) != 3:
                raise ValueError('Expected exactly three combined GH beams')
            raw_measurements = [polyline(role, curve, centers) for role, curve in zip(adapter['raw_beam_roles'], raw)]
            joints = [sphere(i, value) for i, value in enumerate(unpack(port(adapter['joints']), 'joints', trees))]
            baseline_values = unpack(line_input, 'baseline', trees)
            if len(baseline_values) != 1:
                raise ValueError('Expected exactly one baseline')
            native_line = baseline_values[0]
            endpoints = [xyz(native_line.From), xyz(native_line.To)]
            baseline = {'points': endpoints, 'length': float(native_line.Length), 'bounds': point_bounds(endpoints)}
            receipt = {name: float(obj(adapter['inputs'][name]).UserText) for name in ['height', 'jointRadius']}
            receipt.update(runCount=int(obj(adapter['inputs']['runCount']).UserText), length=float(native_line.Length))
            record = {'schema': SCHEMA, 'benchmark': 'B2', 'case_id': case['id'], 'parameters': p,
                      'input_receipt': receipt, 'units': spec['units'],
                      'producer': {'kind': 'grasshopper', 'runtime': 'Rhino / Grasshopper',
                                   'rhino_version': str(Rhino.RhinoApp.Version),
                                   'grasshopper_version': str(document.GetType().Assembly.GetName().Version),
                                   'document_units': str(active.ModelUnitSystem),
                                   'document_tolerance': float(active.ModelAbsoluteTolerance),
                                   'captured_at': datetime.now(timezone.utc).isoformat()},
                      'source': {'definition_url': adapter['definition_url'], 'definition_sha256': sha256(definition),
                                 'adapter_sha256': sha256(adapter_path), 'cases_sha256': sha256(spec_path),
                                 'capture_script_sha256': sha256(__file__)},
                      'grasshopper_trees': trees, 'raw_beams': raw_measurements,
                      'geometry': measured_geometry(centers, beams, joints, baseline)}
            validate_record(record, case, spec, producer='grasshopper')
            by_role = {b['role']: b for b in beams}
            if any(b != by_role[b['role']] for b in raw_measurements):
                raise ValueError('Combined GH output does not match its named-role adapter')
            write_new(target, record)
            print('Captured actual GH output: ' + str(target))
        finally:
            document.Dispose()


if __name__ == '__main__':
    import Rhino
    dialog = Rhino.UI.OpenFileDialog()
    dialog.Title = 'Select the prepared B2 capture-config.json'
    dialog.Filter = 'B2 capture config (*.json)|*.json||'
    if dialog.ShowOpenDialog():
        capture(dialog.FileName)
