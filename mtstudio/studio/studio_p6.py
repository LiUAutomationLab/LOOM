"""P6 server side: the rules dialogs (sheet metal and plastic rules), file links of a model (update, break) and the hand-off to a slicer.

Routes (studio_server sends /api/p6/* here):
    GET  /api/p6/rules?pack=sheet_rules|plastic_rules|frame_profiles|shop   built-in and user rules (or shop profiles) with the fields the dialog edits
    POST /api/p6/rules/save {pack, name, values}           add or change a rule in User Library/Specs/<pack>.json (a built-in name is overridden there)
    POST /api/p6/rules/delete {pack, name}                 remove a user rule (a built-in one comes back)
    POST /api/p6/links {source_path, source}               every file the model reads (STEP, DXF, Gerber, drills, placement), with its state
    POST /api/p6/links/break {source_path, source, module} the module's file copied beside the model and the module pointed at the copy
    POST /api/p6/files {source_path, drawings}             every file the model reads, for Pack and go (the zip is the export format `pack`)
    POST /api/p6/files/used {source_path}                  the files that use this one, and what uses those
    POST /api/p6/files/copy {source_path, name, parts, project}   Copy design: the ticked parts become new files
    POST /api/p6/files/parts {source_path}                 an assembly's parts and which the window opens with
    POST /api/p6/files/open {source_path, only, page}      open it with only those parts (kept in the file)
    POST /api/p6/slicer {source_path}                      the model as 3MF in output/slicer, opened in the slicer found on this machine
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

FIELDS = {
    'sheet_rules': [('material', 'text', None, None), ('thickness', 'mm', 0.05, 50), ('bendRadius', 'mm', 0.0, 500), ('kFactor', 'ratio', 0.0, 1.0),
                    ('minBendRatio', 'ratio', 0.0, 20), ('reliefWidth', 'mm', 0, 100), ('reliefDepth', 'mm', 0, 500),
                    ('cornerReliefSize', 'mm', 0, 100), ('cornerReliefShape', 'text', None, None),
                    ('hemGap', 'mm', 0.01, 100), ('flangeGap', 'mm', 0, 10), ('angleDisplay', 'text', None, None), ('note', 'text', None, None),
                    ('gauge', 'text', None, None), ('radii', 'mm list', 0.0, 500),      # audit SM-007: a gauge name and the radii the tools bend
                    ('minFlangeRatio', 'ratio', 0.1, 50), ('holeBendRatio', 'ratio', 0.0, 50), ('minHoleRatio', 'ratio', 0.1, 20)],      # SM-015: Sheet check thresholds
    'plastic_rules': [('wall_min', 'mm', 0.05, 50), ('wall_max', 'mm', 0.05, 100), ('draft_min', 'deg', 0.0, 30), ('junction_ratio', 'ratio', 1.0, 5.0),
                      ('rib_ratio', 'ratio', 0.05, 2.0), ('pull', 'vector', None, None), ('material', 'text', None, None),
                      ('nominalRadius', 'mm', 0, 500), ('clearance', 'mm', 0, 500), ('knifeEdge', 'mm', 0, 500),
                      ('revealHeight', 'mm', 0, 500), ('note', 'text', None, None)],
    # the sizes of Structural member (audit TR-016, TR-018); outline: the corners of an own section, x y after x y
    'frame_profiles': [('profile', 'text', None, None), ('width', 'mm', 0.5, 2000), ('height', 'mm', 0.5, 2000), ('wall', 'mm', 0, 100), ('flange', 'mm', 0, 100),
                       ('rootRadius', 'mm', 0, 100), ('toeRadius', 'mm', 0, 100), ('cornerRadius', 'mm', 0, 100), ('outline', 'mm points', None, None), ('standard', 'text', None, None)],
    # the shop profile the cost, nest, cut plan, kerf DXF and G-code use (audit PRD-013, P2): Production > Shop
    'shop': [('label', 'text', None, None), ('currency', 'text', None, None), ('usd_rate', 'ratio', 0.0001, 100000), ('quantity', 'count', 1, 10000000),
             ('material_per_kg', 'money', 0, 100000), ('laser_per_m', 'money', 0, 10000), ('pierce', 'money', 0, 1000), ('bend', 'money', 0, 1000),
             ('weld_per_m', 'money', 0, 10000), ('saw_cut', 'money', 0, 1000), ('machining_per_h', 'money', 0, 10000), ('removal_cm3_min', 'cm3/min', 0.01, 10000),
             ('hole_min', 'money', 0, 1000), ('print_per_h', 'money', 0, 10000), ('print_cm3_h', 'cm3/h', 0.01, 100000), ('support_share', 'ratio', 0, 5),
             ('moulding_per_h', 'money', 0, 10000), ('mould_tool', 'money', 0, 100000000), ('mould_from_quantity', 'count', 1, 100000000), ('runner_share', 'ratio', 0, 5),
             ('overhead', 'ratio', 0, 10), ('kerf_mm', 'mm', 0, 20), ('saw_kerf_mm', 'mm', 0, 50), ('sheet_mm', 'mm list', 10, 100000), ('bar_mm', 'mm', 100, 100000),
             ('sheet_max_mm', 'mm', 0, 500), ('laser_max_mm', 'mm', 0, 500), ('laser_wood_max_mm', 'mm', 0, 500), ('waterjet_max_mm', 'mm', 0, 1000),      # what the choices of a process go by
             ('punch_tools_mm', 'mm list', 0.1, 500), ('punch_max_mm', 'mm', 0, 50), ('punch_least_hole', 'ratio', 0, 10), ('punch_from_holes', 'count', 0, 100000000),
             ('max_rpm', 'rpm', 100, 200000), ('note', 'text', None, None)],
}
REQUIRED = {'sheet_rules': ('material', 'thickness', 'bendRadius', 'kFactor'), 'plastic_rules': ('wall_min', 'wall_max', 'draft_min', 'pull'), 'frame_profiles': (), 'shop': ()}
RULE_CHOICES = {'cornerReliefShape': ['notch', 'round', 'rectangular', 'tear'], 'angleDisplay': ['bend', 'included'], 'profile': ['SHS', 'RHS', 'CHS', 'angle', 'channel', 'I', 'T', 'flat']}


def _pack_name(pack):
    if pack not in FIELDS:
        raise ValueError('pack must be sheet_rules, plastic_rules, frame_profiles or shop')
    return pack + '.json'


def _user_file(pack):
    from mtstudio.kernel import geometry_specs
    return Path(geometry_specs.USER_SPECS) / _pack_name(pack)


def _read(path):
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except ValueError as error:
        raise ValueError(f'{path.name} is not valid JSON: {error}')
    return data if isinstance(data, dict) else {}


def rules(pack):
    """The rules the dialog shows: each with where it comes from (built-in, user, or user over a built-in) and its values."""
    from mtstudio.kernel import geometry_specs
    built_in = _read(Path(geometry_specs.SPECS) / _pack_name(pack))
    user = _read(_user_file(pack))
    rows = []
    for name in [*built_in, *[n for n in user if n not in built_in]]:
        source = 'user' if name not in built_in else 'changed' if name in user else 'built-in'
        rows.append({'name': name, 'source': source, 'values': {**built_in.get(name, {}), **user.get(name, {})}})
    return {'pack': pack, 'fields': [{'name': n, 'unit': u, 'min': lo, 'max': hi, 'choices': RULE_CHOICES.get(n)} for n, u, lo, hi in FIELDS[pack]], 'rules': rows,
            'file': f'User Library/Specs/{_pack_name(pack)}'}


def _clean(pack, values):
    from mtstudio.kernel import materials
    clean = {}
    for name, unit, low, high in FIELDS[pack]:
        value = values.get(name)
        if value in (None, ''):
            if name in REQUIRED[pack]:
                raise ValueError(f'{name} is needed')
            continue
        if unit == 'text':
            clean[name] = str(value).strip()[:200]
            if name in RULE_CHOICES and clean[name] not in RULE_CHOICES[name]:
                raise ValueError(f"{name} must be one of {', '.join(RULE_CHOICES[name])}")
            continue
        if unit == 'mm list':      # several numbers, e.g. "1.6 3.2" or [1.6, 3.2]
            parts = value if isinstance(value, list) else [part for part in re.split(r'[\s,;]+', str(value).strip()) if part]
            try:
                numbers = [float(c) for c in parts]
            except (TypeError, ValueError):
                raise ValueError(f'{name} must be numbers in mm, for example 1.6 3.2')
            if not numbers or any(not low <= number <= high for number in numbers):
                raise ValueError(f'{name} must be numbers from {low:g} to {high:g} mm')
            clean[name] = numbers
            continue
        if unit == 'mm points':      # x y pairs: 0 0, 40 0, 40 5 ... (or the list of pairs the file holds)
            try:
                flat = [float(c) for c in (re.split(r'[\s,;]+', re.sub(r'[\[\]()]', ' ', str(value)).strip()))]
            except (TypeError, ValueError):
                raise ValueError(f'{name} must be the corners as numbers in mm, for example 0 0, 40 0, 40 5, 0 5')
            if len(flat) < 6 or len(flat) % 2:
                raise ValueError(f'{name} needs an x and a y for at least three corners')
            clean[name] = [flat[k:k + 2] for k in range(0, len(flat), 2)]
            continue
        if unit == 'vector':
            parts = value if isinstance(value, list) else re.split(r'[\s,]+', str(value).strip())
            try:
                vector = [float(c) for c in parts]
            except (TypeError, ValueError):
                raise ValueError(f'{name} must be three numbers, for example 0 0 1')
            if len(vector) != 3 or not any(vector):
                raise ValueError(f'{name} must be three numbers that are not all zero')
            clean[name] = vector
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise ValueError(f'{name} must be a number')
        if not low <= number <= high:
            raise ValueError(f'{name} must be from {low:g} to {high:g} {unit}')
        clean[name] = number
    if 'material' in clean:
        materials.get(clean['material'])   # an unknown material is refused with the list of known ones
    if pack == 'frame_profiles':
        from mtstudio.kernel.geometry_frame_sections import _checked, drawn_section
        row = _checked('this one', clean)      # a size that cannot be drawn is refused here, not in the next model that uses it
        if row['profile'] == 'custom':
            drawn_section(row)
    if pack == 'shop' and 'sheet_mm' in clean and len(clean['sheet_mm']) != 2:
        raise ValueError('sheet_mm must be two numbers: width and length of the stock sheet, for example 1250 2500')
    if pack == 'plastic_rules' and clean['wall_max'] < clean['wall_min']:
        raise ValueError('wall_max must not be under wall_min')
    return clean


def _name(name):
    text = ' '.join(str(name or '').split())
    if not text or len(text) > 60 or '"' in text:
        raise ValueError('A rule needs a name of 1 to 60 characters, without quotes')
    return text


def save_rule(pack, name, values):
    name = _name(name)
    path = _user_file(pack)
    user = _read(path)
    if pack == 'frame_profiles' and (user.get(name) or {}).get('holes') and (values or {}).get('outline'):
        user[name] = {**_clean(pack, values), 'holes': user[name]['holes']}      # the dialog shows no holes: they stay as the file has them
    elif pack == 'shop':      # the set-up costs and the DXF layer map are not flat fields: they stay as the file has them
        user[name] = {**{k: v for k, v in (user.get(name) or {}).items() if k in ('setup', 'dxf_layers')}, **_clean(pack, values or {})}
    else:
        user[name] = _clean(pack, values or {})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(user, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    return {**rules(pack), 'done': f'Saved the rule {name}'}


def delete_rule(pack, name):
    name = _name(name)
    path = _user_file(pack)
    user = _read(path)
    if name not in user:
        raise ValueError(f'{name} is a built-in rule: it can be changed (saved as your own) but not deleted')
    del user[name]
    path.write_text(json.dumps(user, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    return {**rules(pack), 'done': f'Deleted the rule {name}'}


# ---------------------------------------------------------------- file links
LINK_INPUTS = ('path', 'drills', 'placement')


def _literal(text):
    found = re.fullmatch(r'\s*"((?:[^"\\]|\\.)*)"\s*', str(text or ''))
    return found[1] if found else None


def links(root, source_path, source):
    """Every file the model reads by a path in the library: which module and input, whether it is there, its size, a fingerprint and whether it changed
    after the model file was last saved (the model rebuilds from it then: Update links)."""
    from mtstudio.studio.studio_commands import list_modules
    root = Path(root)
    model = root / source_path
    saved = model.stat().st_mtime if model.is_file() else None
    rows = []
    for module in list_modules(source):
        for port, text in (module.get('bindings') or {}).items():
            relative = _literal(text) if port in LINK_INPUTS else None
            if not relative:
                continue
            path = root / relative
            row = {'module': module['name'], 'class': module['class'], 'input': port, 'path': relative, 'exists': path.is_file()}
            if path.is_file():
                data = path.read_bytes()
                stat = path.stat()
                row.update(size=stat.st_size, sha=hashlib.sha256(data).hexdigest()[:16], newer=bool(saved and stat.st_mtime > saved),
                           frozen=bool(re.search(r'\.v[0-9a-f]{8}\.[^.]+$', relative)))
            rows.append(row)
    return {'links': rows, 'changed': sum(1 for row in rows if row.get('newer')), 'missing': sum(1 for row in rows if not row['exists'])}


def break_link(root, source_path, source, module, port='path'):
    """Copy the file a module reads to a frozen copy beside the model (name.v<8 hex of its content>.ext) and point the module at it, so later changes to
    the original no longer reach this model. Returns the new source for the editor (one undo step)."""
    from mtstudio.studio.studio_commands import edit_module, list_modules
    root = Path(root)
    row = next((m for m in list_modules(source) if m['name'] == module), None)
    if row is None:
        raise ValueError(f'No module called {module}')
    relative = _literal((row.get('bindings') or {}).get(port))
    if not relative:
        raise ValueError(f'{module} reads no file through {port}')
    original = root / relative
    if not original.is_file():
        raise ValueError(f'The linked file is missing: {relative}')
    data = original.read_bytes()
    folder = (root / source_path).parent
    frozen = folder / f'{original.stem}.v{hashlib.sha256(data).hexdigest()[:8]}{original.suffix}'
    if not frozen.exists():
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original, frozen)
    target = frozen.relative_to(root).as_posix()
    changed, _, _ = edit_module(root, source, {'name': module, 'bindings': {port: json.dumps(target)}})
    return {'source': changed, 'path': target, 'done': f'{module} now reads its own copy {frozen.name}; changes to {original.name} no longer reach it'}


# ---------------------------------------------------------------- slicer
SLICERS = (('PrusaSlicer', 'prusa-slicer'), ('PrusaSlicer', 'prusa-slicer-console'), ('OrcaSlicer', 'orca-slicer'), ('Bambu Studio', 'bambu-studio'),
           ('Cura', 'UltiMaker-Cura'), ('Cura', 'cura'))
WINDOWS_SLICERS = (('PrusaSlicer', r'Prusa3D\PrusaSlicer\prusa-slicer.exe'), ('OrcaSlicer', r'OrcaSlicer\orca-slicer.exe'), ('Bambu Studio', r'Bambu Studio\bambu-studio.exe'))


def find_slicers():
    """Every slicer on this machine, [(name, executable)] in the order find_slicer prefers them (MT_SLICER first), one per name."""
    found, seen = [], set()

    def add(name, path):
        if name not in seen:
            seen.add(name)
            found.append((name, path))
    chosen = os.environ.get('MT_SLICER')
    if chosen and Path(chosen).is_file():
        add(Path(chosen).stem, chosen)
    for name, command in SLICERS:
        path = shutil.which(command)
        if path:
            add(name, path)
    for base in filter(None, (os.environ.get('ProgramFiles'), os.environ.get('ProgramFiles(x86)'))):
        for name, relative in WINDOWS_SLICERS:
            if (Path(base) / relative).is_file():
                add(name, str(Path(base) / relative))
        for folder in Path(base).glob('UltiMaker Cura*'):
            exe = folder / 'UltiMaker-Cura.exe'
            if exe.is_file():
                add('Cura', str(exe))
    return found


def find_slicer(name=None):
    """(name, executable) of a slicer on this machine, or None: the one called `name` when given (None when it is not installed), else the
    first found. MT_SLICER names one explicitly."""
    for found in find_slicers():
        if name is None or found[0].lower() == str(name).lower():
            return found
    return None


SLICER_FORMATS = ('3mf', 'stl')
SLICE_SECONDS = 180


def _console(executable):
    """PrusaSlicer's console build beside its window build, when there is one: it slices without opening a window and writes to stdout."""
    path = Path(executable)
    console = path.with_name(path.stem.replace('-console', '') + '-console' + path.suffix)
    return str(console) if console.is_file() else str(path)


def read_gcode_figures(text):
    """{time_s, filament_g, filament_mm, layers} from the comments a slicer writes in its G-code: PrusaSlicer ('; estimated printing time (normal
    mode) = 1h 2m 3s', '; filament used [g] = 12.34') and OrcaSlicer / Bambu Studio ('; model printing time: 1h 2m 3s; total estimated time: ...',
    '; total filament weight [g] : 12.34'). A figure the G-code does not give is None."""
    def seconds(words):
        total, found = 0.0, False
        for amount, unit in re.findall(r'([0-9.]+)\s*([dhms])', words):
            total += float(amount) * {'d': 86400, 'h': 3600, 'm': 60, 's': 1}[unit]
            found = True
        return total if found else None
    figures = {'time_s': None, 'filament_g': None, 'filament_mm': None, 'filament_cm3': None, 'layers': None}
    changes, density = 0, None
    for line in text.splitlines():
        if line.startswith(';LAYER_CHANGE'):
            changes += 1
            continue
        if line.startswith('; filament_density ='):     # 0 in PrusaSlicer's default filament: its grams are then 0, not a weight
            numbers = re.findall(r'[0-9.]+', line.split('=', 1)[1])
            density = float(numbers[0]) if numbers else None
            continue
        low = line.lower()
        if figures['time_s'] is None and ('estimated printing time (normal mode)' in low or 'total estimated time' in low or 'model printing time' in low):
            part = low.split('total estimated time')[-1] if 'total estimated time' in low else low.split('=', 1)[-1].split(':', 1)[-1]
            figures['time_s'] = seconds(part)
        elif figures['filament_g'] is None and re.search(r'(total )?filament (used|weight) \[g\]', low):
            value = re.findall(r'[0-9.]+', low.split('[g]', 1)[-1])
            figures['filament_g'] = sum(float(v) for v in value) if value else None
        elif figures['filament_cm3'] is None and re.search(r'filament used \[cm3\]', low):
            value = re.findall(r'[0-9.]+', low.split('[cm3]', 1)[-1])
            figures['filament_cm3'] = sum(float(v) for v in value) if value else None
        elif figures['filament_mm'] is None and re.search(r'filament used \[mm\]', low):
            value = re.findall(r'[0-9.]+', low.split('[mm]', 1)[-1])
            figures['filament_mm'] = sum(float(v) for v in value) if value else None
        elif re.match(r';\s*(total layers count|total layer number)', low):
            value = re.findall(r'[0-9]+', low)
            figures['layers'] = int(value[-1]) if value else None
    if figures['layers'] is None and changes:
        figures['layers'] = changes
    if density == 0 and not figures['filament_g']:
        figures['filament_g'] = None      # the profile has no filament density: the page weighs the cm3 with the part's material instead
    return figures


def slice_model(root, source_path, slicer=None, run=None):
    """Slice the model with the slicer on this machine, from its command line, and read the real print time and filament from the G-code
    (Production audit PRD-022; the PrusaSlicer, OrcaSlicer and Bambu Studio command lines, with their default settings unless MT_SLICER_CONFIG names a
    PrusaSlicer .ini or an Orca/Bambu settings file). `run` stands in for subprocess.run in tests."""
    import subprocess
    found = find_slicer(slicer)
    if found is None:
        raise ValueError('No slicer that slices from the command line was found: install PrusaSlicer (winget install Prusa3D.PrusaSlicer) or OrcaSlicer, or set MT_SLICER')
    name, executable = found
    if name == 'Cura':
        raise ValueError('Cura has no command line for slicing here: use PrusaSlicer or OrcaSlicer, or open the file in Cura')
    sent = send_to_slicer(root, source_path, launch=False, slicer=name, fmt='3mf')
    model = Path(sent['file'])
    gcode = model.with_suffix('.gcode')
    config = os.environ.get('MT_SLICER_CONFIG')
    if name == 'PrusaSlicer':
        command = [_console(executable), '--export-gcode', *(['--load', config] if config else []), '--output', str(gcode), str(model)]
    else:   # OrcaSlicer and Bambu Studio: --slice 0 slices every plate into --outputdir
        command = [executable, '--slice', '0', *(['--load-settings', config] if config else []), '--outputdir', str(model.parent), str(model)]
    try:
        done = (run or subprocess.run)(command, capture_output=True, text=True, timeout=SLICE_SECONDS)
    except subprocess.TimeoutExpired:
        raise ValueError(f'{name} took over {SLICE_SECONDS} s to slice: open the file in it instead')
    if name != 'PrusaSlicer':
        made = sorted(model.parent.glob('*.gcode'), key=lambda f: f.stat().st_mtime)
        gcode = made[-1] if made else gcode
    if not gcode.is_file():
        said = ' '.join(((getattr(done, 'stderr', '') or '') + ' ' + (getattr(done, 'stdout', '') or '')).split())[-300:]
        raise ValueError(f'{name} wrote no G-code' + (f': {said}' if said else ''))
    figures = read_gcode_figures(gcode.read_text(encoding='utf-8', errors='ignore'))
    return {**figures, 'slicer': name, 'gcode': str(gcode), 'settings': config or f'{name} defaults',
            'done': f'{name} sliced {model.name}' + (f': {figures["time_s"] / 3600:.1f} h' if figures['time_s'] else '') + (f', {figures["filament_g"]:.0f} g of filament' if figures['filament_g'] else '')}


def send_to_slicer(root, source_path, launch=True, slicer=None, fmt='3mf'):
    """Write the model as 3MF (or binary STL: fmt 'stl') to output/slicer/<name>.<fmt> and open it in the slicer (the one named `slicer`, else
    the first found), if there is one. The page downloads the file otherwise."""
    from mtstudio.kernel.geometry_export import export_model
    fmt = str(fmt or '3mf').lower()
    if fmt not in SLICER_FORMATS:
        raise ValueError('The slicer file must be 3mf or stl')
    data, filename, _, skipped, warnings = export_model(root, source_path, '3mf' if fmt == '3mf' else 'stlbinary')
    folder = Path(__file__).resolve().parents[2] / 'output' / 'slicer'
    folder.mkdir(parents=True, exist_ok=True)
    from datetime import datetime
    stem, dot, suffix = filename.rpartition('.')
    target = folder / f'{stem}-{datetime.now():%Y%m%d-%H%M%S}.{suffix}'   # each send its own file: a second send (or another person's) never overwrites the one open in the slicer
    target.write_bytes(data)
    for stale in sorted(folder.glob('*.*'), key=lambda f: f.stat().st_mtime)[:-20]:   # keep the last 20 sends
        try:
            stale.unlink()
        except OSError:
            pass
    wanted = slicer
    slicer = find_slicer(wanted or None) if launch else None
    if launch and wanted and slicer is None:
        warnings = [*warnings, f'{wanted} is not installed on this machine']
    if slicer:
        subprocess.Popen([slicer[1], str(target)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return {'file': str(target), 'slicer': slicer[0] if slicer else None, 'skipped': skipped, 'warnings': warnings,
            'done': f'Opened {filename} in {slicer[0]}' if slicer else (f'No slicer found on this machine (PrusaSlicer, OrcaSlicer, Bambu Studio, Cura or MT_SLICER): download {filename} and open it in yours' if launch else f'Download {filename} and open it in your slicer')}


def handle_get(root, path, query):
    if path == '/api/p6/rules':
        return rules(query.get('pack', 'sheet_rules'))
    if path == '/api/p6/slicers':     # the slicers found on this machine, for the Send to slicer choice
        return {'slicers': [name for name, _ in find_slicers()], 'formats': list(SLICER_FORMATS)}
    if path == '/api/p6/harness/types':      # the cable types for the wire table of a harness
        from mtstudio.studio import harness_import
        return harness_import.types_listing()
    raise KeyError(path)


def handle_post(root, path, payload):
    if path == '/api/p6/slice':       # the real print time and filament from the slicer's command line (Production audit PRD-022)
        return slice_model(root, payload['source_path'], payload.get('slicer') or None)
    if path == '/api/p6/rules/save':
        return save_rule(payload.get('pack'), payload.get('name'), payload.get('values'))
    if path == '/api/p6/rules/delete':
        return delete_rule(payload.get('pack'), payload.get('name'))
    if path == '/api/p6/harness/read':       # a from-to table or a KBL file as harness rows
        from mtstudio.studio import harness_import
        return harness_import.read_posted(payload)
    if path == '/api/p6/pipes/lines':        # the line list of a P&ID beside the model, and what differs (TR-115)
        from mtstudio.studio import line_list
        return line_list.posted(root, payload)
    if path == '/api/p6/build/choose':       # Production > Build: the process a person picked, into the part's MT code
        from mtstudio.studio import process_choice
        return process_choice.choose(root, payload)
    if path == '/api/p6/build/move':         # Production > Build > Work steps: a step up or down, kept in the assembly's descriptor
        from mtstudio.studio import build_order
        return build_order.move(root, payload)
    if path == '/api/p6/build/undo':
        from mtstudio.studio import process_choice
        return process_choice.undo(root, payload)
    if path == '/api/p6/links':
        return links(root, payload['source_path'], payload['source'])
    if path == '/api/p6/links/break':
        return break_link(root, payload['source_path'], payload['source'], payload.get('module'), payload.get('input') or 'path')
    if path.startswith('/api/p6/files'):
        from mtstudio.studio import model_files, open_parts
        if path == '/api/p6/files/parts':
            return open_parts.parts_of(root, payload['source_path'])
        if path == '/api/p6/files/open':
            return open_parts.open_only(root, payload['source_path'], payload.get('only'), str(payload.get('page') or ''))
        if path == '/api/p6/files':
            return model_files.files_of(root, payload['source_path'], drawings=bool(payload.get('drawings')))
        if path == '/api/p6/files/used':
            return model_files.used_in(root, payload['source_path'])
        if path == '/api/p6/files/copy':
            return model_files.copy_design(root, payload['source_path'], str(payload.get('name') or ''), payload.get('parts'), payload.get('project') or None)
    if path == '/api/p6/slicer':
        return send_to_slicer(root, payload['source_path'], payload.get('launch', True) is not False, payload.get('slicer') or None, payload.get('format') or '3mf')
    raise KeyError(path)
