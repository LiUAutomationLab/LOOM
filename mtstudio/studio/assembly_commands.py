"""The commands on the parts of an assembly made for the gap audit of 2026-12-13, gathered for studio_commands: each module gives READ_COMMANDS
{id: (summary, parameters, f(root, payload))} and EDIT_COMMANDS {id: (summary, parameters, f(root, source, params))}. Edits get `source_path`."""
from mtstudio.studio import assembly_levels, block_part, fastener_fit, find_mates, in_place, in_place_links, inner_pose, mate_inside, layout_parts, mated_copies, missing_parts, new_part, open_parts, part_inputs, part_levels, part_links, part_snap, replace_part, tab_slot_parts

MODULES = (fastener_fit, part_snap, mated_copies, replace_part, new_part, block_part, assembly_levels, part_levels, missing_parts, tab_slot_parts, part_links, layout_parts, open_parts, part_inputs, inner_pose, find_mates, in_place, in_place_links, mate_inside)
READ_COMMANDS = {key: row for module in MODULES for key, row in module.READ_COMMANDS.items()}      # mates_of: see the end


def reference_of(source: str, mesh: str) -> str:
    """The body of the file a mesh of the 3D view shows: `geometry_mt_outputs.subA[0]` -> `constrain_1.solids[0]`."""
    import re
    from mtstudio.studio.assembly_levels import outputs_in
    name, _, index = str(mesh).rsplit('.', 1)[-1].partition('[')
    found = next((row for row in outputs_in(source) if row[3] == name), None)
    if not found:
        raise ValueError('That is not a body of this assembly: click one of its parts')
    return f'{found[4]}.{found[5]}' + (f'[{int(index.rstrip("]"))}]' if index and re.fullmatch(r'\d+\]', index) else '')


MATES = {'component.copy_mated', 'component.every_hole', 'component.replace', 'component.repick', 'component.make_subassembly', 'component.dissolve',
         'component.move_level', 'component.save_out', 'component.mates_of'}      # they rewrite mates: they get them in the long form (mates_both_ways)

BOTH_CLICKED = {'component.reach'}      # it finds the bodies of its two clicks itself


NAMES_STAY = {'component.make_subassembly': 'parts', 'component.dissolve': 'moved'}      # the faces their parts keep by name at the other level


def _long_mates(command, names_stay=''):
    def run(root, source, params):
        from mtstudio.studio.mates_both_ways import closed, opened
        from mtstudio.studio.mate_line_text import lines_of
        params = {**params, 'lines': {name: row['mate_line']['how'] for name, row in lines_of(source).items()}}
        changed, message, extra = command(root, opened(source, root, str(params.get('source_path') or ''), names_stay), params)
        return closed(root, str(params.get('source_path') or ''), source, changed), message, extra
    return run


def _long_read(command):
    def run(root, payload):
        from mtstudio.studio.mates_both_ways import opened
        return command(root, {**payload, 'source': opened(payload['source'], root, str(payload.get('source_path') or ''))})
    return run


def _clicked(command):
    """A command that also takes the body clicked as the mesh of the 3D view (`mesh`) where it takes `parent`."""
    def run(root, source, params):
        named = lambda row: {**{key: value for key, value in row.items() if key != 'mesh'}, 'parent': reference_of(source, row['mesh'])} if isinstance(row, dict) and row.get('mesh') else row
        if isinstance(params.get('targets'), dict):
            params = {**params, 'targets': {key: named(row) for key, row in params['targets'].items()}}
        return command(root, source, named(params))
    return run


EDIT_COMMANDS = {key: (*row[:2], row[2] if key in BOTH_CLICKED else _clicked(_long_mates(row[2], NAMES_STAY.get(key, '')) if key in MATES else row[2])) for module in MODULES for key, row in module.EDIT_COMMANDS.items()}
READ_COMMANDS['component.mates_of'] = (*READ_COMMANDS['component.mates_of'][:2], _long_read(READ_COMMANDS['component.mates_of'][2]))
