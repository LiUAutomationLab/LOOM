"""Split a STEP assembly into one STEP file per distinct solid part, plus an index of every placed instance.

    python tools/step_parts.py ASSEMBLY.stp OUT_DIR [product|solid|instance [options.json]]

Writes OUT_DIR/<Part>.step (each part in its own coordinates) and OUT_DIR/parts.json:
{"parts": {slug: {"name", "file", "volume_mm3", "size_mm", ...}},
 "assemblies": {key: {"name", "children": [{"kind": part|assembly, "key", "ref", "matrix" (3x4, mm, in the assembly's own coordinates)}]}},
 "top": {"name", "children"}: the product structure of the file, each product once however often it is used;
 "instances": [{"part", "ref", "matrix" (3x4, mm)}]: every placed part of the whole product, in its coordinates}.
A copy the file places with a mirror or a scale is a part of its own (name "... mirrored"), at a plain place.
Bodies that are not solids (surface-only bodies such as simplified fasteners) are counted and skipped.
"""
import functools
import json
import re
import sys
from pathlib import Path

from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.STEPControl import STEPControl_Writer, STEPControl_AsIs
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.XCAFDoc import XCAFDoc_DocumentTool
from OCP.TDF import TDF_ChildIterator, TDF_Label
from OCP.TDataStd import TDataStd_Name
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_SOLID
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.gp import gp_Trsf
from OCP.Interface import Interface_Static

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mtstudio.kernel.geometry_exchange_tools import written_material  # noqa: E402
from mtstudio.kernel.occ_compat import bbox_limits  # noqa: E402
from mtstudio.language.mt_names import mt_name  # noqa: E402
from mtstudio.studio.step_import import real_ref  # noqa: E402


def _name(label):
    attribute = TDataStd_Name()
    return attribute.Get().ToExtString() if label.FindAttribute(TDataStd_Name.GetID_s(), attribute) else '?'


def plain_name(name, material):
    """The name of a part without the material LOOM writes after it ("Pin [Steel]"), when that is the material the file gives the part. Any
    other ending in brackets is part of the name."""
    ending = f' [{material}]' if material else None
    return name[:-len(ending)].strip() or name if ending and name.endswith(ending) else name


def _children(label):
    it, out = TDF_ChildIterator(label, False), []
    while it.More():
        out.append(it.Value())
        it.Next()
    return out


def _solid_count(shape):
    explorer, count = TopExp_Explorer(shape, TopAbs_SOLID), 0
    while explorer.More():
        count += 1
        explorer.Next()
    return count


def _slug(name, ref, kind='Part'):
    """The name in the file as an MT class name: kept as it is written where MT allows it ("bolt M6x10" becomes Bolt_M6x10)."""
    words = mt_name(name, style='keep', prefix=kind, max_len=80).lstrip('_') or kind      # 6658K721 (McMaster-Carr) becomes Part6658K721
    words = words[:1].upper() + words[1:]
    code = re.search(r'_(\d{4})\.\d+$', ref or '')      # CATIA numbers the copies of a product this way: the code tells parts of one name apart
    if code and kind == 'Part':
        return f"{words}_P{code.group(1)}"
    return words


def free_class(base, kind, taken):
    """`base`, or base with Part / Assembly after it, or a number: a class name of its own in the project (no difference in case counts)."""
    if base.casefold() not in taken:
        return base
    if not base.casefold().endswith(kind.casefold()) and f'{base}{kind}'.casefold() not in taken:
        return f'{base}{kind}'
    return mt_name(base, style='keep', prefix=kind, taken=taken, max_len=200, fold=True)


def _solid_name(transfer, shape):
    solids = TopExp_Explorer(shape, TopAbs_SOLID)
    names = []
    while solids.More():
        entity = transfer.EntityFromShapeResult(solids.Current(), 1)
        if entity and hasattr(entity, 'Name') and entity.Name():
            name = entity.Name().ToCString().strip()
            if name and name not in names:
                names.append(name)
        solids.Next()
    return ' + '.join(names)


def set_codepage(source):
    """Names with letters outside English: standard files write them as \\X2\\ codes or UTF-8, which the reader takes; some programs write the
    plain bytes of Western Europe, and then the reader cut the name at the first such letter ("Vaeg" with an a-umlaut came in as "V")."""
    try:
        Path(source).read_bytes().decode('utf-8')
        page = 'UTF8'
    except UnicodeDecodeError:
        page = 'iso8859-1'
    Interface_Static.SetCVal_s('read.step.codepage', page)


def matrix_of(trsf):
    import numpy
    return numpy.array([[trsf.Value(i, j) for j in (1, 2, 3, 4)] for i in (1, 2, 3)] + [[0.0, 0.0, 0.0, 1.0]])


def split_place(matrix):
    """(rigid place, scale, mirrored) with matrix = place x diag(-scale or scale, scale, scale): a copy a file places with a mirror or a scale
    is a part of its own (the opposite hand, another size) at a plain place, because a rigid move cannot make one."""
    import numpy
    scale = abs(float(numpy.linalg.det(matrix[:3, :3]))) ** (1 / 3) or 1.0
    scale = 1.0 if abs(scale - 1.0) < 1e-6 else round(scale, 9)
    mirrored = bool(numpy.linalg.det(matrix[:3, :3]) < 0)
    return matrix @ numpy.linalg.inv(variant_matrix(scale, mirrored)), scale, mirrored


def variant_matrix(scale, mirrored):
    import numpy
    return numpy.diag([-scale if mirrored else scale, scale, scale, 1.0])


def signature(shape):
    """What two parts of one name must share to be the same part, in their own coordinates: size, area and where the corners and the middles of the
    edges and faces are. The opposite hand has the same size, and other places."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepAdaptor import BRepAdaptor_Curve
    from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_VERTEX
    from OCP.TopoDS import TopoDS
    from mtstudio.kernel.occ_compat import occ_face
    points, sizes = [], []

    def each(kind):
        explorer = TopExp_Explorer(shape, kind)
        while explorer.More():
            yield explorer.Current()
            explorer.Next()
    for vertex in each(TopAbs_VERTEX):
        p = BRep_Tool.Pnt_s(TopoDS.Vertex(vertex))
        points.append((p.X(), p.Y(), p.Z()))
    for edge in each(TopAbs_EDGE):
        edge = TopoDS.Edge(edge)
        if not BRep_Tool.Degenerated_s(edge):
            curve = BRepAdaptor_Curve(edge)
            p = curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2)
            points.append((p.X(), p.Y(), p.Z()))
    for face in each(TopAbs_FACE):
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(occ_face(face), props)
        p = props.CentreOfMass()
        points.append((p.X(), p.Y(), p.Z()))
        sizes.append(props.Mass())
    return sorted(points), sorted(sizes)


def same_part(a, b, tolerance=2e-3):
    """True when two signatures agree within `tolerance` mm."""
    import numpy
    (points, sizes), (others, areas) = a, b
    if len(points) != len(others) or len(sizes) != len(areas) or not points:
        return False
    if any(abs(x - y) > 1e-4 * max(x, y, 1.0) for x, y in zip(sizes, areas)):
        return False
    left, right = numpy.array(points), numpy.array(others)
    for start in range(0, len(left), 256):
        if (numpy.abs(left[start:start + 256, None, :] - right[None, :, :]).max(axis=2).min(axis=1) > tolerance).any():
            return False
    for start in range(0, len(right), 256):
        if (numpy.abs(right[start:start + 256, None, :] - left[None, :, :]).max(axis=2).min(axis=1) > tolerance).any():
            return False
    return True


def mirror_move(shape):
    """A rigid move (4x4) that does to this part what the mirror x -> -x does, or None: a part with a plane of symmetry (a pin, a washer, a plain
    plate) is its own opposite hand, so its mirrored copy is the same part put another way, not a second part."""
    import numpy
    points, sizes = signature(shape)
    if not points:
        return None
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    c, main_axes = props.CentreOfMass(), props.PrincipalProperties()
    middle = numpy.array([c.X(), c.Y(), c.Z()])
    normals = [(1, 0, 0), (0, 1, 0), (0, 0, 1)] + [(a.X(), a.Y(), a.Z()) for a in (main_axes.FirstAxisOfInertia(), main_axes.SecondAxisOfInertia(), main_axes.ThirdAxisOfInertia())]
    for normal in normals:
        n = numpy.array(normal, dtype=float)
        turn = numpy.eye(3) - 2 * numpy.outer(n, n) / (n @ n)
        image = (numpy.array(points) - middle) @ turn.T + middle
        if same_part((points, sizes), (image.tolist(), sizes)):
            own = numpy.eye(4)
            own[:3, :3], own[:3, 3] = turn, middle - turn @ middle
            return variant_matrix(1.0, True) @ own
    return None


def main(source, out_dir, name_source='product', options=None):
    """`options`: a JSON file {"project": the name of the top assembly, "taken": class names that are not free, "endings": names
    of parts that keep the material after them, because the project being updated has them that way}."""
    import numpy
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Transform
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.TopAbs import TopAbs_FACE
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
    from mtstudio.kernel.occ_compat import volume_properties
    options = json.loads(Path(options).read_text(encoding='utf-8')) if options else {}
    project, endings = options.get('project') or '', set(options.get('endings') or ())
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    document = TDocStd_Document(TCollection_ExtendedString('doc'))
    reader = STEPCAFControl_Reader()
    reader.SetNameMode(True)
    reader.SetMatMode(True)
    reader.SetMetaMode(True)
    set_codepage(source)
    if reader.ReadFile(source) != IFSelect_RetDone:
        raise SystemExit('This is not a STEP file that can be read, or it is damaged')
    reader.Transfer(document)
    tool = XCAFDoc_DocumentTool.ShapeTool_s(document.Main())
    parts, assemblies, made, skipped = {}, {}, {}, [0]
    dressed = {}      # one part in two materials is two parts, told apart by the ending: those keep it
    for label in _children(tool.BaseLabel()):
        if not tool.IsAssembly_s(label):
            material = written_material(label)
            dressed.setdefault(plain_name(_name(label).strip(), material).casefold(), set()).add(material)
    taken = {name.casefold() for name in (*options.get('taken', ()), project) if name}
    shapes, signatures, twins = {}, {}, {}      # parts of one name are compared only when there is a second one
    transfer = reader.Reader().WS().TransferReader()

    def classed(name, ref, kind):
        found = free_class(_slug(name, ref, kind), kind, taken)
        taken.add(found.casefold())
        return found

    def define(label, ref, scale, mirrored):
        """('part' | 'assembly', key) of one product of the file, written once however often it is used; None when nothing in it is a solid."""
        key = (label.Tag(), scale, mirrored)
        if key not in made:
            made[key] = assembly(label, ref, scale, mirrored) if tool.IsAssembly_s(label) else part(label, ref, scale, mirrored)
        elif made[key] is None:
            skipped[0] += loose(label)
        return made[key]

    def loose(label):
        """How many bodies without a solid a product holds (each copy counts)."""
        if not tool.IsAssembly_s(label):
            return 1
        total = 0
        for ref in _children(label):
            if tool.IsComponent_s(ref):
                target = TDF_Label()
                tool.GetReferredShape_s(ref, target)
                total += loose(target)
        return total

    def words(name, scale, mirrored, kind):
        if not mirrored and scale == 1.0:
            return name
        return (name or kind) + (' mirrored' if mirrored else '') + (f' scaled {scale:g}' if scale != 1.0 else '')

    @functools.lru_cache(maxsize=None)
    def own_mirror(tag):
        return mirror_move(tool.GetShape_s(at_tag[tag]))
    at_tag = {}

    def part(label, ref, scale, mirrored):
        shape = tool.GetShape_s(label)
        solids = _solid_count(shape)
        if solids == 0:
            skipped[0] += 1
            return None
        product = _name(label).strip()
        product = '' if product == '?' else product
        material = written_material(label)
        if product not in endings and len(dressed.get(plain_name(product, material).casefold(), ())) < 2:
            product = plain_name(product, material)
        definition = (_solid_name(transfer, shape) if name_source == 'solid' else '') or (real_ref(ref) if name_source == 'instance' else '') or product
        if mirrored:
            move = gp_Trsf()
            move.SetMirror(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(1, 0, 0)))
            shape = BRepBuilderAPI_Transform(shape, move, True).Shape()
        if scale != 1.0:
            move = gp_Trsf()
            move.SetScale(gp_Pnt(0, 0, 0), scale)
            shape = BRepBuilderAPI_Transform(shape, move, True).Shape()
        name = words(definition, scale, mirrored, 'Part')
        for slug in twins.get(name.casefold(), ()):      # written twice in the file under one name: one part file when the bodies are equal
            for one, body in ((slug, shapes[slug]), (None, shape)):
                if one not in signatures:
                    signatures[one] = signature(body)
            if same_part(signatures[slug], signatures[None]):
                del signatures[None]
                parts[slug]['equal'] = parts[slug].get('equal', 0) + 1
                return 'part', slug
        slug = classed(name, ref, 'Part')
        twins.setdefault(name.casefold(), []).append(slug)
        shapes[slug] = shape
        if None in signatures:
            signatures[slug] = signatures.pop(None)
        properties = GProp_GProps()
        volume_properties(shape, properties, volume_only=True)
        box = Bnd_Box()
        BRepBndLib.Add_s(shape, box)
        x0, y0, z0, x1, y1, z1 = bbox_limits(box)
        writer = STEPControl_Writer()
        Interface_Static.SetCVal_s('write.step.unit', 'MM')
        writer.Transfer(shape, STEPControl_AsIs)
        if writer.Write(str(out / f'{slug}.step')) != IFSelect_RetDone:
            raise SystemExit(f'The part {name or slug} could not be written')
        parts[slug] = {'name': name, 'product': product, 'file': f'{slug}.step', 'solids': solids, 'mirrored': mirrored, 'scale': scale, 'material': material or '',
                       'surfaces': TopExp_Explorer(shape, TopAbs_FACE, TopAbs_SOLID).More(), 'volume_mm3': round(properties.Mass(), 3),
                       'size_mm': [round(x1 - x0, 3), round(y1 - y0, 3), round(z1 - z0, 3)]}
        return 'part', slug

    def children_of(refs, scale, mirrored):
        around = variant_matrix(scale, mirrored)
        rows = []
        for ref in refs:
            target = TDF_Label()
            tool.GetReferredShape_s(ref, target)
            place, size, hand = split_place(around @ matrix_of(tool.GetLocation_s(ref).Transformation()))
            if hand and size == 1.0 and not tool.IsAssembly_s(target) and _solid_count(tool.GetShape_s(target)):
                at_tag[target.Tag()] = target
                turned = own_mirror(target.Tag())
                if turned is not None:
                    place, hand = place @ turned, False
            found = define(target, _name(ref), size, hand)
            if found:
                rows.append({'kind': found[0], 'key': found[1], 'ref': _name(ref), 'matrix': place[:3].tolist()})
        return rows

    def assembly(label, ref, scale, mirrored):
        rows = children_of([child for child in _children(label) if tool.IsComponent_s(child)], scale, mirrored)
        if not rows:
            return None
        product = _name(label).strip()
        product = '' if product == '?' else product
        name = words(product, scale, mirrored, 'Assembly')
        if len(rows) == 1 and numpy.allclose(rows[0]['matrix'], numpy.eye(4)[:3], atol=1e-9):
            only = (parts if rows[0]['kind'] == 'part' else assemblies)[rows[0]['key']]['name']
            if only.casefold() == name.casefold():      # a part wrapped in a group of its own name (older LOOM files, some translators)
                return rows[0]['kind'], rows[0]['key']
        for key, other in assemblies.items():      # the same assembly written twice in the file
            if other['name'] == name and len(other['children']) == len(rows) and all(
                    (a['kind'], a['key'], real_ref(a['ref'])) == (b['kind'], b['key'], real_ref(b['ref'])) and numpy.allclose(a['matrix'], b['matrix'], atol=1e-6)
                    for a, b in zip(other['children'], rows)):
                return 'assembly', key
        key = classed(name or 'Assembly', ref, 'Assembly')
        assemblies[key] = {'name': name, 'children': rows}
        return 'assembly', key

    tops = [label for label in _children(tool.BaseLabel()) if tool.IsFree_s(label)]
    rows, top_name = [], ''
    if len(tops) == 1 and tool.IsAssembly_s(tops[0]):
        rows = children_of([child for child in _children(tops[0]) if tool.IsComponent_s(child)], 1.0, False)
        top_name = _name(tops[0]).strip()
        if len(rows) == 1 and rows[0]['kind'] == 'assembly' and numpy.allclose(rows[0]['matrix'], numpy.eye(4)[:3], atol=1e-9) \
                and assemblies[rows[0]['key']]['name'].casefold() == top_name.casefold():      # the top written twice
            rows = assemblies.pop(rows[0]['key'])['children']
    else:
        for label in tops:      # a single part, or several products side by side
            found = define(label, '', 1.0, False)
            if found:
                rows.append({'kind': found[0], 'key': found[1], 'ref': '', 'matrix': numpy.eye(4)[:3].tolist()})
    instances = []

    def flat(children, around):
        for child in children:
            place = around @ numpy.vstack([numpy.array(child['matrix']), [0.0, 0.0, 0.0, 1.0]])
            if child['kind'] == 'part':
                instances.append({'part': child['key'], 'ref': child['ref'], 'matrix': place[:3].tolist()})
            else:
                flat(assemblies[child['key']]['children'], place)
    flat(rows, numpy.eye(4))
    (out / 'parts.json').write_text(json.dumps({'source': Path(source).name, 'name_source': name_source, 'parts': parts, 'assemblies': assemblies,
                                                'top': {'name': '' if top_name == '?' else top_name, 'children': rows}, 'instances': instances,
                                                'skipped_non_solid_instances': skipped[0]}, indent=1), encoding='utf-8')
    print(f'{len(parts)} parts, {len(assemblies)} sub-assemblies, {len(instances)} instances, {skipped[0]} non-solid instances skipped')


if __name__ == '__main__':
    main(*sys.argv[1:])
