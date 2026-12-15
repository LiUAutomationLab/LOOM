// Short words for the sketch editor's notes and hints (design tools audit, 2026-12-08). Pure: ui/test-sketch-hints.mjs.
//
// SK-050: a note or hint says what to do in about 60 characters; the teaching that used to follow it is kept where it can be read on
// purpose: the status line's tooltip (the `more` of a hint), the value box's '?' (promptHelp), and Learn > Sketch.
// SK-045: the pan sentence was added to every hint, so the hint ran off the end of the line; it is said in the first sketch only and stays
// in the status line's tooltip.
// SK-043: Ctrl+Z at the start of a sketch left the sketch and undid the feature before it with no word; now the first Ctrl+Z there says so
// and only a second one within a few seconds goes on.

export const DIMENSION_FIRST = 'Pick what to measure first: a line, a circle or two points.';
export const LEFT_DRAWING = 'Click on the drawing to go on (the wheel makes room).';
export const ARC_IN_LINE = 'The three clicks are in line: click off the line for an arc.';
export const ZERO_SIZE = {
  rect: 'No width or height: click the corner further away.',
  circle: 'No size: click further from the centre.',
};
// (Extrude leaves construction out; the Construction tick in Properties puts an edge in the profile: Learn > Sketch says so at length)
export const FACE_EDGES_ADDED = count => `Brought in ${count} face edge${count === 1 ? '' : 's'} as construction (untick to use one).`;
export const PATTERN_UNREAD = 'Type the copies and the step, like 3, 20, 0 (? explains).';
export const TYPED_KEYS = 'Tab: next box · ↑ ↓: step · Enter: place · Esc: cancel';
export const TYPED_KEYS_MORE = 'Tab for the next box, ↑ ↓ or the ▲ ▼ buttons to step (Shift 10, Alt 0.1), Enter to place it (a line, rectangle or circle is dimensioned too), Esc to cancel.';
export const REFERENCE_OFFER = 'That dimension repeats the sketch. Make it a reference?';
export const REFERENCE_MORE = 'A reference (driven) dimension shows the measurement and holds nothing, so the sketch is not over defined.';

// The Dimension tool's hints while a value is being placed: { text, more } (more: the tooltip).
export const PLACE_HINTS = {
  axis: { text: 'Click to place: this side gives R, beyond the centre line Ø.', more: 'Click to place the value: on this side of the centre line for a radius (R, the distance to it), beyond it for the full width, a diameter (Ø, to the mirror image). The tool stays armed for the next pick. Esc takes the pick back.' },
  line: { text: 'Click to place: above or below horizontal, beside vertical.', more: 'Click to place the value: for a line, above or below it gives the horizontal length, beside it the vertical, near it the true length. Another line: the angle between them. Esc takes the pick back.' },
  apart: { text: 'Click to place: the value slides along the line.', more: 'Click to place the value: the dimension line slides along the line to where you click. Esc takes the pick back.' },
  angle: { text: 'Click the side of the angle to measure.', more: 'Click to place the angle: the side of the crossing you click on chooses which of the four angles is measured.' },
  points: { text: 'Click to place: above or below horizontal, beside vertical.', more: 'Click to place it: above or below the points for the horizontal distance, beside them for the vertical, between for the straight one.' },
};

export const PAN_HINT = 'Pan: drag with the middle or right button, or Space + drag; the wheel zooms.';
// Whether this is the first sketch on this computer (the pan sentence is shown then), remembered in `storage` (localStorage).
export function firstSketch(storage, key = 'mt-sketch-pan-hint') {
  try { if (storage?.getItem(key)) return false; storage?.setItem(key, '1'); return true; } catch { return false; }
}
// The status line: the hint, the pan sentence only when `pan` (the first sketch) and nothing is being drawn; the tooltip has both in full.
export function statusHint(hint, { more = '', pan = false, drafting = false } = {}) {
  const text = String(hint || ''), shown = pan && !drafting ? `${text}${text ? ' ' : ''}${PAN_HINT}` : text;
  return { text: shown, title: [more || text, PAN_HINT].filter(Boolean).join('\n') };
}

// SK-043: what Ctrl+Z does with nothing left to undo in the sketch. 'leave' (leave the sketch and undo the feature before it) only when the
// sketch is as it was opened and the same question was asked less than `window` ms ago; 'ask' the first time; 'stay' when the sketch
// changed (nothing to leave for) or the key is held down.
export function undoAtStart({ unchanged, repeat = false, now = Date.now(), askedAt = 0, window = 4000 }) {
  if (repeat || !unchanged) return 'stay';
  return now - askedAt < window ? 'leave' : 'ask';
}
export const UNDO_ASK = 'Start of the sketch. Ctrl+Z again leaves it and undoes the feature before.';

// Each tool's status-line hint (a list: one per click). Moved from SketchEditor.jsx (audit SK-046).
export const TOOL_HINTS = {
  'offset-pick': { text: "Offset: click a line, arc or circle, or a face's outline.", more: "Offset: click a line, arc or circle (its connected chain is taken). On a face, a click on the face's outline offsets the outline. Esc stops." },
  select: { text: 'Drag to move. Click to select; Shift+click adds.', more: 'Drag a point or a line to move it. Click to select, Shift or Ctrl+click to add or remove; Delete removes the selection.' },
  point: 'Click to place a point.',
  line: ['Click the start of the line.', { text: 'Click the next point. Esc ends; the first point closes.', more: 'Click the next point. Esc ends the chain; click the first point to close the loop.' }],
  axis: ['Click one end of the centre line.', { text: 'Click the other end of the centre line.', more: 'Click the other end. Revolve turns the profile about this line.' }],
  rect: ['Click one corner.', 'Click the opposite corner.'],
  circle: ['Click the centre.', 'Click to set the radius.'],
  arc: ['Click the start of the arc.', 'Click the end of the arc.', 'Click a point the arc passes through.'],
  spline: ['Click the first point of the spline.', { text: 'Click through points. Enter or double-click finishes.', more: 'Keep clicking through points. Enter or a double click finishes; click the first point to close it.' }],
  dimension: [{ text: 'Click a line, a circle or arc, or a first point.', more: 'An edge or a corner of the part can be clicked too: that one comes into the sketch, linked, and is measured to. Hold Ctrl to place a value on top of an edge of the part.' }, { text: 'Click a second point, a line or a circle.', more: 'Click the second point, a horizontal or vertical line, a circle (its centre) or another line (the angle).' }],
  horizontal: ['Click a line, or the first of two points.', { text: 'Click the second point: it is set level with the first.', more: 'Click the second point: it is set level with the first. Esc forgets the first.' }],
  vertical: ['Click a line, or the first of two points.', { text: 'Click the second point: it goes straight above or below.', more: 'Click the second point: it is set straight above or below the first. Esc forgets the first.' }],
  coincident: ['Click a point (or a line, circle or arc).', { text: 'Click a point to merge with, or a shape to put it on.', more: 'Click the point to merge into it, or a line, circle or arc to put the point on it. Esc forgets the first.' }],
  parallel: ['Click the first line.', 'Click the line to make parallel to it.'],
  perpendicular: ['Click the first line, or a curve.', { text: 'Click the line to set at a right angle to it.', more: 'Click the line to set at a right angle to it (one of the two may be a circle, arc, ellipse or spline).' }],
  equal: ['Click a line, circle or ellipse.', { text: 'Click another of the same kind: same length or radius.', more: 'Click another of the same kind to give it the same length or radius (an ellipse: the same half-axes).' }],
  midpoint: ['Click a point, or a line.', { text: 'Click the line whose middle the point sits on.', more: 'Click the line, arc or spline whose middle the point should sit on (or the point, if the shape came first).' }],
  trim: { text: 'Click the part to cut away, up to the shapes either side.', more: 'Click the part of a line, arc, circle, ellipse or spline to cut away, up to the shapes either side. A shape that crosses nothing is removed.' },
  'trim-corner': ['Click the first line or arc, on the side to keep.', { text: 'Click the second line or arc, on the side to keep.', more: 'Click the second line or arc, on the side to keep: both are cut back (or lengthened) to the corner where they meet.' }],
  'trim-inside': ['Click the first bounding shape.', 'Click the second bounding shape.', { text: 'Click each shape to trim: the part between the bounds goes.', more: 'Click each line, arc, circle, ellipse or spline to trim: the part between the bounds goes.' }],
  'trim-outside': ['Click the first bounding shape.', 'Click the second bounding shape.', { text: 'Click each shape to trim: the parts outside the bounds go.', more: 'Click each line, arc, circle, ellipse or spline to trim: the parts outside the bounds go.' }],
  extend: { text: 'Click a line or arc near the end to lengthen.', more: 'Click a line or arc near the end to lengthen, up to the next shape it meets (To a surface: up to the body where the sketch plane cuts it).' },
  tangent: ['Click a line, circle or curve.', { text: 'Click a circle or curve: the two touch without crossing.', more: 'Click a circle, arc, ellipse or spline (or a line, if one of those came first) to make the two touch without crossing.' }],
  ellipse: ['Click the centre.', 'Click the end of the long axis: its length and its turn.', 'Click to set the width across it.'],
  polygon: ['Click the centre.', { text: 'Click a corner: it sets the size and the turn.', more: 'Click a corner: its distance sets the size and its place the turn. Pick the number of sides in the tool panel at the left; dimension the construction circle or two opposite sides after.' }],
  slot: ['Click the centre of one round end.', 'Click the centre of the other end.', 'Click to set the width.'],
  fillet: { text: 'Click a corner or its two lines, then type the radius.', more: 'Click a corner, or the two lines that meet at it, then type the radius (a parameter works too). To round several corners with one radius, select them first and then pick Fillet.' },
  'rect-centre': ['Click the centre.', { text: 'Click a corner: the rectangle is centred on the first click.', more: 'Click a corner: the rectangle is the same distance out on every side.' }],
  'circle-three': ['Click a point on the circle.', 'Click a second point on it.', 'Click a third point on it.'],
  'arc-centre': ['Click the centre.', 'Click the start of the arc.', { text: 'Click the end: the arc runs counter-clockwise.', more: 'Click the end: the arc runs counter-clockwise from the start.' }],
  mirror: { text: 'Click the line to mirror the selection in (linked copies).', more: 'Click the line to mirror the selected shapes in. Linked copies follow when you edit the originals. Esc cancels.' },
  'mirror-copy': { text: 'Click the line to mirror the selection in (free copies).', more: 'Click the line to mirror the selected shapes in. The copies are free of the originals. Esc cancels.' },
};

// SK-050 (round 3): a tool's hint for the click it waits for, as { text, more }. A row is one hint or a list (one per click); a hint is a
// short string, or { text, more } when it has more to teach: `more` is the status line's '?' tooltip.
export function toolHint(row, stage = 0) {
  const item = Array.isArray(row) ? row[Math.min(stage, row.length - 1)] : row;
  if (!item) return { text: '', more: '' };
  return typeof item === 'string' ? { text: item, more: '' } : { text: item.text || '', more: item.more || '' };
}
// The mirror line under Dynamic Mirror (Mirror picked with nothing selected).
export const MIRROR_DYNAMIC = { text: 'Click the line to mirror in; what you draw next is mirrored.', more: 'Click the line to mirror in: a line, a centre line or the origin axis. What you draw next is mirrored in it. Esc cancels.' };
