"""Drawings as evaluators: the redraw test and the layout check, run on a drawing source or a draft of one.

Asked for by the Drawing workspace (docs/harness/needs/drawings.md). Both are the checks the workspace already runs when it draws a sheet
(`studio_drawings.render_drawing`): the redraw test says whether every feature of the model is sized and located on the sheet, and the layout
check scores how crowded the sheet is. They measure the text in front of them, so an agent that edits the drawing source can see the effect
of each edit and a person sees before and after. They never change the drawing and never release it.

  drawing.redraw   features shown, hidden, missing, unchecked, and whether the redraw test passed
  drawing.layout   the layout score (lower is cleaner) and the findings that name the items that overlap or crowd

Importing this module registers them.
"""
from __future__ import annotations

from mtstudio.harness import evaluators
from mtstudio.harness.evaluators import Evaluator, NotApplicable, Output, Unavailable, measurement, register


def _render(context):
    def build():
        from mtstudio.studio import studio_drawings
        source = context.source
        try:
            return studio_drawings.render_drawing(context.root, context.source_path, source=source) if source is not None else studio_drawings.render_drawing(context.root, context.source_path)
        except ImportError as error:
            raise Unavailable(f'The drawing kernel is not available: {error}') from error
        except (ValueError, OSError) as error:
            raise NotApplicable(str(error)) from error
    reply = context.memo('drawing', build)
    if reply.get('problems'):
        raise NotApplicable('The drawing does not draw: ' + '; '.join(reply['problems'][:2]))
    return reply


def _redraw(context):
    redraw = _render(context).get('redraw')
    if not redraw:
        raise NotApplicable('This drawing has no redraw test (it shows no features to size).')
    counts = redraw.get('counts') or {}
    problems = [row for row in redraw['items'] if row['status'] in {'missing', 'unchecked', 'hidden'}]
    note = '; '.join(f'{row["feature"]}: {row["quantity"]} ({row["status"]}{", " + row["detail"] if row.get("detail") else ""})' for row in problems[:4])
    return [measurement('redraw_passed', bool(redraw['passed']), '', note=redraw.get('summary', '')),
            measurement('shown', counts.get('shown', 0), 'count'), measurement('missing', counts.get('missing', 0), 'count', note=note),
            measurement('unchecked', counts.get('unchecked', 0), 'count'), measurement('hidden', counts.get('hidden', 0), 'count'),
            measurement('features', len(redraw['items']), 'count', note='Every size and position of the model, each shown on the sheet, stated in a note, on a datum face, or listed as a problem.')]


def _layout(context):
    layout = _render(context).get('layout')
    if not layout:
        raise NotApplicable('This drawing has no layout check.')
    findings = layout.get('findings') or []
    note = '; '.join(str(row.get('message') or row.get('text') or row)[:140] for row in findings[:4]) or layout.get('summary', '')
    return [measurement('score', layout['score'], '', note=f'Lower is cleaner. {layout.get("summary", "")}'.strip()),
            measurement('errors', layout.get('errors', 0), 'count', note=note), measurement('warnings', layout.get('warnings', 0), 'count'),
            measurement('clean', bool(layout.get('clean')), ''), measurement('fill', layout.get('fill', 0.0), 'ratio', note='The share of the sheet the views cover.')]


def register_drawing():
    register(Evaluator('drawing.redraw', 'Drawing redraw test', 'Whether every size and position of the model is shown, stated or datum on the drawing sheet, and which are missing or unchecked.',
                       (Output('redraw_passed', '', 'bool', 'Every feature is sized and located'), Output('shown', 'count', 'number', 'Features shown on the sheet'), Output('missing', 'count', 'number', 'Features not on the sheet'),
                        Output('unchecked', 'count', 'number', 'Features not yet checked'), Output('hidden', 'count', 'number', 'Features only on hidden lines'), Output('features', 'count', 'number', 'Features examined')),
                       _redraw, requires=('model', 'solids'), fidelity=0, cost={'seconds': 6.0, 'money': 0.0}))
    register(Evaluator('drawing.layout', 'Drawing layout', 'How crowded the drawing sheet is: overlapping items, uneven spacing and the findings that name them.',
                       (Output('score', '', 'number', 'Layout score, lower is cleaner'), Output('errors', 'count', 'number', 'Layout errors'), Output('warnings', 'count', 'number', 'Layout warnings'),
                        Output('clean', '', 'bool', 'Nothing overlaps and spacing is even'), Output('fill', 'ratio', 'number', 'Share of the sheet the views cover')),
                       _layout, requires=('model', 'solids'), fidelity=0, cost={'seconds': 6.0, 'money': 0.0}))


# ---- a tool that tries a sheet setting on a copy -----------------------------------------------------------------------------------

SHEET_KEYS = {'size', 'orientation', 'projection', 'scale', 'spacing', 'hidden', 'iso'}   # layout choices only: never a dimension, a tolerance, a note or the status


def _try_edit(context, source_path, key, value):
    edits = [{'key': key, 'value': value}]
    from mtstudio.harness.evaluators import Context
    from mtstudio.harness.tools import ToolError, result, source
    from mtstudio.studio import studio_drawings
    from mtstudio.harness.tools import model_path
    file = model_path(context, source_path)   # inside the library, a .mt file
    try:
        original = file.read_text(encoding='utf-8-sig') if file.is_file() else None
    except OSError:
        original = None
    if original is None:
        raise ToolError('There is no drawing at that path.')
    changed = original
    for edit in edits:
        key, value = str((edit or {}).get('key', '')), str((edit or {}).get('value', '')).strip()
        if key not in SHEET_KEYS:
            raise ToolError(f'{key or "(none)"} is not a sheet setting an agent may change.', hint='Allowed: ' + ', '.join(sorted(SHEET_KEYS)) + '. Dimension values, tolerances, notes and the status are for a person.')
        if not value or any(char in value for char in ';{}'):
            raise ToolError(f'The value for {key} must be a plain value such as A3 or 1.4.')
        try:
            changed = studio_drawings.set_block_field(changed, 'sheet', key, value)
        except ValueError as error:
            raise ToolError(str(error)) from error

    def measure(text):
        measured = Context(context.root, source_path, source=text)
        rows = {}
        for evaluator in ('drawing.redraw', 'drawing.layout'):
            for row in evaluators.run(evaluator, measured, {}):
                rows[f'{evaluator}.{row["quantity"]}'] = row['value'] if row['status'] == 'ok' else None
        return rows
    before, after = measure(original), measure(changed)
    better = after.get('drawing.layout.score') is not None and before.get('drawing.layout.score') is not None and after['drawing.layout.score'] < before['drawing.layout.score']
    holds = after.get('drawing.redraw.redraw_passed') is True or (before.get('drawing.redraw.redraw_passed') is not True and after.get('drawing.redraw.redraw_passed') is not None)   # a sheet that no longer draws does not hold
    return result({'before': before, 'after': after, 'layout_better': better, 'redraw_holds': holds, 'edited_source': changed,
                   'note': 'Nothing was saved. A person applies a change by editing the drawing; release is theirs.'}, [source('model', source_path)])


def register_tools():
    from mtstudio.harness import evaluators as _evaluators  # noqa: F401
    from mtstudio.harness.tools import Param, Tool, register as register_tool
    register_tool(Tool('drawing.try_edit', 'Try sheet settings', 'Try sheet settings (size, scale, spacing, projection, hidden lines, orientation) on a copy of a drawing and see the redraw test and the layout score before and after. Nothing is saved.',
                       (Param('source_path', 'string', 'The drawing, such as User Library/Project/Drawings/Name.mt'), Param('key', 'string', 'The setting: size, orientation, projection, scale, spacing, hidden or iso'), Param('value', 'string', 'Its value, such as A3, 1:2 or 1.4')),
                       _try_edit, access='propose', returns='{before, after, layout_better, redraw_holds, edited_source}', example='drawing_try_edit(source_path="User Library/Project/Drawings/Sheet.mt", key="scale", value="1:2")'))


register_drawing()
register_tools()
