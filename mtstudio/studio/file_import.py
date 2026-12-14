"""Import a file from another program (a mesh, a point cloud, an IGES or BREP model): the file is kept in a new project's reference folder and
the project's MT class reads it with the matching Standard Library class, so it opens as a model at once.

A watertight mesh comes in as a solid (InsertMesh then ConvertMesh) and also shows its mesh; an open one only as the mesh. An IGES or BREP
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
KINDS = {'.stl': 'mesh', '.obj': 'mesh', '.gltf': 'mesh', '.glb': 'mesh', '.igs': 'shape', '.iges': 'shape', '.brep': 'shape', '.brp': 'shape', '.xbf': 'shape',
         '.xyz': 'cloud', '.csv': 'cloud', '.txt': 'cloud', '.pts': 'cloud', '.asc': 'cloud'}


def project_name(file_name):
    """A class-safe project name from a file name ("1 test (1).stl" -> Import1Test1)."""
    return mt_name(Path(file_name).stem, style='title', prefix='Import', max_len=40)


def _free_name(library, base):
    from mtstudio.studio.studio_naming import free_project_name
    return free_project_name(library, base)      # not a project already, nor a standard class's name (box.stl must not make a second Box)


def _closes(path, unit):
    """Whether an IGES or BREP file holds a solid, or faces that sew into one."""
    from mtstudio.kernel.geometry_mesh_import import _solids, read_shape
    from mtstudio.kernel.geometry_surface_edit import stitched_solid
    try:
        shape = read_shape(path, unit)
        if _solids(shape):
            return True
        stitched_solid([shape], 1e-6)
        return True
    except Exception:
        return False


def class_text(project, relative, kind, unit, closed, original_name):
    """The project's MT class: the file read by the matching Standard Library class."""
    lines, outputs = [], []
    if kind == 'mesh':
        lines += ['    module Geometry.Surfaces.InsertMesh mesh;', f'    mesh.path = "{relative}";', f'    mesh.unit = "{unit}";']
        if closed:
            lines += ['    module Geometry.Surfaces.ConvertMesh body;', '    body.mesh = mesh.surface;']
            outputs.append('    output Solid body source algorithm.body.solid;')
        outputs.append('    output Surface mesh source algorithm.mesh.surface;')
        summary = f'{original_name} as a mesh' + (', made a solid with Convert Mesh' if closed else ' (it has open edges, so it is shown but not made a solid)')
    elif kind == 'cloud':
        lines += ['    module Geometry.Surfaces.InsertPointCloud cloud;', f'    cloud.path = "{relative}";', f'    cloud.unit = "{unit}";']
        outputs.append('    output Surface surface source algorithm.cloud.surface;')
        summary = f'The surface fitted through the point cloud {original_name}'
    elif closed:
        cls = {'.igs': 'ImportIges', '.iges': 'ImportIges', '.xbf': 'ImportDocument'}.get(Path(relative).suffix.lower(), 'ImportBrep')
        lines += [f'    module Geometry.Import.{cls} body;', f'    body.path = "{relative}";', f'    body.unit = "{unit}";']
        outputs.append('    output Solid body source algorithm.body.solid;')
        summary = f'{original_name} read as an exact solid'
    else:
        lines += ['    module Geometry.Surfaces.ImportSurfaceFile faces;', f'    faces.path = "{relative}";', f'    faces.unit = "{unit}";']
        outputs.append('    output Surface surface source algorithm.faces.surface;')
        summary = f'The faces of {original_name}, as one surface (they do not close a solid)'
    summary = ' '.join(summary.replace('\\', '/').replace('"', "'").split())
    return '\n'.join([f'MT {project} {{', '  descriptor { usage Template; }', f'  naturalLanguage {{ summary "{summary}. Change the unit if the size is wrong."; }}',
                      '  methodSignature {', *outputs, '  }', '  configuration { }', '  algorithm {', *lines, '  }', '}', ''])


def import_file(library, stream, length, original_name, unit, create_project):
    """Save an uploaded file in a new project and write the project's class; {'project', 'source_path', 'kind', 'closed'}."""
    library = Path(library)
    suffix = Path(original_name).suffix.lower()
    if suffix not in KINDS:
        raise ValueError('Choose an STL, OBJ, glTF, GLB, IGES, BREP, XBF or point-cloud (.xyz, .csv, .txt, .pts, .asc) file')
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
        if suffix in ('.igs', '.iges'):
            unit = 'file'      # an IGES file declares its own unit: trusting it comes in true whatever unit the dialog shows (a wrong pick made it 1000 times off)
        if kind == 'mesh':
            from mtstudio.kernel.geometry_mesh_import import open_edges, read_mesh, _digest
            try:
                closed = open_edges(read_mesh(str(target), _digest(target), unit)[1]) == 0
            except ValueError:
                closed = False
        elif kind == 'shape':
            closed = _closes(target, unit)
        else:
            closed = False
        source_path = f'User Library/{project}/{project}.mt'
        (library / source_path).write_text(class_text(project, relative, kind, unit, closed, Path(original_name).name), encoding='utf-8', newline='\n')
        check_written([library / source_path], library)      # the import fails here, not when the model is opened
    except BaseException:
        shutil.rmtree(library / 'User Library' / project, ignore_errors=True)      # made by create_project above, in this call
        raise
    return {'project': project, 'source_path': source_path, 'kind': kind, 'closed': closed, 'path': relative}
