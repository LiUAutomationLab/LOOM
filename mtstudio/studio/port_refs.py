"""A port clicked in the 3D view, as a binding (tool guide audit, batch D, 2026-12-09).

The 3D view draws a marker on every port a part carries (Port on part). A click on one fills a Port row of the open panel with
``PortOn(pump.solid, "outlet")``: the part as it is placed now and the port's name. The MT text never holds that placeholder: it becomes a
Port in module (``module Geometry.Pipes.PortIn pump_outlet; pump_outlet.solid = pump.solid; pump_outlet.name = "outlet";``), added the
first time and reused afterwards, and the row gets its ``.port``. So a route between two pumps is two clicks, and the file reads as if
Port in had been written by hand (the way Origin.O becomes an origin point module, studio_commands.resolve_origin)."""
from __future__ import annotations

import re

PORT_ON = re.compile(r'PortOn\(\s*([A-Za-z_][\w.]*)\s*,\s*"([^"\\]*)"\s*\)')
PORT_IN = 'Geometry.Pipes.PortIn'


def _identifier(text: str) -> str:
    word = re.sub(r'\W+', '_', text).strip('_') or 'port'
    return word if not word[0].isdigit() else f'p_{word}'


def _existing(source: str, rows: dict, solid: str, name: str) -> str | None:
    """A Port in module already reading this port of this part: its name, or None."""
    for module, row in rows.items():
        if row.get('class') != PORT_IN:
            continue
        spans = row.get('binding_spans') or {}
        text = lambda port: source[slice(*spans[port])].strip() if port in spans else None
        if text('solid') == solid and text('name') == f'"{name}"':
            return module
    return None


def resolve_ports(root, source: str, bindings: dict) -> tuple[str, dict]:
    """Every ``PortOn(part, "name")`` in the bindings as a plain reference to a Port in module's port, adding the module when none reads that port yet."""
    from mtstudio.studio.studio_commands import _free_name, _rows, insert_module
    resolved = dict(bindings)
    for port, text in bindings.items():
        if text is None or 'PortOn(' not in str(text):
            continue
        def replace(found):
            nonlocal source
            solid, name = found.group(1), found.group(2).strip()
            if not name:
                raise ValueError('A clicked port needs its name: PortOn(part.solid, "outlet")')
            module = _existing(source, _rows(source), solid, name)
            if module is None:
                base = _identifier(f"{solid.split('.')[0]}_{name}")
                source, _, extra = insert_module(root, source, {'class': PORT_IN, 'name': _free_name(source, base), 'bindings': {'solid': solid, 'name': f'"{name}"'}})
                module = extra['name']
            return f'{module}.port'
        resolved[port] = PORT_ON.sub(replace, str(text))
    return source, resolved
