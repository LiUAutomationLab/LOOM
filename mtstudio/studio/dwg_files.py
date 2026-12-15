"""A DWG drawing read through LibreDWG's dwg2dxf (gap audit SK-121). LOOM has no DWG reader of its own: the program is the person's own install, run as a
separate program on a copy of the file, and what comes back is the DXF that LOOM does read. LibreDWG is GPL-3.0, so it is never shipped with LOOM."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

MAX_BYTES, SECONDS = 100_000_000, 120
HOW = ('Open it in the program it was made with, choose File > Save As (or Export) and take DXF as the file type, then choose that file here. '
       'Or get LibreDWG (free, gnu.org/software/libredwg) and unpack it in ' + ('C:/Apps/LibreDWG' if os.name == 'nt' else '~/.mt-studio/libredwg') + ': LOOM then reads DWG files through it.')
MISSING = 'LOOM reads a DWG file through LibreDWG, which is not on this computer. ' + HOW

# where a LibreDWG zip is unpacked; a managed PC may allow programs in some folders only (C:/Apps)
FOLDERS = [Path.home() / '.mt-studio' / 'libredwg', *([Path('C:/Apps/LibreDWG'), Path('C:/Program Files/LibreDWG')] if os.name == 'nt' else [])]


def program() -> str:
    """dwg2dxf: the one MT_DWG2DXF names, the one on the PATH, or the one unpacked in a LibreDWG folder. '' when there is none."""
    named = os.environ.get('MT_DWG2DXF')
    if named is not None:
        return named
    name = 'dwg2dxf.exe' if os.name == 'nt' else 'dwg2dxf'
    kept = (folder / name for folder in FOLDERS)
    return shutil.which('dwg2dxf') or next((str(file) for file in kept if file.is_file()), '')


def to_dxf(data: bytes) -> bytes:
    """The drawing as DXF. ValueError says what to do when it cannot be read."""
    if not data or len(data) > MAX_BYTES:
        raise ValueError('The DWG file is empty or larger than 100 MB')
    if not (data[:2] == b'AC' and data[2:6].isdigit()):
        raise ValueError('This is not a DWG drawing, whatever its name says')
    tool = program()
    if not tool:
        raise ValueError(MISSING)
    with tempfile.TemporaryDirectory(prefix='mt-dwg-') as folder:
        source, target = Path(folder) / 'drawing.dwg', Path(folder) / 'drawing.dxf'
        source.write_bytes(data)
        try:
            subprocess.run([tool, '-y', '-o', str(target), str(source)], cwd=folder, stdin=subprocess.DEVNULL, capture_output=True, timeout=SECONDS,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except subprocess.TimeoutExpired:
            raise ValueError(f'LibreDWG did not finish this drawing in {SECONDS} seconds. ' + HOW.split(' Or get')[0]) from None
        except OSError as error:
            raise ValueError(f'LibreDWG could not be started ({error.strerror or error}). ' + HOW.split(' Or get')[0]) from None
        out = target.read_bytes() if target.is_file() else b''      # it warns, and ends with an error code, about things it leaves out: the file is what counts
    if b'ENTITIES' not in out or b'EOF' not in out[-64:]:
        raise ValueError('LibreDWG could not read this drawing. ' + HOW.split(' Or get')[0])
    return out
