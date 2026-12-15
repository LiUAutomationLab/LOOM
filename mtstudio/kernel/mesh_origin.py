"""Where a body of a built model comes from, read from its own call chain (mesh['mt_call_chain'], the body's step first and the model last):
the part it belongs to, the top component of the assembly it sits in, and the marks its component carries ('Reference only', 'Not in parts
list': studio/component_marks.py). One reading, used by the bill of materials, the clash check, the mass and the 3D view."""
from __future__ import annotations

import re
from pathlib import Path

COMPONENT_FILE = 'Standard Library/Geometry/09Assembly/Component.mt'
COPIES = re.compile(r'/[^/]*(?:Pattern|Mirror|Copy|Copies|Array)[^/]*\.mt$')
ITEM = re.compile(r'\[\d+\]$')

REFERENCE, NOT_LISTED = 'reference_only', 'not_in_parts_list'      # on a mesh and, with the names, in an assembly's descriptor


def is_fastener(path) -> bool:
    """Whether a library file is a standard fastener (a screw, a nut, a stack of them): a part, unlike the other standard tools."""
    from mtstudio.studio.assembly_mates import FASTENERS
    return str(path).startswith('Standard Library/') and bool(FASTENERS.match(re.sub(r'/\d+(?=[A-Z])', '/', str(path)).removeprefix('Standard Library/').removesuffix('.mt').replace('/', '.')))


def chain_of(mesh) -> list[dict]:
    """The calls the body came out of, its own step first, the model's file last."""
    return list(mesh.get('mt_call_chain') or (mesh.get('provenance') or {}).get('mt_call_chain') or ())


class Roles:
    """Whether a library file is an assembly, each file read once."""

    def __init__(self, root):
        self.root, self.known = Path(root), {}

    def is_assembly(self, path: str) -> bool:
        if path not in self.known:
            try:
                text = (self.root / path).read_text(encoding='utf-8')
            except (OSError, ValueError):
                text = ''
            self.known[path] = bool(re.search(r'\bdescriptor\s*\{[^{}]*\brole\s+Assembly\b', text))
        return self.known[path]


def part_link(mesh, roles: Roles) -> dict | None:
    """The call of the part a body belongs to: the outermost part file inside the innermost assembly, so a part that uses a helper file is one
    part; a standard fastener when no file of the library made it. None for a body made by the assembly itself."""
    part = None
    for link in chain_of(mesh)[:-1]:       # from the body's own step out to the model, which is the last
        path = str(link.get('source_path') or '')
        if path.startswith('Standard Library/'):
            if part is None and is_fastener(path):
                part = link
        elif roles.is_assembly(path):
            break
        else:
            part = link
    return part


def mark_parts(meshes, root) -> list[dict]:
    """The meshes, each with `part_instance`: the one placed part it is a body of ('' for a body that stands alone), for the clash check.
    A copy made by a pattern or a mirror is a part of its own, so it stands alone: its clashes with the others are never left out."""
    roles, out = Roles(root), []
    for mesh in meshes:
        chain, link = chain_of(mesh), part_link(mesh, roles)
        if link is not None:
            outer = chain[chain.index(link) + 1:]
            key = '' if any(COPIES.search(str(row.get('source_path') or '')) for row in outer) else str(link.get('instance_path') or '')
        elif chain and not roles.is_assembly(str(chain[-1].get('source_path') or '')):      # a part opened on its own: the bodies of one output are one part
            key = 'output:' + str(mesh.get('output_port', '')).split('[')[0]
        else:
            key = ''
        out.append({**mesh, 'part_instance': key})
    return out


def top_link(mesh) -> dict | None:
    """The call of the model's own component a body came out of: the Component that groups it, else the part or sub-assembly put in. None for a
    body the model makes itself."""
    top = [link for link in reversed(chain_of(mesh)[:-1]) if str(link.get('instance_path') or '').count('.') == 1]
    return next((link for link in top if link.get('source_path') == COMPONENT_FILE), None) \
        or next((link for link in top if not str(link.get('source_path') or '').startswith('Standard Library/')), None) \
        or next((link for link in top if is_fastener(link.get('source_path'))), None)


def last_name(path) -> str:
    return ITEM.sub('', str(path or '').rsplit('.', 1)[-1])


def top_instances(meshes) -> list[dict]:
    """The components of the model in the order they are built: [{name, file, members: [index]}], one for each placed copy. A pattern or a mirror
    of a component gives one for each copy it makes."""
    rows, where = [], {}
    for index, mesh in enumerate(meshes):
        chain, link = chain_of(mesh), top_link(mesh)
        if link is None:
            path = str(mesh.get('instance_path') or '')
            name, file = ITEM.sub('', path.split('.')[0]) if path else str(mesh.get('output_port') or mesh.get('label') or 'body').split('[')[0], ''
            key = (name,)
        else:
            file = '' if link.get('source_path') == COMPONENT_FILE else str(link['source_path']).removesuffix('.mt')
            name, key = last_name(link['instance_path']), (link['instance_path'],)
            copier = next((row for row in chain[chain.index(link) + 1:] if COPIES.search(str(row.get('source_path') or ''))), None)
            if copier is not None:      # the copies of one pattern: the same body of the component again is the next copy
                own = str(chain[0].get('instance_path'))
                turn = where.setdefault(('turn', *key, copier['instance_path'], own), 0)
                where[('turn', *key, copier['instance_path'], own)] = turn + 1
                key += (copier['instance_path'], turn)
        if key not in where:
            where[key] = len(rows)
            rows.append({'name': name, 'file': file, 'members': []})
        rows[where[key]]['members'].append(index)
    return rows


def counted(meshes) -> list[dict]:
    """The bodies that are part of the product: everything but the reference ones (a neighbour, a space model), which are only shown."""
    return [mesh for mesh in meshes if not mesh.get(REFERENCE)]


def listed(meshes) -> list[dict]:
    """The bodies a parts list counts: not the reference ones, nor the ones marked Not in parts list."""
    return [mesh for mesh in meshes if not mesh.get(REFERENCE) and not mesh.get(NOT_LISTED)]
