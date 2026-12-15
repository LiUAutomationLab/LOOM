"""A drawing of the model as it stood after one step (gap audit TR-043, 2026-12-14).

A welded frame has three shop drawings: the parts as prepared, the frame as welded and the frame as machined. SolidWorks keeps the last two as
configurations ("As Welded", "As Machined"). Here the drawing says it: `part { after "weldSeam"; }` draws the model with the steps up to and
with that one, as the roll-back bar shows it (history.upto). The model file does not change, and a drawing without the line is as before.
"""
from __future__ import annotations

import re
from pathlib import Path


def stage_source(root, subject_path: str, after: str) -> str:
    """The text of the model with the steps after `after` left out; refuses a step the saved model does not have."""
    from mtstudio.studio.studio_commands import list_modules
    from mtstudio.studio.studio_history_replay import history_upto
    source = (Path(root) / subject_path).read_text(encoding='utf-8-sig')
    rows = [row for row in list_modules(source) if row['name'] == after]
    if not rows:
        raise ValueError(f"The drawing shows {Path(subject_path).stem} after the step '{after}', and the saved model has no step of that name. It was renamed or removed: "
                         f'write its new name in part {{ after "..."; }}, or save the model first')
    if rows[0]['suppressed']:
        raise ValueError(f"The step '{after}' of {Path(subject_path).stem} is suppressed, so there is no model after it to draw")
    return history_upto(root, source, {'name': after})['replay_source']


def subject_meshes(root, subject_path: str, parsed: dict):
    """(meshes, warnings) of what the drawing draws: the model as saved, or as it stood after the step the drawing names."""
    from mtstudio.kernel.geometry_export import evaluated_meshes, with_part_files
    after = parsed.get('part', {}).get('after')
    meshes, warnings = evaluated_meshes(root, subject_path, stage_source(root, subject_path, after)) if after else evaluated_meshes(root, subject_path)
    return with_part_files(meshes, root), warnings      # marked as for the parts list, so its balloons carry the same numbers


def staged_drawing(source: str, stem: str, after: str) -> str:
    """The text of a new drawing made into one of the model after `after`: the line in `part`, and its title and number say the step."""
    from mtstudio.studio.studio_drawings import set_block_field
    source = set_block_field(source, 'part', 'after', f'"{after}"')
    number = re.sub(r'[^A-Za-z0-9]+', '-', after).strip('-').upper()
    source = source.replace(f'title "{stem}";', f'title "{stem} after {after}";', 1)
    return re.sub(r'(\bid ")([^"]*)(";)', lambda m: f'{m[1]}{m[2]}-{number}{m[3]}', source, count=1)      # a number of its own, beside the drawing of the whole model
