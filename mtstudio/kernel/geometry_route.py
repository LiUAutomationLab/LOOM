"""The route (bill of process, traveller) of a model: for each part, the operations that make it, in order, with the work centre and a time.

Audit PRD-043. It is worked out from the same process each part gets in the cost (geometry_cost.process_of): a sheet part is laser cut, bent and
deburred; a frame member is sawn and deburred; a machined part is sawn from stock and milled; a printed part is printed and its supports taken off; a
moulded part is moulded and its gate trimmed. Weld beads add a welding operation after the parts they join, and every model ends with inspection and
packing. Bought parts are taken from stores; a part whose process is not clear says so and
is left for a person to choose (kernel/part_recognition.py). The times are estimates
from the shop profile (Specs/shop.json), for planning, not a work-study.
"""
from __future__ import annotations

import csv
import io

COLUMNS = ['op', 'part', 'quantity', 'make_or_buy', 'step', 'work_centre', 'minutes_each', 'minutes_batch', 'note']
CENTRES = {'laser': 'Laser cutter', 'bend': 'Press brake', 'deburr': 'Bench', 'saw': 'Saw', 'mill': 'Machining centre', 'print': '3D printer',
           'support': 'Bench', 'mould': 'Moulding press', 'trim': 'Bench', 'weld': 'Welding bay', 'finish': 'Paint shop', 'inspect': 'Inspection', 'pack': 'Dispatch', 'choose': 'To decide',
           'water': 'Waterjet cutter', 'punch': 'Punch press', 'lathe': 'Lathe', 'router': 'CNC router'}
# the first step of a part whose MT code names a way of its own: (its step, work centre); the time and the price stay those of the process it belongs to
SAID = {'sheet': (('water', 'Waterjet cut the blank', 'water'), ('punch', 'Punch the holes and shear the outline', 'punch')),
        'machined': (('turn', 'Turn', 'lathe'), ('lathe', 'Turn', 'lathe'), ('rout', 'Rout', 'router'))}


def _named(row, steps):
    """The steps with the laser or the mill replaced by what the part's Process property names."""
    said = (row['found'].said if row.get('found') else '').lower()
    way = next(((step, centre) for word, step, centre in SAID.get(row['process'], ()) if word in said), None)
    if not way:
        return steps
    note = 'time as for the laser' if row['process'] == 'sheet' else 'time as for milling'
    return [(*way, minutes, '; '.join(filter(None, [text if row['process'] == 'sheet' else '', note]))) if centre in ('laser', 'mill') else (step, centre, minutes, text)
            for step, centre, minutes, text in steps]


def _steps(row, shop):
    """[(step, centre key, minutes each, note)] for one cost line."""
    process = row['process']
    number = lambda key: float(row.get(key) or 0)
    quantity = max(1, int(row['quantity'] or 1))
    if process == 'sheet':
        cut, pierces, bends = number('cut_length_m'), int(row['pierces'] or 0), int(row['bends'] or 0)
        laser = cut / max(float(shop.get('laser_m_min', 4.0)), 1e-6) + pierces * float(shop.get('pierce_s', 1.5)) / 60
        steps = [('Laser cut the blank', 'laser', laser, f'{cut * 1000:.0f} mm of cut, {pierces} pierces, {row["stock_mm"] or "blank"}')]
        if bends:
            steps.append(('Bend', 'bend', bends * float(shop.get('bend_min', 0.5)), f'{bends} bends'))
        steps.append(('Deburr', 'deburr', float(shop.get('deburr_min', 1.0)), ''))
        return steps
    if process == 'frame':
        return [('Saw to length', 'saw', 2 * float(shop.get('saw_min', 1.0)), row['stock_mm'] or ''), ('Deburr the ends', 'deburr', float(shop.get('deburr_min', 1.0)), '')]
    if process == 'board':
        return [('Saw the board to size', 'saw', 4 * float(shop.get('saw_min', 1.0)), row['stock_mm'] or ''), ('Sand the edges', 'deburr', float(shop.get('deburr_min', 1.0)), '')]
    if process == 'machined':
        return [('Saw the stock', 'saw', float(shop.get('saw_min', 1.0)), row['stock_mm'] or ''), ('Mill', 'mill', number('time_min') / quantity, 'Make > Milling G-code'),
                ('Deburr', 'deburr', float(shop.get('deburr_min', 1.0)), '')]
    if process == 'printed':
        return [('Print', 'print', number('time_min') / quantity, 'Make > Send to slicer'), ('Take off the supports', 'support', float(shop.get('deburr_min', 1.0)), '')]
    if process == 'moulded':
        return [('Mould', 'mould', number('time_min') / quantity, 'cycle estimate from the wall'), ('Trim the gate', 'trim', 0.2, '')]
    return []


def route_rows(meshes, density=None, query=None, root=None):
    from mtstudio.kernel.geometry_cost import cost_rows
    rows, shop, notes = cost_rows(meshes, density, query, root)
    made = shop['quantity']
    out, op = [], 0
    for row in rows:
        part = str(row.get('part') or '')
        if part.startswith('Set-up') or not row.get('process'):
            continue
        quantity = max(1, int(row['quantity'] or 1))
        if row['process'] == 'weld':
            op += 10
            minutes = float(row['weld_length_m'] or 0) * 1000 / max(float(shop.get('weld_mm_min', 250.0)), 1e-6)
            out.append([op, part, 1, 'make', 'Weld', CENTRES['weld'], f'{minutes:.3g}', f'{minutes * made:.4g}', f"{float(row['weld_length_m'] or 0) * 1000:.0f} mm of bead"])
            continue
        steps = _named(row, _steps(row, shop))
        if not steps and row['process'] != 'bought':      # unclear, or stated with a word that has no steps: a person decides
            found = row['found']
            op += 10
            out.append([op, part, quantity, 'make' if found.said else 'choose', found.said.capitalize() or 'Choose a process', CENTRES['choose'], '0', '0', found.why])
            continue
        if not steps:
            out.append([op + 10, part, quantity, 'buy', 'Buy or take from stores', 'Stores', '0', '0', row['found'].why])
            op += 10
            continue
        weld_mm = float(row.get('weld_length_m') or 0) * 1000
        if weld_mm:      # a part with its own Weld length (Weldments) is welded after it is cut
            steps.append(('Weld', 'weld', weld_mm / max(float(shop.get('weld_mm_min', 250.0)), 1e-6), f'{weld_mm:.0f} mm of bead'))
        for step, centre, minutes, note in steps:
            op += 10
            out.append([op, part, quantity, 'make', step, CENTRES[centre], f'{minutes:.3g}', f'{minutes * quantity * made:.4g}', note])
    for step, centre, minutes in (('Inspect', 'inspect', float(shop.get('inspect_min', 5.0))), ('Pack', 'pack', float(shop.get('pack_min', 3.0)))):
        op += 10
        out.append([op, 'whole product', 1, 'make', step, CENTRES[centre], f'{minutes:.3g}', f'{minutes * made:.4g}', ''])
    return out, shop, notes


def route_csv(meshes, density=None, query=None, root=None):
    """CSV: op, part, quantity, make_or_buy, step, work_centre, minutes_each, minutes_batch, note; then the total and notes."""
    rows, shop, notes = route_rows(meshes, density, query, root)
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(COLUMNS)
    writer.writerows(rows)
    total = sum(float(row[7]) for row in rows)
    writer.writerow(['', 'TOTAL', '', '', '', '', '', f'{total:.4g}', f'{shop["quantity"]} made'])
    writer.writerow(['# times are estimates from the shop profile ' + shop['name'] + ', for planning'])
    for note in notes:
        writer.writerow([f'# {note}'])
    return stream.getvalue().encode('utf-8')


# ---------------------------------------------------------------- work orders (Production audit PRD-043)
WO_COLUMNS = ['work_order', 'part', 'quantity', 'op', 'step', 'work_centre', 'minutes', 'start', 'end', 'after', 'status']


def _working_time(start, minutes, shift):
    """The date and time `minutes` of working time after `start` (a datetime at a shift's start), counting only shift hours on Monday to Friday."""
    from datetime import timedelta
    day_start, day_end = shift
    per_day = (day_end - day_start) * 60
    day = start
    left = minutes
    while True:
        if day.weekday() < 5:
            if left <= per_day:
                return day + timedelta(minutes=left)
            left -= per_day
        day = (day + timedelta(days=1)).replace(hour=int(day_start), minute=int(round(day_start % 1 * 60)))


def _first_start(query, shift):
    from datetime import datetime, timedelta
    text = str((query or {}).get('start') or '').strip()
    if text:
        try:
            day = datetime.fromisoformat(text[:10])
        except ValueError:
            raise ValueError(f'start must be a date written YYYY-MM-DD, not {text!r}')
    else:
        day = datetime.now() + timedelta(days=1)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day.replace(hour=int(shift[0]), minute=int(round(shift[0] % 1 * 60)), second=0, microsecond=0)


def work_orders(meshes, density=None, query=None, root=None):
    """(orders, shop): one work order per part made (its operations in route order), one for the product (welding, inspection, packing) after every
    part's, and one stores pick list of the parts bought. Each operation is planned on its work centre in turn: it starts when the operation before
    it is done and the work centre is free (a work centre has the number of stations the shop gives in work_centres, default 1), in the shop's shift
    (shift, default 7 to 15) on working days from `start` (YYYY-MM-DD; default the next working day)."""
    rows, shop, _ = route_rows(meshes, density, query, root)
    shift = tuple(float(v) for v in (shop.get('shift') or (7, 15))[:2])
    if not 0 <= shift[0] < shift[1] <= 24:
        raise ValueError('The shop\'s shift must be two hours of the day, start before end, such as [7, 15]')
    stations = {str(k): max(1, int(v)) for k, v in (shop.get('work_centres') or {}).items()}
    orders, by_part, product, bought = [], {}, [], []
    for row in rows:
        op, part, quantity, make, step, centre, _, batch, note = row
        if make == 'buy':
            bought.append(row)
        elif part == 'whole product' or step == 'Weld' and part.lower().startswith('weld'):
            product.append(row)
        else:
            by_part.setdefault(part, []).append(row)
    if bought:      # the pick list first: each of its lines names the part taken from stores
        orders.append({'part': 'parts bought (pick list)', 'quantity': int(shop['quantity']), 'ops': bought, 'after_orders': [], 'pick': True})
    for part, ops in by_part.items():
        orders.append({'part': part, 'quantity': int(ops[0][2]) * int(shop['quantity']), 'ops': ops, 'after_orders': []})
    for number, order in enumerate(orders, 1):      # numbered in the order they are listed and planned
        order['id'] = f'WO-{number:03d}'
    if product:
        orders.append({'id': f'WO-{len(orders) + 1:03d}', 'part': 'whole product', 'quantity': int(shop['quantity']), 'ops': product,
                       'after_orders': [order['id'] for order in orders]})
    free = {}       # work centre -> list of times (working minutes) each station is free
    done = {}       # work order id -> its last operation's end
    for order in orders:
        ready = max([done.get(other, 0.0) for other in order['after_orders']] or [0.0])
        planned = []
        for op, part, quantity, make, step, centre, _, batch, note in order['ops']:
            minutes = float(batch or 0)
            if centre == 'Stores':
                start = ready
            else:
                slots = free.setdefault(centre, [0.0] * stations.get(centre, 1))
                k = min(range(len(slots)), key=lambda i: max(slots[i], ready))
                start = max(slots[k], ready)
                slots[k] = start + minutes
            planned.append({'op': op, 'part': part, 'quantity': int(quantity) * int(shop['quantity']), 'step': step, 'centre': centre, 'minutes': minutes,
                            'start': start, 'end': start + minutes, 'note': note})
            ready = start + minutes
        order['planned'] = planned
        done[order['id']] = ready
    begin = _first_start(query, shift)
    for order in orders:
        for item in order['planned']:
            item['start_at'] = _working_time(begin, item['start'], shift)
            item['end_at'] = _working_time(begin, item['end'], shift)
    return orders, shop


def work_orders_csv(meshes, density=None, query=None, root=None):
    orders, shop = work_orders(meshes, density, query, root)
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator='\n')
    writer.writerow(WO_COLUMNS)
    when = lambda moment: moment.strftime('%Y-%m-%d %H:%M')
    for order in orders:
        previous = ', '.join(order['after_orders'])
        for item in order['planned']:
            part, quantity = (item['part'], item['quantity']) if order.get('pick') else (order['part'], order['quantity'])      # a pick list line: the part taken
            writer.writerow([order['id'], part, quantity, item['op'], item['step'], item['centre'], f"{item['minutes']:.4g}",
                             when(item['start_at']), when(item['end_at']), previous, 'planned'])
            previous = f"op {item['op']}"
    last = max((item['end_at'] for order in orders for item in order['planned']), default=None)
    if last:
        writer.writerow(['', 'all done', '', '', '', '', '', '', when(last), '', ''])
    start, end = (float(v) for v in (shop.get('shift') or (7, 15))[:2])
    clock = lambda hours: f'{int(hours):02d}:{round(hours % 1 * 60):02d}'
    writer.writerow([f"# planned in the shop's shift, {clock(start)} to {clock(end)} on working days, one station per work centre unless the shop's work_centres"
                     ' says more; times from the route (estimates)'])
    return stream.getvalue().encode('utf-8')


def traveller_html(meshes, density=None, query=None, root=None, name='model'):
    """A printable traveller: one page per work order with its operations, where and when, and boxes to sign each one off."""
    from html import escape
    orders, shop = work_orders(meshes, density, query, root)
    pages = []
    for order in orders:
        step = (lambda item: f"{item['step']}: {item['quantity']} × {item['part']}") if order.get('pick') else (lambda item: item['step'])      # a pick list line names its part
        rows = ''.join(f"<tr><td>{item['op']}</td><td>{escape(step(item))}</td><td>{escape(item['centre'])}</td><td>{item['minutes']:.0f} min</td>"
                       f"<td>{item['start_at']:%a %d %b %H:%M}</td><td>{escape(item['note'] or '')}</td><td></td><td></td><td></td></tr>" for item in order['planned'])
        after = f"<p>Starts after {', '.join(order['after_orders'])}.</p>" if order['after_orders'] else ''
        pages.append(f"<section><h1>{escape(order['id'])} · {escape(order['part'])}</h1><p>{escape(name)} · {order['quantity']} off · shop {escape(shop['name'])}</p>{after}"
                     "<table><thead><tr><th>Op</th><th>Step</th><th>Work centre</th><th>Time</th><th>Planned</th><th>Note</th><th>Done by</th><th>Good</th><th>Scrap</th></tr></thead>"
                     f"<tbody>{rows}</tbody></table><p class=\"sign\">Released by ________ Date ________ · Closed by ________ Date ________</p></section>")
    style = ('body{font-family:Arial,Helvetica,sans-serif;font-size:11pt;margin:12mm}section{page-break-after:always}h1{font-size:15pt;margin:0 0 4px}'
             'table{border-collapse:collapse;width:100%}th,td{border:1px solid #555;padding:4px 6px;text-align:left;vertical-align:top}td:nth-last-child(-n+3){width:14mm}'
             '.sign{margin-top:14px}')
    return (f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>Traveller {escape(name)}</title><style>{style}</style></head><body>'
            + ''.join(pages) + '</body></html>').encode('utf-8')
