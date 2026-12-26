"""Automatic dimensions and the redraw test (MT_DRAWINGS.md §5.0 and §5.2).

Given a part's features (`drawing_features.extract`) and the placed views of a sheet, this module

1. dimensions every required coordinate from its datum (the part's left, front and bottom faces), in a view where
   that axis lies in the paper and the edge at that coordinate is visible, stacking baseline dimensions outside
   the view (ISO 129-1);
2. calls out holes (grouped: `2X Ø8 THRU`), round bosses, arcs and turned diameters, and draws centre marks and
   centre lines (ISO 128);
3. records, for every required quantity, how the sheet shows it. That record is the **redraw test**: a drawing
   passes when someone with only the sheet could make the part again.

Statuses in the report:
- `shown`: dimensioned or called out on a visible edge;
- `datum`: lies on a datum face, so needs no dimension;
- `hidden`: only measurable on hidden lines (a section view would show it: phase 4);
- `small`: shown, but under 3 mm on paper (a detail view would show it: phase 4);
- `missing`: no view shows that direction;
- `note`: stated in the notes;
- `unchecked`: the feature is not understood yet; listed so it is never passed silently;
- `absorbed`: a coordinate of a cutting tool or of a face a later operation removed: not an edge of the part.
"""
import math

from mtstudio.kernel.drawing_features import AXES, TOL, _mm, axis_of, extract

ROW, FIRST_ROW = 7.0, 10.0         # paper mm between stacked dimension lines, and from the view to the first (ISO 129-1 practice)
SMALL_ON_PAPER = 3.0               # mm: a dimension shorter than this on paper needs a detail view
CHAIN_MIN_STEP = 4.5              # mm on paper: the typical step of a chain must be at least this
ARROWS_INSIDE = 8.0                # mm on paper: a shorter dimension line has its arrows outside, pointing in, on tails
ARROW_TAIL = 5.0                   # mm: how far those tails run past the ends of the line
CHAIN_AFTER = 3                    # more coordinates than this on an axis of a view are chain-dimensioned (one row), not stacked
CALLOUT_SIZE = 3.5
UPRIGHT_GAP, UPRIGHT_LEAST = 2.6, 13.0      # ASME: half the break in a vertical dimension line for its size, and the shortest line that is broken


def _dot(a, b):
    return sum(p * q for p, q in zip(a, b))


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a):
    length = math.sqrt(_dot(a, a))
    return tuple(c / length for c in a)


MAX_FEATURE_COORDINATES = 12     # more distinct coordinates than this on one axis of one feature: only its extremes are dimensioned


class ViewFrame:
    """A placed view: model point -> paper point, and which model axes lie along the paper's x and y."""

    def __init__(self, view_id, direction, normal_xdir, rect, extent, scale, lines, kind='view', breaks=()):
        normal, xdir = normal_xdir
        self.id, self.direction, self.rect, self.scale, self.kind, self.lines = view_id, direction, rect, scale, kind, lines
        self.breaks = tuple(breaks)          # stretches left out of a broken view: (index, lo, hi, shift) in view coordinates
        self.n, self.x = _unit(normal), _unit(xdir)
        self.y = _unit(_cross(self.n, self.x))
        self.extent = extent
        self.visible = [p for line in lines['visible'] + lines['tangent'] for p in line]
        self.hidden = [p for line in lines['hidden'] for p in line]

    def local(self, p):                     # model point -> view coordinates (metres), as HLR projects
        point = _dot(p, self.x), _dot(p, self.y)
        if self.breaks:
            from mtstudio.kernel.drawing_breaks import squeeze
            return squeeze(point, self.breaks)
        return point

    def model_point(self, local):
        """A model point that has this view coordinate (the coordinate along the view direction is left at 0), with any
        left-out stretch counted back in: what a detail written by hand needs."""
        c = list(local)
        for i, lo, hi, shift in self.breaks:
            if c[i] >= lo + (hi - lo - shift) - 1e-12:
                c[i] += shift
        return tuple(c[0] * self.x[k] + c[1] * self.y[k] for k in range(3))

    def in_break(self, point):
        """True when a model point lies in a stretch left out of this (broken) view."""
        raw = _dot(point, self.x), _dot(point, self.y)
        return any(lo < raw[i] < hi for i, lo, hi, _ in self.breaks)

    def span(self, a, b, index):
        """The true length between two view coordinates along paper axis `index`: a stretch left out of a broken view
        is counted back in, so its sizes read the part's real values."""
        for i, lo, hi, shift in self.breaks:
            if i == index:
                join = hi - lo - shift
                a, b = (c + shift if c >= lo + join - 1e-12 else c for c in (a, b))
        return abs(b - a)

    def paper(self, local):
        e = self.extent
        return self.rect[0] + (local[0] - e[0]) * self.scale, self.rect[1] + (local[1] - e[1]) * self.scale

    def along(self, axis):
        """('h' or 'v', sign) when the model axis lies along the paper's x or y in this view, else None."""
        u = AXES[axis]
        for name, vector in (('h', self.x), ('v', self.y)):
            d = _dot(u, vector)
            if abs(abs(d) - 1) < 1e-6:
                return name, (1 if d > 0 else -1)
        return None

    def looks_along(self, axis_vector):
        return abs(abs(_dot(_unit(axis_vector), self.n)) - 1) < 1e-6


VIEW_PREFERENCE = ('front', 'top', 'bottom', 'left', 'right', 'back')


class Annotator:
    def __init__(self, out, frames, narrow, keep_out, frame_rect):
        self.out, self.frames, self.narrow = out, frames, narrow
        self.rows = {}                       # (view, side) -> rows used
        self.keep_out, self.frame_rect = keep_out, frame_rect
        self.report = []
        self.deferred = []
        self.problems = []                   # things the source asked for that could not be drawn
        self.ordinate = False                # ordinate dimensions (ISO 129-1): values at extension lines, no dimension lines
        self.hand_holes = []      # the callouts by hand that stand for an automatic one (drawing_hand_holes.py)
        self.upright, self._wide = False, 10.0      # ASME: every size reads from the bottom of the sheet (DM-148)
        self.zones = []                      # rectangles (mm) already taken by dimensions and callouts

    # ------------------------------------------------------------ bookkeeping
    def record(self, feature, quantity, status, view=None, role=None, detail=''):
        self.report.append({'feature': feature, 'quantity': quantity, 'status': status, 'view': view, 'role': role, 'detail': detail})

    def ordered(self):
        frames = [f for f in self.frames.values() if f.kind not in ('detail', 'aux')]   # a detail shows only what is enlarged in it;
        # an auxiliary view only what looks square-on to it (holes and faces: see aux_frames)
        return sorted(frames, key=lambda f: VIEW_PREFERENCE.index(f.direction) if f.direction in VIEW_PREFERENCE else 99)

    def aux_frames(self):
        return [f for f in self.frames.values() if f.kind == 'aux']

    def place_inclined(self, feature, face):
        """An inclined face: its true width and height in the auxiliary view that looks square-on to it."""
        frame = next((f for f in self.aux_frames() if f.looks_along(face['normal'])), None)
        label = f'{feature["label"]} (inclined face)'
        if frame is None:
            self.record(label, 'true size of an inclined face', 'unchecked', detail='needs an auxiliary view (auxiliary auto;)')
            return
        points = [frame.local(p) for p in [*face['points'], *(r['centre'] for r in face.get('round', ())),
                                           *(e['centre'] for e in face.get('ellipses', ()))]]    # corners and the centres of round features
        item = {'axis': 'aux', 'feature': label}
        if points:                           # a face the same shape as one already dimensioned in this view (the mitred ends of a frame's
            lows = (min(q[0] for q in points), min(q[1] for q in points))      # members, say) is not dimensioned again
            signature = (frame.id, tuple(sorted((round(q[0] - lows[0], 6), round(q[1] - lows[1], 6)) for q in points)),
                         tuple(sorted((round(r['radius'], 6), r['full']) for r in face.get('round', ()))),
                         tuple(sorted((round(e['major'], 6), round(e['minor'], 6)) for e in face.get('ellipses', ()))), len(face.get('curves', ())))
            done = self.__dict__.setdefault('_inclined_done', {})
            if signature in done:
                self.record(label, f'same shape as the face dimensioned above ({done[signature]})', 'shown', frame.id, None,
                            'an equal inclined face, seen in the same view')
                return
            done[signature] = label
        if not points and not face.get('curves'):    # a face bounded only by curves nothing could be read from
            self.record(label, 'outline of an inclined face', 'unchecked', detail='its edges are neither lines nor circles (not dimensioned yet)')
            return
        if face.get('curved'):
            self.record(label, 'a curved edge of an inclined face', 'unchecked', detail='an edge that is neither a line nor a circle is not dimensioned yet')
        for ellipse in face.get('ellipses', ()):       # a round feature met at an angle: ellipse axes and direction
            angle = math.degrees(math.atan2(_dot(ellipse['direction'], frame.y), _dot(ellipse['direction'], frame.x))) % 180.0
            turned = '' if angle < 1e-6 or abs(angle - 180) < 1e-6 else f', major axis at {angle:.1f} deg'
            text = f'ELLIPSE {_mm(2 * ellipse["major"])} x {_mm(2 * ellipse["minor"])}' + turned
            cx, cy = frame.paper(frame.local(ellipse['centre']))
            reach = ellipse['major'] * frame.scale
            role = f'view:{frame.id}:callout:{label}:{text}'
            self.leader(frame, (cx + reach * 0.7071, cy + ellipse['minor'] * frame.scale * 0.7071), text, role,
                        self.rows.get((frame.id, 'callouts'), 0), centre=(cx, cy), radius=reach)
            self.rows[(frame.id, 'callouts')] = self.rows.get((frame.id, 'callouts'), 0) + 1
            self.record(label, text, 'shown', frame.id, role, 'seen square-on in the auxiliary view')
        if face.get('curves'):
            self.record(label, f'{len(face["curves"])} curved edge(s)', 'note', detail='stated as points in the curved edge table on the sheet')
        groups = {}
        for round_edge in face.get('round', ()):            # holes, bosses and arcs: a callout each, grouped by size
            groups.setdefault((round(round_edge['radius'], 7), round_edge['full']), []).append(round_edge)
        for index, ((radius, full), members) in enumerate(groups.items()):
            text = (f'{len(members)}X ' if len(members) > 1 else '') + (f'Ø{_mm(2 * radius)}' if full else f'R{_mm(radius)}')
            cx, cy = frame.paper(frame.local(members[0]['centre']))
            r_paper = radius * frame.scale
            role = f'view:{frame.id}:callout:{label}:{text}'
            self.leader(frame, (cx + r_paper * 0.7071, cy + r_paper * 0.7071), text, role, self.rows.get((frame.id, 'callouts'), 0),
                        centre=(cx, cy), radius=r_paper)
            self.rows[(frame.id, 'callouts')] = self.rows.get((frame.id, 'callouts'), 0) + 1
            if full:
                for member in members:
                    self.centre_mark(frame, member['centre'], radius, role)
            for member in members:
                self.record(label, text, 'shown', frame.id, role, 'seen square-on in the auxiliary view')
        for orientation, index in (('h', 0), ('v', 1)):      # the outline: every distinct corner coordinate from the lowest one
            if not points:                                   # bounded only by closed curves (stated as tables): no corners
                break
            lo = min(p[index] for p in points)
            entries, seen = [], set()
            for p in sorted(points, key=lambda q: q[index]):
                if p[index] - lo <= 1e-6 or round(p[index], 7) in seen:
                    continue
                seen.add(round(p[index], 7))
                name = ('x' if index == 0 else 'y') + f' {_mm(p[index] - lo)}'
                entries.append({'frame': frame, 'orientation': orientation, 'coordinate': p[index], 'anchors': p, 'item': item,
                                'status': 'shown', 'label': f'outline {name}', 'datum_t': lo})
            if len(entries) > 3:
                self.draw_chain(frame, orientation, entries, lo, False)
            else:
                for entry in entries:
                    self.draw_coordinate(**entry, detail_note='outline of the inclined face, seen square-on in the auxiliary view')

    def room(self, frame, side):
        """Free paper (mm) beside a view on one side, up to the next view, the title block or the frame."""
        x0, y0, x1, y1 = frame.rect
        fx0, fy0, fx1, fy1 = self.frame_rect
        limit = {'below': y0 - fy0, 'above': fy1 - y1, 'left': x0 - fx0, 'right': fx1 - x1}[side]
        obstacles = [f.rect for f in self.frames.values() if f is not frame] + [self.keep_out]
        for (ox0, oy0, ox1, oy1) in obstacles:
            if side in ('below', 'above') and ox0 < x1 and x0 < ox1:
                gap = y0 - oy1 if side == 'below' else oy0 - y1
            elif side in ('left', 'right') and oy0 < y1 and y0 < oy1:
                gap = x0 - ox1 if side == 'left' else ox0 - x1
            else:
                continue
            if gap >= 0:
                limit = min(limit, gap)
        return limit

    def band(self, frame, orientation, side, offset, lo, hi):
        """The paper a dimension would fill: its line `offset` mm off the view on `side`, spanning lo..hi along the view,
        with its text on the line (a rectangle, mm)."""
        x0, y0, x1, y1 = frame.rect
        if orientation == 'h':
            level = y0 - offset if side == 'below' else y1 + offset
            return (lo - 0.5, level - 0.8, hi + 0.5, level + CALLOUT_SIZE + 1.8)
        level = x1 + offset if side == 'right' else x0 - offset
        if self.upright:      # ASME: the size reads from the bottom, across its line
            return (level - self._wide / 2 - 1.0, lo - 0.5, level + self._wide / 2 + 1.0, hi + 0.5)
        return (level - CALLOUT_SIZE - 1.8, lo - 0.5, level + 0.8, hi + 0.5)

    def taken(self, rect):
        """Is the rectangle (mm) on another dimension, on a view, on the title block, or off the sheet?"""
        fx0, fy0, fx1, fy1 = self.frame_rect
        if rect[0] < fx0 + 3 or rect[1] < fy0 + 3 or rect[2] > fx1 - 3 or rect[3] > fy1 - 3:
            return True
        others = self.zones + [f.rect for f in self.frames.values()] + [self.keep_out]
        return any(rect[0] < o[2] and o[0] < rect[2] and rect[1] < o[3] and o[1] < rect[3] for o in others)

    def next_row(self, frame, orientation, span=None, text='', arrows=True):
        """The side and distance for the next dimension on `frame`: the nearest row (10 mm off the view, then 7 mm steps)
        whose band is free of every other dimension, view and the title block. Without room anywhere it falls back to
        the side with most room, and the layout checker reports the crowding. With `arrows` the span is one dimension line:
        when it is too short for its arrows inside, the band also covers the tails its arrows sit on outside it."""
        from mtstudio.kernel.drawing_sheet import text_width
        title = 1 if frame.kind in ('section', 'detail') else 0     # the first row under a section or detail is its title's
        sides = ('below', 'above') if orientation == 'h' else ('right', 'left')
        self._wide = text_width(text, CALLOUT_SIZE) + (1.6 if text.startswith('[') else 0.0) if text else 10.0
        if span is not None:
            lo, hi = sorted(span)
            if arrows and 1e-6 < hi - lo < ARROWS_INSIDE:
                lo, hi = lo - ARROW_TAIL, hi + ARROW_TAIL
            middle, half = (lo + hi) / 2, text_width(text, CALLOUT_SIZE) / 2 if text else 0.0
            if self.upright and orientation != 'h':
                half = UPRIGHT_GAP if hi - lo >= UPRIGHT_LEAST else 2 * UPRIGHT_GAP + (hi - lo) / 2
            lo, hi = min(lo, middle - half), max(hi, middle + half)
            for k in range(0, 10):
                for side in sides:
                    first = title if side == 'below' else 0
                    offset = FIRST_ROW + max(k, first) * ROW
                    if offset + 4.5 > self.room(frame, side) and self.room(frame, side) < 1e8:
                        continue
                    if not self.taken(self.band(frame, orientation, side, offset, lo, hi)):
                        self.rows[(frame.id, side)] = self.rows.get((frame.id, side), 0) + 1
                        return side, offset
        best = None
        for side in sides:
            used = self.rows.get((frame.id, side), 0) + (title if side == 'below' else 0)
            offset = FIRST_ROW + used * ROW
            if best is None or self.room(frame, side) - offset > best[2]:
                best = (side, offset, self.room(frame, side) - offset)
        self.rows[(frame.id, best[0])] = self.rows.get((frame.id, best[0]), 0) + 1
        return best[0], best[1]

    # ------------------------------------------------------------ drawing primitives
    def arrow(self, tip, direction, role):
        from mtstudio.kernel.drawing_sheet import arrowhead
        arrowhead(self.out, tip, direction, role)

    def axis_dimension(self, frame, a, b, orientation, side, offset, text, role, skip_start=False):
        """A dimension between paper points a and b measured along the paper's x ('h') or y ('v'), its line `offset`
        mm outside the view on `side`; extension lines run from the points to just past the line."""
        x0, y0, x1, y1 = frame.rect
        out, narrow = self.out, self.narrow
        if orientation == 'h':
            level = y0 - offset if side == 'below' else y1 + offset
            step = -1 if side == 'below' else 1
            for p in ((b,) if skip_start else (a, b)):
                out.line((p[0], p[1] + step * 1.0), (p[0], level + step * 2.0), narrow, 'dimension', role, part='ext')
                self.zones.append((p[0] - 0.5, min(p[1], level) - 0.5, p[0] + 0.5, max(p[1], level) + 0.5))   # text and callouts keep off it
            pa, pb = (a[0], level), (b[0], level)
        else:
            level = x1 + offset if side == 'right' else x0 - offset
            step = 1 if side == 'right' else -1
            for p in ((b,) if skip_start else (a, b)):
                out.line((p[0] + step * 1.0, p[1]), (level + step * 2.0, p[1]), narrow, 'dimension', role, part='ext')
                self.zones.append((min(p[0], level) - 0.5, p[1] - 0.5, max(p[0], level) + 0.5, p[1] + 0.5))
            pa, pb = (level, a[1]), (level, b[1])
        length = math.dist(pa, pb)
        if length < 1e-6:
            return
        upright = self.upright and orientation != 'h'
        if upright and length >= UPRIGHT_LEAST:      # ASME Y14.5: the line is broken for the size
            low, high = min(pa[1], pb[1]), max(pa[1], pb[1])
            for ends in ((low, (low + high) / 2 - UPRIGHT_GAP), ((low + high) / 2 + UPRIGHT_GAP, high)):
                out.line((level, ends[0]), (level, ends[1]), narrow, 'dimension', role, part='dim')
        else:
            out.line(pa, pb, narrow, 'dimension', role, part='dim')
        u = ((pb[0] - pa[0]) / length, (pb[1] - pa[1]) / length)
        tail = 0.0
        if length >= ARROWS_INSIDE:
            self.arrow(pa, (-u[0], -u[1]), role)
            self.arrow(pb, u, role)
        else:                                 # too short for arrows inside: arrows outside, pointing in
            tail = ARROW_TAIL
            out.line((pa[0] - u[0] * tail, pa[1] - u[1] * tail), pa, narrow, 'dimension', role, part='dim')
            out.line(pb, (pb[0] + u[0] * tail, pb[1] + u[1] * tail), narrow, 'dimension', role, part='dim')
            self.arrow(pa, u, role)
            self.arrow(pb, (-u[0], -u[1]), role)
        mid = ((pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2)
        from mtstudio.kernel.drawing_sheet import text_width
        framed = text.startswith('[')         # a theoretically exact size: in a frame (ISO 1101)
        text = text.strip('[]') if framed else text
        half = text_width(text, CALLOUT_SIZE) / 2
        if upright:
            at = mid[1] if length >= UPRIGHT_LEAST else max(pa[1], pb[1]) + tail + UPRIGHT_GAP      # no room between the arrows: above them
            if framed:
                out.rect(level - half - 0.8, at - UPRIGHT_GAP, level + half + 0.8, at + UPRIGHT_GAP, narrow, 'dimension', role)
            self.out.text((level, at - CALLOUT_SIZE / 2), text, CALLOUT_SIZE, 'dimension', role, anchor='middle')
            self.zones.append((level - half - 1.0, min(pa[1], pb[1]) - tail - 0.5, level + half + 1.0, max(max(pa[1], pb[1]) + tail, at + UPRIGHT_GAP) + 0.5))
            return
        if framed:
            low, high = (mid[0] - half - 0.8, level + 0.4), (mid[0] + half + 0.8, level + CALLOUT_SIZE + 1.4)
            if orientation != 'h':
                low, high = (level - CALLOUT_SIZE - 1.4, mid[1] - half - 0.8), (level - 0.4, mid[1] + half + 0.8)
            out.rect(*low, *high, narrow, 'dimension', role)
        if orientation == 'h':                # the zone the row keeps: line, tails and text (later rows and callouts keep off it)
            self.out.text((mid[0], mid[1] + 1.0), text, CALLOUT_SIZE, 'dimension', role, anchor='middle')
            self.zones.append((min(min(pa[0], pb[0]) - tail, mid[0] - half) - 0.5, level - 0.8,
                               max(max(pa[0], pb[0]) + tail, mid[0] + half) + 0.5, level + CALLOUT_SIZE + 1.8))
        else:
            self.out.text((mid[0] - 1.0, mid[1]), text, CALLOUT_SIZE, 'dimension', role, anchor='middle', rotate=90)
            self.zones.append((level - CALLOUT_SIZE - 1.8, min(min(pa[1], pb[1]) - tail, mid[1] - half) - 0.5,
                               level + 0.8, max(max(pa[1], pb[1]) + tail, mid[1] + half) + 0.5))

    def paper_segments(self, frame):
        """The lines of a view in paper millimetres (cached), for placing text and leaders clear of them."""
        cache = self.__dict__.setdefault('_paper_segments', {})
        if frame.id not in cache:
            segments = []
            for key in ('visible', 'hidden', 'tangent'):
                for line in frame.lines.get(key, ()):
                    pts = [frame.paper(p) for p in line]
                    segments += list(zip(pts, pts[1:]))
            cache[frame.id] = segments
        return cache[frame.id]

    def segment_index(self):
        """Every view's paper segments in a grid (rebuilt when a view is added), so a callout's text box or leader finds the few
        lines near it instead of testing all of them: `near(x0, y0, x1, y1)` lists the segments whose bounding box meets that box."""
        key = tuple(self.frames)
        held = self.__dict__.get('_segment_index')
        if held is None or held[0] != key:
            cell = 10.0
            cells, everyone = {}, []
            for f in self.frames.values():
                everyone.extend(self.paper_segments(f))
            for number, seg in enumerate(everyone):
                (ax, ay), (bx, by) = seg
                for ix in range(int(min(ax, bx) // cell), int(max(ax, bx) // cell) + 1):
                    for iy in range(int(min(ay, by) // cell), int(max(ay, by) // cell) + 1):
                        cells.setdefault((ix, iy), []).append(number)

            def near(x0, y0, x1, y1):
                found = set()
                for ix in range(int(x0 // cell), int(x1 // cell) + 1):
                    for iy in range(int(y0 // cell), int(y1 // cell) + 1):
                        found.update(cells.get((ix, iy), ()))
                return [everyone[number] for number in sorted(found)]
            held = self._segment_index = (key, everyone, near)
        return held[1], held[2]

    def leader_spot(self, frame, centre, radius, width, below=0.0):
        """Where a callout can go: the first free place around a round feature, nearest first, in 8 directions, so the
        leader is short and crosses nothing. `below`: how far what is drawn reaches under the corner (a frame stands about it).
        Returns (start, corner, text_left, text_right) in mm, or None."""
        from mtstudio.kernel.drawing_layout import _seg_cross, _seg_hits_rect
        fx0, fy0, fx1, fy1 = self.frame_rect
        segments, near = self.segment_index()    # every view's lines, not only this one's
        for distance in (7.0, 11.0, 16.0, 22.0, 30.0, 40.0, 52.0, 66.0, 82.0):
            for degrees in (45, 135, 315, 225, 90, 0, 180, 270, 22, 68, 112, 158, 202, 248, 292, 338):
                angle = math.radians(degrees)
                ux, uy = math.cos(angle), math.sin(angle)
                start = (centre[0] + radius * ux, centre[1] + radius * uy)
                corner = (centre[0] + (radius + distance) * ux, centre[1] + (radius + distance) * uy)
                right = ux >= -1e-9
                left, right_edge = (corner[0], corner[0] + width + 2) if right else (corner[0] - width - 2, corner[0])
                box = (left, corner[1] - below, right_edge, corner[1] + CALLOUT_SIZE + 1.5)
                if box[0] < fx0 + 4 or box[2] > fx1 - 4 or box[1] < fy0 + 4 or box[3] > fy1 - 4:
                    continue
                if any(box[0] < z[2] and z[0] < box[2] and box[1] < z[3] and z[1] < box[3] for z in self.zones + [self.keep_out]):
                    continue
                if any(_seg_hits_rect(seg, box) for seg in near(*box)):
                    continue
                if any(_seg_cross((start, corner), seg, 0.02) for seg in near(min(start[0], corner[0]), min(start[1], corner[1]),
                                                                           max(start[0], corner[0]), max(start[1], corner[1]))
                       if seg is not None and math.dist(seg[0], start) > radius * 1.5 + 1.0):
                    # a leader may touch its own feature's outline but should not run across other lines
                    continue
                return start, corner, left, right_edge
        return self.leader_grid_spot(frame, centre, radius, width, segments)

    def leader_grid_spot(self, frame, centre, radius, width, segments):
        """When no ray from the feature is free (extension lines cut the view into strips): the nearest free text box anywhere
        within 64 mm, found on a 4 mm grid. The leader may cross a thin extension line, never the part or a dimension band."""
        from mtstudio.kernel.drawing_layout import _seg_cross, _seg_hits_rect
        fx0, fy0, fx1, fy1 = self.frame_rect
        thin = lambda z: min(z[2] - z[0], z[3] - z[1]) <= 1.5
        everyone, near = self.segment_index()
        bands = [z for z in self.zones if not thin(z)] + [self.keep_out] + [f.rect for f in self.frames.values() if f is not frame]
        ext = [z for z in self.zones if thin(z)]
        offsets = sorted(((math.hypot(dx, dy), dx, dy) for dx in range(-64, 65, 4) for dy in range(-64, 65, 4) if math.hypot(dx, dy) <= 64),
                         key=lambda t: t[0])
        height = CALLOUT_SIZE + 1.5
        for distance, dx, dy in offsets:
            if distance < radius + 6:
                continue
            left = centre[0] + dx
            box = (left, centre[1] + dy, left + width + 2, centre[1] + dy + height)
            if box[0] < fx0 + 4 or box[2] > fx1 - 4 or box[1] < fy0 + 4 or box[3] > fy1 - 4:
                continue
            if any(box[0] < z[2] and z[0] < box[2] and box[1] < z[3] and z[1] < box[3] for z in bands + ext):
                continue
            if any(_seg_hits_rect(seg, box) for seg in near(*box)):
                continue
            to_right = box[0] >= centre[0]
            corner = (box[0], box[1]) if to_right else (box[2], box[1])
            ux, uy = corner[0] - centre[0], corner[1] - centre[1]
            norm = math.hypot(ux, uy) or 1.0
            start = (centre[0] + radius * ux / norm, centre[1] + radius * uy / norm)
            line = (start, corner)
            lo_x, hi_x, lo_y, hi_y = min(start[0], corner[0]), max(start[0], corner[0]), min(start[1], corner[1]), max(start[1], corner[1])
            if any(_seg_cross(line, seg, 0.02) for seg in near(lo_x, lo_y, hi_x, hi_y) if math.dist(seg[0], start) > radius * 1.5 + 1.0):
                continue
            lo_x, hi_x, lo_y, hi_y = min(start[0], corner[0]), max(start[0], corner[0]), min(start[1], corner[1]), max(start[1], corner[1])
            if any(lo_x < z[2] and z[0] < hi_x and lo_y < z[3] and z[1] < hi_y and self._crosses(line, z) for z in bands):
                continue
            return start, corner, box[0], box[2]
        return None

    @staticmethod
    def _crosses(line, rect):
        from mtstudio.kernel.drawing_layout import _seg_hits_rect
        return _seg_hits_rect(line, rect, shrink=0.0)

    def leader(self, frame, start, text, role, index, centre=None, radius=None):
        """A callout: a leader from the feature to a shelf with the text. With the feature's `centre` and `radius` (mm on
        paper) it takes the first free place beside it; otherwise, or when none is free, it goes out of the view's
        top right corner."""
        from mtstudio.kernel.drawing_sheet import text_width
        width = text_width(text, CALLOUT_SIZE)
        spot = self.leader_spot(frame, centre, radius, width) if centre is not None else None
        if spot is not None:
            start, corner, left, right = spot
        else:
            x0, y0, x1, y1 = frame.rect
            corner = (max(x1, start[0]) + 6 + 3 * index, y1 + 5 + 6 * index)
            left, right = corner[0], corner[0] + width + 2
        self.out.line(start, corner, self.narrow, 'dimension', role, part='leader')
        self.arrow(start, (start[0] - corner[0], start[1] - corner[1]), role)
        self.out.line((left, corner[1]), (right, corner[1]), self.narrow, 'dimension', role, part='shelf')
        self.out.text(((left + 1) if corner[0] >= start[0] or spot is None else (right - 1), corner[1] + 1.0), text, CALLOUT_SIZE, 'dimension', role,
                      anchor='start' if corner[0] >= start[0] or spot is None else 'end')
        self.zones.append((min(start[0], corner[0], left) - 0.5, min(start[1], corner[1]) - 0.5, max(right, start[0]) + 0.5,
                           max(start[1], corner[1] + CALLOUT_SIZE + 1.5) + 0.5))

    def place_mate(self, mate):
        """The offset of a mate (how far a part was slid along the shared axis from where its frame meets the parent's) as a dimension in a
        view where the axis lies in the paper, from the mate point to the part's frame; the turn is stated in the interfaces table."""
        from mtstudio.kernel.drawing_features import axis_of
        axis = axis_of(mate['axis'])
        label = f'mate of part {mate["number"]}'
        if abs(mate['angle']) > 1e-9:
            self.record(label, f'turned {math.degrees(mate["angle"]):g} deg', 'note', detail='stated in the interfaces table')
        if abs(mate['offset']) <= 1e-9:
            return
        if axis is None:                     # an inclined axis: an aligned dimension in a view the axis lies parallel to, so its length reads true
            return self.place_inclined_mate(mate, label)
        frame = next((f for f in self.ordered() if f.along(axis)), None)
        if frame is None:
            self.record(label, f'offset {_mm(abs(mate["offset"]))}', 'missing', detail=f'no view shows the {axis} direction in the paper')
            return
        orientation = frame.along(axis)[0]
        p0 = tuple(mate['point'])
        p1 = tuple(c + mate['offset'] * u for c, u in zip(p0, mate['axis']))
        a, b = frame.paper(frame.local(p0)), frame.paper(frame.local(p1))
        text = _mm(abs(mate['offset']))
        side, offset = self.next_row(frame, orientation, (a[0], b[0]) if orientation == 'h' else (a[1], b[1]), text)
        role = f'view:{frame.id}:dim:{axis}:mate{mate["number"]}'
        self.axis_dimension(frame, a, b, orientation, side, offset, text, role)
        self.record(label, f'offset {text}', 'shown', frame.id, role, 'the mate offset: how far the part sits from where its frame meets the parent')

    def place_inclined_mate(self, mate, label):
        """A mate offset along an axis that is not x, y or z: an aligned dimension from the mate point to the part's frame, in a view (a
        principal view, else an auxiliary one) whose plane contains the axis, so the length on paper is the true offset."""
        from mtstudio.kernel.drawing_sheet import linear_dimension
        axis = tuple(mate['axis'])
        text = _mm(abs(mate['offset']))
        frame = next((f for f in [*self.ordered(), *self.aux_frames()] if abs(sum(a * b for a, b in zip(axis, f.n))) < 1e-6), None)
        if frame is None:
            self.record(label, f'offset {text}', 'unchecked', detail='no view has the mate axis in its plane: add an auxiliary view square to it')
            return
        p0 = tuple(mate['point'])
        p1 = tuple(c + mate['offset'] * u for c, u in zip(p0, axis))
        a, b = frame.paper(frame.local(p0)), frame.paper(frame.local(p1))
        if math.dist(a, b) < 1e-6:
            return
        cx, cy = (frame.rect[0] + frame.rect[2]) / 2, (frame.rect[1] + frame.rect[3]) / 2
        ux, uy = (b[0] - a[0]), (b[1] - a[1])
        side = 1 if (ux * ((a[1] + b[1]) / 2 - cy) - uy * ((a[0] + b[0]) / 2 - cx)) >= 0 else -1      # the offset line goes to the outer side
        offset = 9.0 * side
        role = f'view:{frame.id}:dim:mate{mate["number"]}'
        linear_dimension(self.out, a, b, offset, abs(mate['offset']) * 1000, self.narrow, role, text_size=CALLOUT_SIZE)
        n = (uy, -ux)
        norm = math.hypot(*n) or 1.0
        shift = (n[0] / norm * offset, n[1] / norm * offset)
        self.zones.append((min(a[0], b[0], a[0] + shift[0], b[0] + shift[0]) - 3, min(a[1], b[1], a[1] + shift[1], b[1] + shift[1]) - 3,
                           max(a[0], b[0], a[0] + shift[0], b[0] + shift[0]) + 3, max(a[1], b[1], a[1] + shift[1], b[1] + shift[1]) + 3))
        self.record(label, f'offset {text}', 'shown', frame.id, role, 'the mate offset along an inclined axis, true length in this view')

    def place_welds(self, welds):
        """Weld symbols (ISO 2553): for each distinct weld a leader from the weld to a reference line carrying the basic symbol for its type
        (fillet, square, V, single bevel, U, J, plug, spot, seam) on the arrow side (below the line) or the other side (above, with the
        identification line dashed), the leg or size to its left and the length to its right; a circle at the leader's foot says all
        round, a flag says field weld; equal welds share one symbol ("4X"). Drawn in the first view that has a weld's place.
        A weld with no place, or a type that is not known, is reported (missing, unchecked)."""
        from mtstudio.kernel.drawing_fabrication import WELD_LETTER, draw_contour, draw_weld_symbol
        from mtstudio.kernel.drawing_sheet import text_width
        groups = {}
        for weld in welds:
            groups.setdefault((weld['process'], weld['kind'], weld['size'], weld['length'], weld['side'], weld['all_around'], weld['field'],
                               weld.get('contour'), weld.get('finish')), []).append(weld)
        frames = self.ordered()
        symbol = 3.2
        for number, (key, members) in enumerate(groups.items(), 1):
            process, kind, size, length, side, all_around, field, contour, finish = key
            label = f'weld {kind} {process} {size} x {length}'.strip()
            known = members[0]['known']              # a type with no ISO 2553 symbol here is written out by name on the reference line
            placed = [w for w in members if w.get('at')]
            if not placed or not frames:
                for w in members:
                    self.record(label, 'weld symbol', 'missing', detail='the weld has no place in the model, so no view can point at it')
                continue
            frame = frames[0]
            centre = frame.paper(frame.local(tuple(placed[0]['at'])))
            letter = WELD_LETTER.get(kind, '')
            lead = f'{letter}{size.replace(" mm", "")}'
            numbers = sorted({w['number'] for w in members if w.get('number')})      # the W numbers of the weld table (audit TR-040)
            marked = ', '.join(f'W{n}' for n in numbers[:3]) + (f' + {len(numbers) - 3}' if len(numbers) > 3 else '')
            tail = f'{length.replace(" mm", "")}' if (kind in ('fillet', 'square', 'v', 'bevel', 'u', 'j', 'seam') or not known) else ''
            tail = f'{tail}  {marked}'.strip()
            name = '' if known else kind.upper()
            count = f'{len(members)}X ' if len(members) > 1 else ''
            sides = ('arrow', 'other') if side == 'both' else (side,)
            width = (text_width(count + lead, CALLOUT_SIZE) + 3.0 + ((symbol + 2.0 + (2.5 if finish else 0.0)) * len(sides) if known else text_width(name, CALLOUT_SIZE) + 2.0)
                     + (text_width(tail, CALLOUT_SIZE) + 3.0 if tail else 0.0) + 4.0)
            spot = self.leader_spot(frame, centre, 1.0, width)
            role = f'view:{frame.id}:weldsymbol:{number}'
            if spot is None:
                x0, y0, x1, y1 = frame.rect
                start, corner, left, right = centre, (x1 + 8, y1 - 8 * number), x1 + 8, x1 + 8 + width
            else:
                start, corner, left, right = spot
            y = corner[1]
            self.out.line(start, corner, self.narrow, 'dimension', role, part='leader')
            self.arrow(start, (start[0] - corner[0], start[1] - corner[1]), role)
            self.out.line((left, y), (right, y), self.narrow, 'dimension', role, part='shelf')
            if side != 'arrow':                               # the identification line, dashed, on the arrow side of the reference line
                self.out.line((left, y - 1.0), (right, y - 1.0), self.narrow, 'dimension', role, 'dashed', part='shelf')
            if all_around:
                self.out.circle(corner, 1.3, self.narrow, 'dimension', role)
            if field:
                self.out.polygon([(corner[0], corner[1]), (corner[0], corner[1] + 4.0), (corner[0] + 2.6, corner[1] + 3.0), (corner[0], corner[1] + 2.0)], 'dimension', role)
            cursor = left + 1.0
            if lead:
                self.out.text((cursor, y + 1.0), count + lead, CALLOUT_SIZE, 'dimension', role)
                cursor += text_width(count + lead, CALLOUT_SIZE) + 1.5
            if not known:                            # no symbol: the type's name stands where the symbol would, on the arrow side
                self.out.text((cursor, y - 1.0 - CALLOUT_SIZE), name, CALLOUT_SIZE, 'dimension', role)
                cursor += text_width(name, CALLOUT_SIZE) + 2.0
            for which in (sides if known else ()):
                sign = -1 if which == 'arrow' else 1
                used = draw_weld_symbol(self.out, kind, cursor, y, sign, symbol, role, self.narrow)
                if contour or finish:
                    draw_contour(self.out, contour, finish, cursor, y, sign, symbol, symbol, role, self.narrow)
                cursor += used + 0.8 + (2.5 if finish else 0.0)
            if tail:
                self.out.text((cursor + 0.7, y + 1.0), tail, CALLOUT_SIZE, 'dimension', role)
            reach = symbol + (2.5 if contour or finish else 0.5)
            self.zones.append((min(start[0], left) - 0.5, min(start[1], y - reach) - 0.5, max(right, start[0]) + 0.5,
                               max(start[1], y + CALLOUT_SIZE + 1.5, y + reach) + 0.5))
            for w in members:
                self.record(label, 'weld symbol', 'shown', frame.id, role,
                            f'{kind} weld symbol, ISO 2553' if known else f'no ISO 2553 symbol for {kind!r} here: its name is written on the reference line and in the weld table')

    def centre_mark(self, frame, centre_model, radius, role):
        cx, cy = frame.paper(frame.local(centre_model))
        r = radius * frame.scale + 2.0
        self.out.line((cx - r, cy), (cx + r, cy), self.narrow, 'centre', role, 'chain')
        self.out.line((cx, cy - r), (cx, cy + r), self.narrow, 'centre', role, 'chain')

    def centre_line(self, frame, start_model, end_model, role):
        a, b = frame.paper(frame.local(start_model)), frame.paper(frame.local(end_model))
        length = math.dist(a, b)
        if length < 1e-6:
            return
        u = ((b[0] - a[0]) / length, (b[1] - a[1]) / length)
        self.out.line((a[0] - u[0] * 2, a[1] - u[1] * 2), (b[0] + u[0] * 2, b[1] + u[1] * 2), self.narrow, 'centre', role, 'chain')

    # ------------------------------------------------------------ anchors
    @staticmethod
    def _anchors(points, coordinate, index, frame):
        return [p for p in points if abs(p[index] - coordinate) <= max(TOL * 10, 2e-6 * max(1.0, abs(coordinate)))]

    def choose(self, item):
        """The view that shows a coordinate: ((frame, orientation, coordinate, anchors) or None, status).

        `shown`: an edge of the finished part lies there and is visible; `hidden`: it is only on hidden lines (or a
        hole centre is not in a view looking along the hole); None with `missing`: no view has the axis in the paper."""
        axis, value = item['axis'], item['value']
        chosen, status = None, 'missing'
        frames = self.ordered()
        if item.get('centre_axis') and axis_of(item['centre_axis']) is None:
            # an inclined hole: its entry point lies on a visible face, so any view with this axis in the paper locates it
            for frame in frames:
                way = frame.along(axis)
                if way is not None:
                    local = frame.local(item['point'])
                    return (frame, way[0], local[0 if way[0] == 'h' else 1], local), 'shown'
        if item.get('centre_axis'):       # a hole or boss centre: in the view looking along it, where it is a circle
            frames = sorted(frames, key=lambda f: 0 if f.looks_along(item['centre_axis']) else 1)
        for frame in frames:
            way = frame.along(axis)
            if way is None:
                continue
            orientation, sign = way
            index = 0 if orientation == 'h' else 1
            local = frame.local(item['point'] if item.get('point') else tuple(value if a == axis else 0.0 for a in 'xyz'))
            coordinate = local[index]
            if item.get('centre_axis'):
                if frame.looks_along(item['centre_axis']):
                    # a blind hole is seen as a circle only from the side it opens on (frame.n points at the viewer); from the other side only its
                    # hidden lines show it, and a section is what shows it (a hole in the right face, drawn with front, top and left views)
                    if item.get('opens') and _dot(frame.n, item['opens']) <= 1e-9:
                        if chosen is None:
                            chosen, status = (frame, orientation, coordinate, local), 'hidden'
                        continue
                    return (frame, orientation, coordinate, local), 'shown'
                if chosen is None:
                    chosen, status = (frame, orientation, coordinate, local), 'hidden'
                continue
            visible = self._anchors(frame.visible, coordinate, index, frame)
            if visible:
                return (frame, orientation, coordinate, visible), 'shown'
            if chosen is None and self._anchors(frame.hidden, coordinate, index, frame):
                chosen, status = (frame, orientation, coordinate, self._anchors(frame.hidden, coordinate, index, frame)), 'hidden'
        return chosen, status

    def place_coordinates(self, coords, datum, defer_small=False):
        """Baseline dimensions for every required coordinate, view by view. With `defer_small`, a dimension that would be
        under 3 mm on paper is not drawn but kept in `self.deferred`, for a detail view to show enlarged (or, if there is
        no room for one, for `flush_deferred` to draw in its own view)."""
        plan = {}                             # (view, orientation) -> [(t, anchor_paper, item)]
        # a feature with many coordinates on one axis (a sprocket's teeth, a spline, a lofted surface) is stated by its extremes there:
        # every vertex of a 50-tooth ring dimensioned filled the sheet with hundreds of ordinates (RoadBike drawings)
        many = {}
        for item in coords:
            many.setdefault((item['feature'], item['axis']), []).append(item['value'])
        crowded = {key: (min(values), max(values)) for key, values in many.items() if len(set(round(v, 6) for v in values)) > MAX_FEATURE_COORDINATES}
        for item in coords:
            axis, value = item['axis'], item['value']
            label = f'{axis} {_mm(value - datum["xyz".index(axis)])}'
            ends = crowded.get((item['feature'], axis))
            if ends and min(abs(value - ends[0]), abs(value - ends[1])) > TOL:
                self.record(item['feature'], label, 'note', detail=f'one of more than {MAX_FEATURE_COORDINATES} points of this outline on the {axis} axis: '
                            'its extremes are dimensioned and the outline is stated by its feature')
                continue
            if abs(value - datum['xyz'.index(axis)]) <= TOL * 10:
                self.record(item['feature'], label, 'datum', detail='on the datum face')
                continue
            t, bounds = item.get('sheet_thickness'), item.get('sheet_bounds')
            if t and bounds and (abs(abs(value - bounds[0]) - t) <= 1e-7 or abs(abs(bounds[1] - value) - t) <= 1e-7):
                self.record(item['feature'], label, 'note', detail='the sheet thickness, stated in the notes')
                continue
            point = item.get('point') or tuple(value if a == axis else 0.0 for a in 'xyz')
            if any(f.breaks and f.along(axis) and f.in_break(point) for f in self.ordered()):
                self.record(item['feature'], label, 'shown', detail='one of a row of equal holes whose middle is left out of the view: '
                            'the callout counts them and the pitch is dimensioned')
                continue
            chosen, status = self.choose(item)
            if chosen is None:
                if any(f.along(axis) for f in self.ordered()):
                    # the axis is in the paper, but no edge of the finished part lies at this coordinate: it belongs to
                    # a cutting tool or a face that a later operation removed, so there is nothing to dimension
                    self.record(item['feature'], label, 'absorbed', detail='not an edge of the finished part')
                else:
                    self.record(item['feature'], label, 'missing', detail=f'no view shows the {axis} direction in the paper')
                continue
            frame, orientation, coordinate, anchors = chosen
            plan.setdefault((frame.id, orientation), []).append((coordinate, anchors, item, status, label))
        for (view_id, orientation), rows in plan.items():
            frame = self.frames[view_id]
            index = 0 if orientation == 'h' else 1
            datum_t = frame.local(tuple(datum))[index]
            rows.sort(key=lambda row: abs(row[0] - datum_t))
            seen, entries = [], []
            for coordinate, anchors, item, status, label in rows:
                if any(abs(coordinate - other) <= TOL * 10 for other in seen):   # the same coordinate from two features
                    self.record(item['feature'], label, status, view_id, detail='same dimension as another feature')
                    continue
                seen.append(coordinate)
                entries.append({'frame': frame, 'orientation': orientation, 'coordinate': coordinate, 'anchors': anchors, 'item': item,
                                'status': status, 'label': label, 'datum_t': datum_t})
            if self.ordinate and entries:
                self.draw_ordinate(frame, orientation, entries, datum_t)
                continue
            for entry in [e for e in entries if e['item'].get('tolerance')]:      # a toleranced size stands as its own dimension, not as a step of a chain
                self.draw_coordinate(**entry)
                entries.remove(entry)
            if not entries:
                continue
            positions = sorted(abs(e['coordinate'] - datum_t) for e in entries)
            steps = sorted(b - a for a, b in zip([0.0] + positions, positions))
            # a chain only helps if its steps are readable: the typical one long enough to read, and every one it draws long
            # enough for its arrows inside. The steps of a chain share one line, so a shorter step's arrows, outside it on
            # tails, would lie over its neighbours (the steps under SMALL_ON_PAPER go to a detail view and leave a gap).
            drawn = [step * frame.scale for step in steps if not (defer_small and step * frame.scale < SMALL_ON_PAPER)]
            if len(entries) > CHAIN_AFTER and steps[len(steps) // 2] * frame.scale >= CHAIN_MIN_STEP and drawn and min(drawn) >= ARROWS_INSIDE:
                self.draw_chain(frame, orientation, entries, datum_t, defer_small)
                continue
            for entry in entries:
                if defer_small and entry['status'] == 'shown' and abs(entry['coordinate'] - datum_t) * frame.scale < SMALL_ON_PAPER:
                    self.deferred.append(entry)
                else:
                    self.draw_coordinate(**entry)

    def draw_ordinate(self, frame, orientation, entries, datum_t):
        """Ordinate dimensions (ISO 129-1): every coordinate on one axis of a view stated from a common datum, as a value at
        the end of an extension line, with no dimension lines or arrows, one row for the whole view. The datum is marked 0.
        A value too near its neighbour is set one step further out."""
        from mtstudio.kernel.drawing_sheet import text_width
        index, other = (0, 1) if orientation == 'h' else (1, 0)
        spot = (lambda t: frame.paper((t, 0.0))[0]) if orientation == 'h' else (lambda t: frame.paper((0.0, t))[1])
        ordered = sorted(entries, key=lambda e: e['coordinate'])
        lo = min(spot(datum_t), spot(ordered[0]['coordinate']))
        hi = max(spot(datum_t), spot(ordered[-1]['coordinate']))
        side, offset = self.next_row(frame, orientation, (lo, hi), '', arrows=False)
        x0, y0, x1, y1 = frame.rect
        if orientation == 'h':
            level = y0 - offset if side == 'below' else y1 + offset
            step = -1 if side == 'below' else 1
            edge = y0 if side == 'below' else y1
        else:
            level = x1 + offset if side == 'right' else x0 - offset
            step = 1 if side == 'right' else -1
            edge = x1 if side == 'right' else x0
        narrow, previous, lifted = self.narrow, None, False

        def one(position, start, text, role):
            nonlocal previous, lifted
            near = previous is not None and abs(position - previous) < 4.8
            lifted = (not lifted) if near else False
            previous = position
            width = text_width(text, CALLOUT_SIZE)
            reach = 2.0 + (width + 3.0 if lifted else 0.0)
            if orientation == 'h':
                end = level + step * reach
                self.out.line((position, start + step * 1.0), (position, end + step * (width + 1.5 if not lifted else width + 1.5)), narrow,
                              'dimension', role, part='ext')
                text_start = end + step * 1.5 if step > 0 else end - 1.5 - width
                self.out.text((position - 1.0, text_start), text, CALLOUT_SIZE, 'dimension', role, anchor='start', rotate=90)
                self.zones.append((position - CALLOUT_SIZE - 0.5, min(start, end, end + step * (width + 1.5)) - 0.5,
                                   position + 1.5, max(start, end, end + step * (width + 1.5)) + 0.5))
            else:
                end = level + step * reach
                self.out.line((start + step * 1.0, position), (end, position), narrow, 'dimension', role, part='ext')
                if step > 0:
                    self.out.text((end + 1.5, position - 1.2), text, CALLOUT_SIZE, 'dimension', role, anchor='start')
                else:
                    self.out.text((end - 1.5, position - 1.2), text, CALLOUT_SIZE, 'dimension', role, anchor='end')
                self.zones.append((min(start, end - width - 1.5) - 0.5, position - CALLOUT_SIZE, max(start, end + width + 1.5) + 0.5, position + 1.5))
        one(spot(datum_t), edge, '0', f'view:{frame.id}:ord:{entries[0]["item"]["axis"]}:0')
        for entry in ordered:
            value = _toleranced(entry['item'], _mm(frame.span(entry['coordinate'], datum_t, index)))
            anchors = entry['anchors']
            if isinstance(anchors, tuple):
                point = frame.paper(anchors)
            else:
                pick = min if side in ('below', 'left') else max
                point = frame.paper(pick(anchors, key=lambda p: p[other]))
            role = f'view:{frame.id}:ord:{entry["item"]["axis"]}:{value}'
            one(point[0] if orientation == 'h' else point[1], point[1] if orientation == 'h' else point[0], value, role)
            self.record(entry['item']['feature'], entry['label'], entry['status'], frame.id, role,
                        'ordinate dimension' + ('; measured on hidden lines: a section view would show it' if entry['status'] == 'hidden' else ''))

    def draw_chain(self, frame, orientation, entries, datum_t, defer_small):
        """Many coordinates on one axis: one row of successive sizes from the datum outwards (a chain), and one row for the
        overall size. Each size is the step from the previous coordinate, so the sheet carries n dimensions in two rows
        instead of n stacked rows; every position is still the sum of the steps, and the overall size closes the chain."""
        index, other = (0, 1) if orientation == 'h' else (1, 0)
        spot = (lambda t: frame.paper((t, 0.0))[0]) if orientation == 'h' else (lambda t: frame.paper((0.0, t))[1])
        ordered = sorted(entries, key=lambda e: abs(e['coordinate'] - datum_t))
        first, last = spot(datum_t), spot(ordered[-1]['coordinate'])
        side, offset = self.next_row(frame, orientation, (first, last), '')
        x0, y0, x1, y1 = frame.rect

        def feature_point(entry):
            anchors = entry['anchors']
            if isinstance(anchors, tuple):
                return frame.paper(anchors)
            pick = min if side in ('below', 'left') else max
            return frame.paper(pick(anchors, key=lambda p: p[other]))
        if orientation == 'h':
            edge = (spot(datum_t), y0 if side == 'below' else y1)
        else:
            edge = (x1 if side == 'right' else x0, spot(datum_t))
        previous_t, previous_point, drawn = datum_t, edge, False
        for entry in ordered:
            t = entry['coordinate']
            end = feature_point(entry)
            step = abs(t - previous_t)
            role = f'view:{frame.id}:dim:{entry["item"]["axis"]}:{_mm(frame.span(t, datum_t, index))}'
            if defer_small and entry['status'] == 'shown' and step * frame.scale < SMALL_ON_PAPER:
                self.deferred.append(dict(entry, datum_t=previous_t))   # a detail view will show this small step enlarged
            else:
                self.axis_dimension(frame, previous_point, end, orientation, side, offset, _mm(frame.span(t, previous_t, index)), role, skip_start=drawn)
                final = 'small' if entry['status'] == 'shown' and step * frame.scale < SMALL_ON_PAPER else entry['status']
                detail = {'hidden': 'measured on hidden lines: a section view would show it',
                          'small': f'{step * frame.scale:.1f} mm on paper: a detail view would show it'}.get(final, '')
                self.record(entry['item']['feature'], entry['label'], final, frame.id, role, ('chain: ' + detail) if detail else 'chain dimension: the step from the previous coordinate')
                drawn = True
            previous_t, previous_point = t, end
        # the overall size closes the chain (skipped when there is a single step)
        total = abs(ordered[-1]['coordinate'] - datum_t)
        if len(ordered) > 1 and total * frame.scale >= SMALL_ON_PAPER:
            true_total = frame.span(ordered[-1]['coordinate'], datum_t, index)
            side2, offset2 = self.next_row(frame, orientation, (first, last), _mm(true_total))
            end_point = feature_point(ordered[-1])
            start2 = (spot(datum_t), y0 if side2 == 'below' else y1) if orientation == 'h' else (x1 if side2 == 'right' else x0, spot(datum_t))
            self.axis_dimension(frame, start2, end_point, orientation, side2, offset2, _mm(true_total),
                                f'view:{frame.id}:dim:{ordered[-1]["item"]["axis"]}:overall')

    def draw_coordinate(self, frame, orientation, coordinate, anchors, item, status, label, datum_t, detail_note=''):
        """One baseline dimension, from the datum to the coordinate, stacked outside `frame`; records the report row."""
        index = 0 if orientation == 'h' else 1
        axis = item['axis']
        spot = (lambda t: frame.paper((t, 0.0))[0]) if orientation == 'h' else (lambda t: frame.paper((0.0, t))[1])
        true = frame.span(coordinate, datum_t, index)
        text = _toleranced(item, _mm(true))
        side, offset = self.next_row(frame, orientation, (spot(datum_t), spot(coordinate)), text)
        if isinstance(anchors, tuple):    # a centre: the point itself
            anchor_local = anchors
        else:
            other = 1 - index
            pick = min if side in ('below', 'left') else max
            anchor_local = pick(anchors, key=lambda p: p[other])
        anchor = frame.paper(anchor_local)
        x0, y0, x1, y1 = frame.rect
        if orientation == 'h':
            edge_y = y0 if side == 'below' else y1
            datum_point = (frame.paper((datum_t, 0.0))[0], edge_y)
        else:
            edge_x = x1 if side == 'right' else x0
            datum_point = (edge_x, frame.paper((0.0, datum_t))[1])
        role = f'view:{frame.id}:dim:{axis}:{_mm(true)}'
        self.axis_dimension(frame, datum_point, anchor, orientation, side, offset, text, role)
        paper = abs(coordinate - datum_t) * frame.scale
        final = 'small' if status == 'shown' and paper < SMALL_ON_PAPER else status
        detail = detail_note or {'hidden': 'measured on hidden lines: a section view would show it',
                                 'small': f'{paper:.1f} mm on paper: a detail view would show it'}.get(final, '')
        self.record(item['feature'], label, final, frame.id, role, detail)

    # ------------------------------------------------------------ details
    def occupied(self):
        """A set of 4 mm cells of the sheet that are taken: the views, the title block and every drawn item."""
        from mtstudio.kernel.drawing_sheet import text_width
        cells, cell = set(), 4.0

        def mark(x0, y0, x1, y1):
            for ix in range(int(x0 // cell), int(x1 // cell) + 1):
                for iy in range(int(y0 // cell), int(y1 // cell) + 1):
                    cells.add((ix, iy))
        for frame in self.frames.values():
            x0, y0, x1, y1 = frame.rect
            mark(x0 - 3, y0 - 3, x1 + 3, y1 + 3)
        mark(*self.keep_out)
        for item in self.out.items:
            if item['layer'] in ('frame', 'titleblock'):
                continue
            if item['kind'] in ('polyline', 'polygon'):
                xs, ys = [p[0] for p in item['points']], [p[1] for p in item['points']]
            elif item['kind'] == 'circle':
                (cx, cy), r = item['centre'], item['radius']
                xs, ys = [cx - r, cx + r], [cy - r, cy + r]
            else:
                x, y = item['position']
                w, h = text_width(item['text'], item['size']), item['size'] * 1.3
                if item.get('rotate'):
                    w, h = h, w
                left = x - w / 2 if item['anchor'] == 'middle' else x - w if item['anchor'] == 'end' else x
                xs, ys = [left, left + w], [y - (w / 2 if item.get('rotate') else 0), y + (w / 2 if item.get('rotate') else h)]
            mark(min(xs) - 1, min(ys) - 1, max(xs) + 1, max(ys) + 1)
        return cells, cell

    def free_spot(self, width, height, cells_cell):
        cells, cell = cells_cell
        fx0, fy0, fx1, fy1 = self.frame_rect
        nx, ny = math.ceil(width / cell), math.ceil(height / cell)
        top = int((fy1 - 3) // cell) - ny
        for iy in range(top, int((fy0 + 3) // cell) - 1, -1):
            for ix in range(int((fx0 + 3) // cell), int((fx1 - 3) // cell) - nx + 1):
                if all((ix + dx, iy + dy) not in cells for dx in range(nx) for dy in range(ny)):
                    return (ix * cell, iy * cell, ix * cell + width, iy * cell + height)
        return None

    def make_details(self, letters, manual=(), auto=True):
        """Group the deferred small dimensions into detail views, each drawn enlarged in free space with its dimensions.
        `manual` are details written in the drawing source ({'letter', 'parent', 'centre', 'radius', 'scale'}): drawn
        where they say, taking the deferred dimensions that fall inside. Returns [{'letter', 'scale', 'rect'}]; what
        finds no room stays deferred."""
        manual_clusters = []
        for spec in manual:
            parent = self.frames.get(spec['parent'])
            if parent is None or parent.kind == 'detail':
                self.problems.append(f'Detail {spec["letter"]}: view {spec["parent"]} is not on the sheet')
                continue
            from fractions import Fraction
            from mtstudio.kernel.drawing_sections import detail_scale
            ratio = float(Fraction(spec['scale'].replace(':', '/'))) if spec.get('scale') else float(detail_scale(parent.scale / 1000, 2 * spec['radius']))
            manual_clusters.append({'frame': parent, 'entries': [], 'fixed': (parent.local(spec['centre']), spec['radius'], ratio),
                                    'letter': spec['letter']})
        from fractions import Fraction
        from mtstudio.kernel.drawing_sections import MAX_DETAILS, clip_to_disc, detail_scale
        from mtstudio.kernel.drawing_sheet import VIEW_DIRECTIONS, scale_label
        clusters = list(manual_clusters)
        for entry in self.deferred:
            frame, orientation = entry['frame'], entry['orientation']
            index, other = (0, 1) if orientation == 'h' else (1, 0)
            anchors = entry['anchors']
            points = [anchors] if isinstance(anchors, tuple) else anchors
            mid_other = sum(p[other] for p in points) / len(points)
            region = []
            for t in (entry['datum_t'], entry['coordinate']):
                point = [0.0, 0.0]
                point[index], point[other] = t, mid_other
                region.append(tuple(point))
            middle = tuple((a + b) / 2 for a, b in zip(*region))
            taken = next((m for m in manual_clusters if m['frame'] is frame and math.dist(m['fixed'][0], middle) <= m['fixed'][1]), None)
            if taken is not None:
                taken['entries'].append(entry)
                continue
            for cluster in clusters:
                if 'fixed' in cluster:
                    continue
                near = math.dist(cluster['centre'], tuple((a + b) / 2 for a, b in zip(*region)))
                if cluster['frame'] is frame and near < 2.5 * max(cluster['span'], abs(entry['coordinate'] - entry['datum_t'])):
                    cluster['entries'].append(entry)
                    cluster['region'] += region
                    break
            else:
                clusters.append({'frame': frame, 'entries': [entry], 'region': list(region),
                                 'centre': tuple((a + b) / 2 for a, b in zip(*region)),
                                 'span': abs(entry['coordinate'] - entry['datum_t'])})
        made, remaining, occupied = [], [], None
        for cluster in clusters:
            frame = cluster['frame']
            fixed = cluster.get('fixed')
            if fixed:
                centre, radius, ratio = fixed
            else:
                xs, ys = [p[0] for p in cluster['region']], [p[1] for p in cluster['region']]
                centre = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2)
                size = max(max(xs) - min(xs), max(ys) - min(ys), 1e-4)
                radius = max(0.5 * math.hypot(max(xs) - min(xs), max(ys) - min(ys)) * 1.4, 0.003, 4.0 / frame.scale)
                ratio = float(detail_scale(frame.scale / 1000, size))
            window = min(55.0, radius * ratio * 1000)            # paper radius of the detail, mm
            radius = window / (ratio * 1000)
            if not fixed and (not auto or sum(1 for m in made if not m.get('manual')) >= MAX_DETAILS or not letters):
                remaining += cluster['entries']
                continue
            occupied = occupied or self.occupied()
            pad = 16.0
            spot = self.free_spot(2 * window + 2 * pad, 2 * window + 2 * pad + 8.0, occupied)
            if spot is None:
                if fixed:       # written in the source: say so, instead of leaving it out without a word (pass 27)
                    self.problems.append(f'Detail {cluster["letter"]}: no room on the sheet for it at scale {scale_label(Fraction(ratio).limit_denominator(100))}; a larger sheet or a smaller scale would fit it')
                remaining += cluster['entries']
                continue
            letter = cluster['letter'] if fixed else letters.pop(0)
            cx, cy = (spot[0] + spot[2]) / 2, spot[3] - pad - window
            rect = (cx - window, cy - window, cx + window, cy + window)
            extent = (centre[0] - radius, centre[1] - radius, centre[0] + radius, centre[1] + radius)
            lines = {key: clip_to_disc(frame.lines[key], centre, radius) for key in ('visible', 'tangent', 'hidden')}
            detail = ViewFrame(letter, frame.direction, (frame.n, frame.x), rect, extent, ratio * 1000, lines, kind='detail')
            self.frames[letter] = detail
            role = f'view:{letter}'
            narrow, wide = self.narrow, self.narrow * 2
            for key, width, layer, kind in (('hidden', narrow, 'hidden', 'dashed'), ('tangent', narrow, 'tangent', 'continuous'),
                                            ('visible', wide, 'visible', 'continuous')):
                for line in lines[key]:
                    self.out.polyline([detail.paper(p) for p in line], width, layer, role, kind)
            self.out.circle((cx, cy), window, narrow, 'detail', role)
            label = f'{letter}  ({scale_label(Fraction(ratio).limit_denominator(100))})'
            self.out.text((cx, rect[1] - 9.0), label, 5.0, 'text', role + ':label', anchor='middle', bold=True)
            px, py = frame.paper(centre)
            pr = radius * frame.scale
            self.out.circle((px, py), pr, narrow, 'detail', f'view:{frame.id}:detail:{letter}')
            tip = (px + pr * 0.7071, py + pr * 0.7071)
            self.out.line(tip, (tip[0] + 6, tip[1] + 6), narrow, 'detail', f'view:{frame.id}:detail:{letter}')
            self.out.text((tip[0] + 7.5, tip[1] + 6), letter, 5.0, 'detail', f'view:{frame.id}:detail:{letter}', anchor='middle', bold=True)
            note = f'enlarged in detail {letter} ({scale_label(Fraction(ratio).limit_denominator(100))})'
            for entry in cluster['entries']:
                anchors = entry['anchors']
                if not isinstance(anchors, tuple):
                    inside = [p for p in anchors if math.dist(p, centre) <= radius]
                    anchors = inside or [(entry['coordinate'] if entry['orientation'] == 'h' else centre[0],
                                          entry['coordinate'] if entry['orientation'] == 'v' else centre[1])]
                self.draw_coordinate(detail, entry['orientation'], entry['coordinate'], anchors, entry['item'], 'shown', entry['label'],
                                     entry['datum_t'], detail_note=note)
            made.append({'letter': letter, 'scale': scale_label(Fraction(ratio).limit_denominator(100)), 'rect': rect,
                         'manual': bool(fixed), 'parent': frame.id, 'centre': frame.model_point(centre), 'radius': radius,
                         'ratio': ratio})
            occupied = None
        self.deferred = remaining
        return made

    def flush_deferred(self):
        """Draw, in their own views, the small dimensions that found no detail view (recorded as small)."""
        for entry in self.deferred:
            self.draw_coordinate(**entry)
        self.deferred = []

    def place_between(self, reference, datum):
        """`dimension D1 between Part.bottom and Part.top;`: the distance between two named parallel planes, in a view where
        their axis lies in the paper. A name that no longer exists is reported as missing, so a release is refused."""
        label = f'{reference["id"]}: {reference["names"][0]} to {reference["names"][1]}'
        (plane_a, point_a), (plane_b, point_b) = reference['ends']
        for name, plane in zip(reference['names'], (plane_a, plane_b)):
            if plane is None:
                self.record(label, 'distance', 'missing', detail=f'the face {name} is not in the model (not found by name, nor a plane along x, y or z)')
                return
        if plane_a[0] != plane_b[0]:
            self.record(label, 'distance', 'missing', detail='the two faces are not parallel: a distance needs two planes facing the same axis')
            return
        axis = plane_a[0]
        if abs(plane_a[1] - plane_b[1]) < TOL * 10:
            self.record(label, 'distance', 'missing', detail='the two faces are the same plane')
            return
        item = {'axis': axis, 'value': plane_b[1], 'point': point_b, 'feature': label}
        chosen, status = self.choose(item)
        if chosen is None:
            self.record(label, 'distance', 'missing', detail=f'no view shows the {axis} direction in the paper')
            return
        frame, orientation, coordinate, anchors = chosen
        index = 0 if orientation == 'h' else 1
        datum_t = frame.local(point_a)[index]
        self.draw_coordinate(frame, orientation, coordinate, anchors, item, status, f'distance {_mm(abs(plane_b[1] - plane_a[1]))}', datum_t,
                             detail_note='between named faces ' + ' and '.join(reference['names']))

    def place_toleranced(self, rows):
        """Toleranced lengths that do not start at the datum: a dimension of their own between the two faces (drawing_tolerances)."""
        for row in rows:
            item = {**(row.get('drawn') or row['item']), 'axis': row['axis'], 'value': row['to'], 'feature': 'toleranced size', 'tolerance': row['tolerance']}
            chosen, status = self.choose(item)
            label = f'{row["axis"]} {_mm(row["to"] - row["from"])} {row["tolerance"]}'.strip()
            if chosen is None:
                self.record('toleranced size', label, 'missing', detail=f'no view shows the {row["axis"]} direction in the paper')
                self.problems.append(f'The size {_mm(row["to"] - row["from"])} {row["tolerance"]}'.strip() + ' is not on the sheet: no view shows it.')
                continue
            frame, orientation, coordinate, anchors = chosen
            start = tuple(row['from'] if axis == row['axis'] else value for axis, value in zip('xyz', row['point'] or (0.0, 0.0, 0.0)))
            self.draw_coordinate(frame, orientation, coordinate, anchors, item, status, label, frame.local(start)[0 if orientation == 'h' else 1])

    def place_holes(self, holes):
        from mtstudio.kernel.drawing_hand_holes import take
        groups = {}
        for hole in holes:
            key = (hole.get('text'), hole.get('axis_name'), round(hole.get('radius') or 0, 9))
            groups.setdefault(key, []).append(hole)
        counter = {}
        for (text, axis_name, _), members in groups.items():
            first = members[0]
            label = (f'{len(members)}X ' if len(members) > 1 else '') + text
            circle_view = next((f for f in [*self.ordered(), *self.aux_frames()] if f.looks_along(first['axis'])), None)
            for frame in self.ordered():
                if axis_name and frame.along(axis_name):
                    for hole in members:
                        if not frame.in_break(hole['start']):
                            self.centre_line(frame, hole['start'], hole['end'], f'view:{frame.id}:centre:{hole["label"]}')
            by_hand = take(self.hand_holes, label, [(hole['start'], hole['axis'], hole.get('radius')) for hole in members], text) if self.hand_holes else None
            if circle_view is None and by_hand:
                for hole in members:
                    self.record(hole['label'], 'size ' + text, 'shown', by_hand[1], by_hand[0])
                continue
            if circle_view is None:
                for hole in members:
                    self.record(hole['label'], 'size ' + text, 'hidden' if axis_name else 'missing',
                                detail='no view looks along the hole: add one, or a section through its axis' if axis_name
                                else 'the hole is inclined: it needs an auxiliary view (auxiliary auto;)')
                continue
            for hole in members:
                if not circle_view.in_break(hole['start']):
                    self.centre_mark(circle_view, hole['start'], hole.get('radius') or 0.002, f'view:{circle_view.id}:centre:{hole["label"]}')
                    for end in hole.get('ends') or ():      # a slot: its two end centres too
                        self.centre_mark(circle_view, end, hole['radius'], f'view:{circle_view.id}:centre:{hole["label"]}')
                    if hole.get('tag'):   # the hole table's tag, beside the centre mark
                        px, py = circle_view.paper(circle_view.local(hole['start']))
                        reach = (hole.get('radius') or 0.002) * circle_view.scale + 2.5
                        self.out.text((px + reach * 0.7, py - reach * 0.7 - 2.0), hole['tag'], 2.5, 'text', f'view:{circle_view.id}:tag:{hole["label"]}')
            if by_hand:
                for hole in members:
                    self.record(hole['label'], 'size ' + text, 'shown', by_hand[1], by_hand[0])
                continue
            radius = (first.get('radius') or 0.002) * circle_view.scale
            cx, cy = max((circle_view.paper(circle_view.local(at)) for at in first.get('ends') or [first['start']]), key=sum)      # a slot: from its upper or right end
            start = (cx + radius * math.cos(math.radians(45)), cy + radius * math.sin(math.radians(45)))
            index = counter.get(circle_view.id, 0)
            counter[circle_view.id] = index + 1
            role = f'view:{circle_view.id}:callout:{first["label"]}'
            self.leader(circle_view, start, label, role, index, centre=(cx, cy), radius=radius)
            for hole in members:
                self.record(hole['label'], 'size ' + text, 'shown', circle_view.id, role)

    def place_rounds(self, feature):
        """Bosses (circles) and arcs: Ø or R called out in the view looking along their axis."""
        from mtstudio.kernel.drawing_hand_holes import take
        counter = 0
        for kind, items in (('Ø', feature['circles'] + feature['holes']), ('R', feature['arcs'])):
            for item in items:
                size = 2 * item['radius'] if kind == 'Ø' else item['radius']
                text = _toleranced(item, f'{kind}{_mm(size)}')
                frame = next((f for f in [*self.ordered(), *self.aux_frames()] if f.looks_along(item['axis'])), None)
                if frame is None:
                    self.record(feature['label'], text, 'missing', detail='no view looks along its axis')
                    continue
                cx, cy = frame.paper(frame.local(item['centre']))
                r = item['radius'] * frame.scale
                role = f'view:{frame.id}:callout:{feature["label"]}:{counter}'
                by_hand = take(self.hand_holes, text, [(item['centre'], item['axis'], item['radius'])]) if kind == 'Ø' and self.hand_holes else None
                if by_hand:
                    self.centre_mark(frame, item['centre'], item['radius'], role)
                    self.record(feature['label'], text, 'shown', by_hand[1], by_hand[0])
                    counter += 1
                    continue
                self.leader(frame, (cx + r * 0.7071, cy + r * 0.7071), text, role, self.rows.get((frame.id, 'callouts'), 0), centre=(cx, cy), radius=r)
                self.rows[(frame.id, 'callouts')] = self.rows.get((frame.id, 'callouts'), 0) + 1
                if kind == 'Ø':
                    self.centre_mark(frame, item['centre'], item['radius'], role)
                self.record(feature['label'], text, 'shown', frame.id, role)
                counter += 1

    @staticmethod
    def _vertex_visible(frame, point):
        x, y = frame.local(point)
        return any(abs(q[0] - x) < 1e-6 and abs(q[1] - y) < 1e-6 for q in frame.visible)

    def place_diameters(self, feature):
        """Turned diameters, as Ø dimensions across the axis in a view where the axis lies in the paper."""
        axis_name = axis_of(feature['axis'])
        for item in sorted(feature['diameters'], key=lambda d: d['radius']):
            text = _toleranced(item, f'Ø{_mm(2 * item["radius"])}')
            candidates = [f for f in self.ordered() if axis_name and f.along(axis_name)]
            frame = next((f for f in candidates if item.get('point') and self._vertex_visible(f, item['point'])), None) or \
                (candidates[0] if candidates else None)
            if frame is None:
                self.record(feature['label'], text, 'missing', detail='no view shows the turned profile')
                continue
            orientation = 'v' if frame.along(axis_name)[0] == 'h' else 'h'
            across = frame.x if orientation == 'h' else frame.y
            centre = item['centre']
            a = tuple(c - item['radius'] * u for c, u in zip(centre, across))
            b = tuple(c + item['radius'] * u for c, u in zip(centre, across))
            pa, pb = frame.paper(frame.local(a)), frame.paper(frame.local(b))
            side, offset = self.next_row(frame, orientation, (pa[0], pb[0]) if orientation == 'h' else (pa[1], pb[1]), text)
            role = f'view:{frame.id}:dia:{_mm(2 * item["radius"])}'
            self.axis_dimension(frame, frame.paper(frame.local(a)), frame.paper(frame.local(b)), orientation, side, offset, text, role)
            self.record(feature['label'], text, 'shown', frame.id, role)
        if axis_name:
            for frame in self.ordered():
                if frame.along(axis_name):
                    lo = min((d['centre'] for d in feature['diameters']), key=lambda c: _dot(c, feature['axis']), default=None)
                    hi = max((d['centre'] for d in feature['diameters']), key=lambda c: _dot(c, feature['axis']), default=None)
                    if lo and hi:
                        self.centre_line(frame, lo, hi, f'view:{frame.id}:centre:{feature["label"]}')


def _toleranced(item, value):
    from mtstudio.kernel.drawing_tolerances import shown
    return shown(item['tolerance'], value) if item.get('tolerance') else value


def collect_coordinates(extraction):
    """Every distinct coordinate the features need dimensioned, each with the feature that asks for it."""
    lo, hi = extraction['datum'], extraction['extent']
    unique, seen = [], set()
    for feature in extraction['features']:
        for item in feature['coords']:
            entry = dict(item, feature=feature['label'])
            if item.get('centre'):
                entry['centre_axis'] = item.get('centre_axis') or feature['axis']
                if feature.get('kind') == 'hole' and feature.get('through') is False and feature.get('axis'):
                    entry['opens'] = tuple(-c for c in feature['axis'])     # the axis runs from the entry inwards: the hole opens the other way
            if feature.get('sheet_thickness'):
                i = 'xyz'.index(item['axis'])
                entry['sheet_thickness'], entry['sheet_bounds'] = feature['sheet_thickness'], (lo[i], hi[i])
            held = next((row for row in extraction.get('toleranced', ()) if row['from'] is None and row['axis'] == entry['axis'] and abs(row['to'] - entry['value']) < 1e-9), None)
            if held:
                entry['tolerance'] = held['tolerance']
            key = (entry['axis'], round(entry['value'], 9), bool(entry.get('centre')))
            if key not in seen:
                seen.add(key)
                unique.append(entry)
    return unique


def hidden_coordinates(extraction, frames, narrow=0.25):
    """The coordinates that no view of `frames` shows on a visible edge (only on hidden lines): the ones that need a
    section. A dry run of the placement, drawing nothing."""
    annotator = Annotator(None, frames, narrow, (0, 0, 0, 0), (0, 0, 1, 1))
    datum = extraction['datum']
    hidden = []
    for item in collect_coordinates(extraction):
        if abs(item['value'] - datum['xyz'.index(item['axis'])]) <= TOL * 10:
            continue
        chosen, status = annotator.choose(item)
        if chosen is not None and status == 'hidden':
            hidden.append(item)
    return hidden


def annotate(out, extraction, frames, narrow, keep_out, frame_rect, letters=None, details=True, manual_details=(), auto_details=True,
             ordinate=False, references=(), extra_rows=(), extra_zones=(), welds=(), mates=(), marks=((), ()), inspection=False, general='', by_hand=None, standard='ISO', placed=()):
    """Dimension and call out the features on the placed views, sections and details. Returns the redraw report."""
    annotator = Annotator(out, frames, narrow, keep_out, frame_rect)
    annotator.ordinate = bool(ordinate)
    annotator.upright = standard == 'ASME'
    if placed:
        from mtstudio.kernel.drawing_hand_holes import of_rows
        annotator.hand_holes = of_rows(placed, {frame.id: frame for frame in annotator.ordered()} | frames)
    annotator.report.extend(extra_rows)
    annotator.zones.extend(extra_zones)
    for frame in frames.values():             # the title under a section or auxiliary view is kept clear of dimension rows
        if frame.kind in ('section', 'aux'):
            title = f'SECTION {frame.id}' if frame.kind == 'section' else f'VIEW {frame.id}'
            half = len(title) * 1.9 + 2.0
            cx = (frame.rect[0] + frame.rect[2]) / 2
            annotator.zones.append((cx - half, frame.rect[1] - 12.5, cx + half, frame.rect[1] - 3.5))
    datum = extraction['datum']
    holes = []
    for feature in extraction['features']:
        if feature['kind'] == 'hole':
            holes.append(feature)
        if feature['circles'] or feature['holes'] or feature['arcs']:
            annotator.place_rounds(feature)
        if feature['diameters']:
            annotator.place_diameters(feature)
        for note in feature['notes']:
            annotator.record(feature['label'], note.rstrip('.'), 'note', detail='stated in the notes')
        for face in feature.get('inclined', ()):
            annotator.place_inclined(feature, face)
        for reason in feature['unchecked']:
            annotator.record(feature['label'], reason, 'unchecked', detail='not understood by the drawing engine yet')
    for table in extraction.get('tables', ()):
        annotator.record(table['feature'], f'{table["title"].split(" (")[0].title()}: {len(table["rows"])} stations', 'note',
                         detail='stated in the table on the sheet')
    annotator.place_coordinates(collect_coordinates(extraction), datum, defer_small=details or bool(manual_details))
    made = annotator.make_details(list(letters) if letters is not None else [], manual_details, auto=auto_details and bool(details)) \
        if (annotator.deferred or manual_details) else []
    annotator.flush_deferred()
    annotator.place_holes(holes)
    annotator.place_toleranced([row for row in extraction.get('toleranced', ()) if row['from'] is not None])
    for reference in references:
        annotator.place_between(reference, datum)
    if welds:
        annotator.place_welds(welds)
    for mate in mates:
        annotator.place_mate(mate)
    if marks[0]:      # finish, datums and tolerance frames on the faces of the part
        from mtstudio.kernel.drawing_face_marks import place
        place(annotator, *marks)
    if by_hand:      # what a person put on the sheet (drawing_hand.py)
        by_hand(annotator)
    report = summarise(annotator.report)
    report['details'] = made
    report['problems'] = annotator.problems
    from mtstudio.kernel.drawing_inspection import number
    report['inspection'] = number(annotator, general, draw=inspection)      # the sizes to measure, numbered (DM-150)
    return report


def summarise(report):
    counts = {}
    for row in report:
        counts[row['status']] = counts.get(row['status'], 0) + 1
    needed = sum(counts.get(s, 0) for s in ('shown', 'small', 'hidden', 'missing', 'unchecked'))
    shown = counts.get('shown', 0) + counts.get('small', 0)
    passed = needed > 0 and counts.get('missing', 0) == 0 and counts.get('unchecked', 0) == 0 and counts.get('hidden', 0) == 0
    return {'items': report, 'counts': counts, 'passed': passed,
            'summary': ('Redraw test passed: every feature is sized and located on the sheet.' if passed else
                        f'Redraw test: {shown} of {needed} quantities shown'
                        + ''.join(f', {counts[s]} {s}' for s in ('hidden', 'small', 'missing', 'unchecked') if counts.get(s)) + '.')}


def notes_of(extraction):
    """The notes the features need (sheet thickness, bend radii, fillets), each once."""
    notes = []
    for feature in extraction['features']:
        for note in feature['notes']:
            if note not in notes:
                notes.append(note)
    return notes
