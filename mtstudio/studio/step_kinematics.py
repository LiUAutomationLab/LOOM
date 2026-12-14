"""Index Part 21 joint topology without discarding vendor-specific pair data."""
import mmap
import re


# Ignore STEP comments and literals when identifying entity types and references.
_token = rb"'(?:[^']|'')*'|/\*[\s\S]*?\*/"
_record = re.compile(rb"(?:%s)|#(\d+)\s*=\s*((?:(?:%s)|[^;'/]|/(?!\*))*);" % (_token, _token))
_component = re.compile(rb"\b([A-Z][A-Z_0-9]*)\s*\(")
_ref = re.compile(rb"#(\d+)")
_string = re.compile(rb"'((?:[^']|'')*)'")


def read_joints(path):
    links, joints, pairs = {}, {}, []
    with open(path, 'rb') as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        if data.find(b'KINEMATIC_JOINT') < 0:
            return []
        for match in _record.finditer(data):
            if not match[1]:
                continue
            identifier, body = int(match[1]), match[2]
            if b'KINEMATIC_' not in body and b'_PAIR' not in body:
                continue
            fields = re.sub(_token, b' ', body)
            types = [name.decode('ascii') for name in _component.findall(fields)]
            refs = [int(value) for value in _ref.findall(fields)]
            quoted = _string.search(body)
            name = quoted[1].decode('latin-1').replace("''", "'") if quoted else ''
            if 'KINEMATIC_LINK' in types:
                links[identifier] = name
            if 'KINEMATIC_JOINT' in types:
                joints[identifier] = dict(id=identifier, name=name, link_ids=refs[:2], pairs=[])
            pair_types = [kind for kind in types if kind.endswith(('_PAIR', '_PAIR_WITH_RANGE'))]
            if pair_types:
                pairs.append((refs, dict(id=identifier, types=pair_types, definition=body.decode('latin-1'))))
    for refs, pair in pairs:
        for ref in refs:
            if ref in joints:
                joints[ref]['pairs'].append(pair)
    for joint in joints.values():
        joint['links'] = [links.get(ref) or f'#{ref}' for ref in joint['link_ids']]
    return list(joints.values())
