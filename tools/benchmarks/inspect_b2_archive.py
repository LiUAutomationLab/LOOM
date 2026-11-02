"""Read only scalar metadata from the pinned official GH binary archive.

This narrow, hash-pinned static inspection is NOT a Grasshopper parser/solver.
It records GUIDs, names, panel text, group membership and source links so that
the Rhino capture adapter can validate exact objects rather than guess by name.
"""
import argparse
import re
import struct
import sys
import uuid
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from benchmark_b2_reference import REFERENCE, digest, read_json, write_json


def inspect(path):
    adapter = read_json(REFERENCE / 'grasshopper_adapter.json')
    if digest(path) != adapter['definition_sha256']:
        raise ValueError('This scalar inspector only supports the reviewed official B2 archive hash')
    data = zlib.decompress(Path(path).read_bytes(), -15)
    starts = []
    for match in re.finditer(b'\x06Object', data):
        index, item_count, chunk_count = struct.unpack_from('<iii', data, match.end())
        if 0 <= index < 150 and item_count == 2 and chunk_count == 1:
            starts.append((match.start(), index))
    if [i for _, i in starts] != list(range(50)):
        raise ValueError('Pinned archive object framing differs from the reviewed source')
    def string(blob, position):
        length, shift = 0, 0
        while True:
            byte = blob[position]
            position += 1
            length |= (byte & 127) << shift
            if byte < 128:
                break
            shift += 7
        return blob[position:position+length].decode('utf8')
    rows = []
    for i, (start, index) in enumerate(starts):
        blob = data[start:starts[i+1][0] if i+1 < len(starts) else len(data)]
        row = {'archive_index': index}
        for key in ['Name', 'NickName', 'UserText']:
            prefix = bytes([len(key)]) + key.encode() + b'\xff'*4 + struct.pack('<i', 10)
            position = blob.find(prefix)
            if position >= 0:
                row[key] = string(blob, position + len(prefix))
        for key, field in [('InstanceGuid', 'instance_ids'), ('ID', 'group_members'), ('Source', 'source_parameter_ids')]:
            values = []
            for match in re.finditer(re.escape(bytes([len(key)]) + key.encode()), blob):
                _, kind = struct.unpack_from('<ii', blob, match.end())
                if kind == 9:
                    values.append(str(uuid.UUID(bytes_le=blob[match.end()+8:match.end()+24])))
            if values:
                row[field] = values
        rows.append(row)
    return {'evidence_kind': 'STATIC_GH_ARCHIVE_METADATA_ONLY', 'executed': False,
            'definition_url': adapter['definition_url'], 'definition_sha256': digest(path), 'objects': rows}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('definition', type=Path)
    parser.add_argument('--output', type=Path, default=REFERENCE / 'source_inspection.json')
    args = parser.parse_args()
    result = inspect(args.definition)
    write_json(args.output, result)
    print('Static metadata only: ' + str(len(result['objects'])) + ' objects; GH executed = False')
