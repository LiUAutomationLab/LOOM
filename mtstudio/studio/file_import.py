"""Import a file from another program (a mesh, a point cloud, an IGES or BREP model): the file is kept in a new project's reference folder and
the project's MT class reads it with the matching Standard Library class, so it opens as a model at once.

A watertight mesh comes in as a solid (InsertMesh then ConvertMesh; one solid per closed piece); an open one only as the mesh. An IGES or BREP
file that holds or closes a solid comes in as a solid, else as a surface (ImportSurfaceFile). A point cloud comes in as the surface fitted
through it. STEP files have their own import (step_import), which splits assemblies into parts."""
from __future__ import annotations

import re
import shutil
from pathlib import Path

from mtstudio.language.mt_lexicon import LENGTH_UNITS
from mtstudio.language.mt_names import mt_name
from mtstudio.language.mt_written import check_written

MAX_BYTES = 300_000_000
KINDS = {'.stl': 'mesh', '.obj': 'mesh', '.gltf': 'mesh', '.glb': 'mesh', '.ply': 'mesh', '.3mf': 'mesh', '.igs': 'shape', '.iges': 'shape', '.brep': 'shape', '.brp': 'shape', '.xbf': 'shape',
         '.xyz': 'cloud', '.csv': 'cloud', '.txt': 'cloud', '.pts': 'cloud', '.asc': 'cloud'}


def project_name(file_name):
    """A class-safe project name from a file name ("1 test (1).stl" -> Import1Test1)."""
    return mt_name(Path(file_name).stem, style='title', prefix='Import', max_len=40)


def _free_name(library, base):
    from mtstudio.studio.studio_naming import free_project_name
    return free_project_name(library, base)      # not a project already, nor a standard class's name (box.stl must not make a second Box)


# The unit a file fixes itself, whatever the dialog shows: glTF is metres by its own rules, LOOM's native document (.xbf) is written
# in metres, and an IGES file declares its unit. A wrong pick made each of them 1000 times off (audit EXC-002, EXC-003).
FILE_UNITS = {'.gltf': 'm', '.glb': 'm', '.xbf': 'm', '.igs': 'file', '.iges': 'file'}


def _box_mm(low, high):
    return [round((b - a) * 1000, 3) for a, b in zip(low, high)]


def _shape_facts(path, unit):
    """(closed, pieces, size in mm) of an IGES, BREP or XBF file: whether it holds solids or faces that sew into closed pieces, and how many."""
    from OCP.Bnd import Bnd_Box
    from OCP.BRepBndLib import BRepBndLib
    from mtstudio.kernel.geometry_mesh_import import _solids, read_shape
    from mtstudio.kernel.geometry_surface_edit import stitched_solids
    try:
        shape = read_shape(path, unit)
    except Exception:
        return False, 0, None
    box = Bnd_Box()
    BRepBndLib.Add_s(shape, box)
    size = None if box.IsVoid() else _box_mm(*[(c.X(), c.Y(), c.Z()) for c in (box.CornerMin(), box.CornerMax())])
    solids = _solids(shape)
    if solids:
        return True, len(solids), size
    try:
        return True, len(stitched_solids([shape], 1e-6)), size
    except Exception:
        return False, 0, size


def class_text(project, relative, kind, unit, closed, original_name, pieces=1):
    """The project's MT class: the file read by the matching Standard Library class."""
    lines, outputs = [], []
    if kind == 'mesh':
        lines += ['    module Geometry.Surfaces.InsertMesh mesh;', f'    mesh.path = "{relative}";', f'    mesh.unit = "{unit}";']
        if Path(relative).suffix.lower() in ('.gltf', '.glb'):
            lines.append('    mesh.upAxis = "Y";')      # glTF is Y-up by its own rules: stood up so its Y is the model's Z (audit EXC-019)
        if closed:
            lines += ['    module Geometry.Surfaces.ConvertMesh body;', '    body.mesh = mesh.surface;'] + (['    body.bodies = "all";'] if pieces > 1 else [])
            outputs.append('    output Solid body source steps.body.solid;')
        else:      # once made a solid the mesh is only a step: as an output too it was a second part in the bill and a second copy in every export (EXC-020)
            outputs.append('    output Surface mesh source steps.mesh.surface;')
        made = f'made {pieces} solids with Convert Mesh' if pieces > 1 else 'made a solid with Convert Mesh'
        summary = f'{original_name} as a mesh' + (f', {made}' if closed else ' (it has open edges, so it is shown but not made a solid)')
    elif kind == 'cloud':
        lines += ['    module Geometry.Surfaces.InsertPointCloud cloud;', f'    cloud.path = "{relative}";', f'    cloud.unit = "{unit}";']
        outputs.append('    output Surface surface source steps.cloud.surface;')
        summary = f'The surface fitted through the point cloud {original_name}'
    elif closed:
        cls = {'.igs': 'ImportIges', '.iges': 'ImportIges', '.xbf': 'ImportDocument'}.get(Path(relative).suffix.lower(), 'ImportBrep')
        lines += [f'    module Geometry.Import.{cls} body;', f'    body.path = "{relative}";', f'    body.unit = "{unit}";'] + (['    body.bodies = "all";'] if pieces > 1 and cls != 'ImportDocument' else [])
        outputs.append('    output Solid body source steps.body.solid;')
        summary = f'{original_name} read as {pieces} exact solids' if pieces > 1 else f'{original_name} read as an exact solid'
    else:
        lines += ['    module Geometry.Surfaces.ImportSurfaceFile faces;', f'    faces.path = "{relative}";', f'    faces.unit = "{unit}";']
        outputs.append('    output Surface surface source steps.faces.surface;')
        summary = f'The faces of {original_name}, as one surface (they do not close a solid)'
    summary = ' '.join(summary.replace('\\', '/').replace('"', "'").split())
    return '\n'.join([f'MT {project} {{', '  descriptor { usage Template; }', f'  about {{ summary "{summary}. Change the unit if the size is wrong."; }}',
                      '  outputs {', *outputs, '  }', '  parameters { }', '  steps {', *lines, '  }', '}', ''])


def import_file(library, stream, length, original_name, unit, create_project):
    """Save an uploaded file in a new project and write the project's class; {'project', 'source_path', 'kind', 'closed'}."""
    library = Path(library)
    suffix = Path(original_name).suffix.lower()
    if suffix not in KINDS:
        raise ValueError('Choose an STL, OBJ, glTF, GLB, PLY, 3MF, IGES, BREP, XBF or point-cloud (.xyz, .csv, .txt, .pts, .asc) file')
    if length <= 0 or length > MAX_BYTES:
        raise ValueError('The file is empty or larger than 300 MB')
    unit = (unit or 'mm').strip().lower()
    if unit not in LENGTH_UNITS:      # every length unit the reading classes take; a unit it did not know once became mm without a word
        raise ValueError(f'Choose the unit the numbers in the file are in: {", ".join(LENGTH_UNITS)}')
    project = _free_name(library, project_name(original_name))
    create_project(library, project)
    try:      # a short upload or a file that does not read must not leave a half-made project in the library
        folder = library / 'User Library' / project / 'reference'
        folder.mkdir(exist_ok=True)
        slug = re.sub(r'[^A-Za-z0-9_.-]+', '_', Path(original_name).stem)[:60] or 'file'
        target = folder / f'{slug}{suffix}'
        with open(target, 'wb') as out:
            left = length
            while left:
                chunk = stream.read(min(1 << 20, left))
                if not chunk:
                    raise ValueError('The upload ended early')
                out.write(chunk)
                left -= len(chunk)
        relative = f'User Library/{project}/reference/{target.name}'
        kind = KINDS[suffix]
        unit = FILE_UNITS.get(suffix, unit)      # the file's own unit where it has one (IGES declares it; glTF and XBF are metres)
        closed, pieces, size = False, 1, None
        if kind == 'mesh':
            from mtstudio.kernel.geometry_mesh_import import mesh_pieces, open_edges, read_mesh, _digest
            try:
                vertices, triangles = read_mesh(str(target), _digest(target), unit, up='Y' if suffix in ('.gltf', '.glb') else 'Z')[:2]
                closed = open_edges(triangles) == 0
                pieces = len(mesh_pieces(triangles)) if closed else 1      # a table written as one STL: each leg a body, not one failing solid (EXC-005)
                if len(vertices):
                    size = _box_mm([min(v[i] for v in vertices) for i in range(3)], [max(v[i] for v in vertices) for i in range(3)])
            except ValueError:
                closed = False
        elif kind == 'shape':
            closed, pieces, size = _shape_facts(target, unit)
            pieces = max(pieces, 1)
        source_path = f'User Library/{project}/{project}.mt'
        (library / source_path).write_text(class_text(project, relative, kind, unit, closed, Path(original_name).name, pieces), encoding='utf-8', newline='\n')
        check_written([library / source_path], library)      # the import fails here, not when the model is opened
    except BaseException:
        shutil.rmtree(library / 'User Library' / project, ignore_errors=True)      # made by create_project above, in this call
        raise
    # the size goes back with the reply so the person sees at once when the unit was wrong (audit EXC-014)
    return {'project': project, 'source_path': source_path, 'kind': kind, 'closed': closed, 'path': relative, 'pieces': pieces if closed else 0,
            'size_mm': size, 'unit': unit}
