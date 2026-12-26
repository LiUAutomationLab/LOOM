// Kernel error wording in plain words (Audit PF-012, 2026-12-08). The kernel (mtstudio/kernel) says what went wrong in its own terms ("Open CASCADE
// extrusion has an open shell", "Closed polygon requires 3..128 ordered vertices"); the panel, the Problems list and the notices show what that means
// for the model and what to try, as SolidWorks' What's Wrong does, and keep the kernel's own text under Details for a bug report.
// Each rule is [pattern, cause, fix]; the first that matches wins, so the specific ones come before the general ones. The patterns are taken from
// the messages the kernel raises (test-kernel-errors.mjs checks that each sample is still in mtstudio/kernel).
// Hand-built assembly GAP-027 (2026-12-13): a value of the wrong sort in a row ("mypart.mt:75: Integer cannot bind to List<Solid> input"): what was given,
// what the row takes, and no file path. The types in the words the panels use.
const TYPE_WORDS = { Solid: ['a body', 'bodies'], Surface: ['a surface', 'surfaces'], Curve: ['a curve', 'curves'], Line: ['a line', 'lines'], Profile: ['a closed outline', 'closed outlines'], Plane: ['a plane', 'planes'],
  Point: ['a point', 'points'], Vector: ['a direction', 'directions'], Length: ['a length', 'lengths'], Angle: ['an angle', 'angles'], Integer: ['a whole number', 'whole numbers'], Real: ['a number', 'numbers'], Number: ['a number', 'numbers'],
  Boolean: ['yes or no', 'yes or no values'], String: ['a word', 'words'] };
const typeWords = text => {
  const list = /^List<(.+)>$/.exec(text), name = (list ? list[1] : text).split('.').pop(), words = TYPE_WORDS[name];
  return words ? words[list ? 1 : 0] : list ? `a list of ${name}` : name;
};
const CLICKED = /Solid|Surface|Curve|Line|Profile|Plane|Point/;
const WRONG_SORT = /([\w.]+(?:<[\w.<>]+>)?) cannot bind to ([\w.]+(?:<[\w.<>]+>)?)(?: input)?(?: ([A-Za-z_]\w*))?/;
function wrongSort(body, raw) {
  const match = WRONG_SORT.exec(body);
  if (!match) return null;
  const given = typeWords(match[1]), takes = typeWords(match[2]), row = match[3] && !['method', 'strict'].includes(match[3]) ? ` (${match[3]})` : '';
  const bodies = /Solid/.test(match[2]);
  return { cause: `This row${row} takes ${takes}, but it was given ${given}.`, raw,
    fix: bodies ? 'Click the body in the 3D view, or choose it from the list in the row.' : CLICKED.test(match[2]) ? 'Click it in the 3D view, or choose it from the list in the row.' : `Type ${takes} in the row.` };
}

// "f2024: Fillet in ArmrestPadRight: the rounded edges do not meet at 14 corners (up to 0.63 mm apart). Draw ... there. Near (238.3, 73.49, 719) ..."
// (mtstudio/kernel/loose_corners.py): the part and what is wrong; the step's name and the places go to Details.
const LOOSE = /^(?:\w+: )?(Fillet|Chamfer)(?: in ([^:]+))?: the (.+ edges do not meet at \d+ corners?) (\(up to [^)]*\))\. (.*?) Near \(/;
function looseCorners(body, raw) {
  const match = LOOSE.exec(body);
  return match && { cause: `${match[2] ? `${match[2]}: the ` : 'The '}${match[3]} ${match[4]}.`, fix: match[5], raw };
}

const RULES = [
  // Hand-built assembly HA-004 (2026-12-13): a click for an axis that is on a flat face
  [/names no straight edge, circular edge or round face|That face is not round|There is no round hole at the click/i,
    'The click is not on a hole or another round face.',
    'Click the rim or the wall of the hole, or a round face.'],
  // Hands-on HS-15 (2026-12-08): a vent, slot or tab clicked on a wall of a tray instead of its floor
  [/works on the base flange: put the point on the base sheet/i,
    'The point is on a wall or flange, not on the base sheet these openings are cut in.',
    'Click the face of the base sheet. If a wall is in front of it, Alt + click picks through the wall to the face behind.'],
  // extrusion: a profile that does not close, crosses itself, or has no area
  [/extrusion has an open shell|extrusion did not produce a valid solid|extrusion has nonpositive volume|Open CASCADE extrusion failed/i,
    'The profile does not make a closed solid: its outline has a gap, crosses itself, or encloses no area.',
    'Open the sketch and close the outline (or remove the line that crosses it), then try again.'],
  [/Extrusion requires (a )?nonzero (normal and )?distance|distance must not be zero/i,
    'The distance is zero, so there is nothing to extrude.',
    'Type a distance that is not zero.'],
  [/Closed polygon requires 3\.\.\d+ ordered vertices/i,
    'A closed outline needs between 3 and 128 corners, and the first corner must not be listed again at the end.',
    'Check the points of the outline: add a corner, or remove the repeated last one.'],
  [/Closed polygon has duplicate adjacent vertices|Closed polygon is degenerate|Closed polygon is invalid, self-intersecting|Closed polygon could not be made into a face/i,
    'The outline has two corners in the same place, crosses itself, or encloses no area.',
    'Move or remove the repeated corner, and make sure the outline does not cross itself.'],
  [/Closed polygon must be planar/i,
    'The corners of the outline do not lie in one flat plane.',
    'Put the corners in one plane, or draw the outline in a sketch.'],
  [/(tessellation is empty|has no triangulation)/i,
    'The shape was built but has no surface to show.',
    'Check that no size is zero and that the profile is closed.'],
  [/exceeds (the )?preview limit/i,
    'The shape is too detailed to show in the 3D view.',
    'Use fewer copies or a coarser display detail, or simplify the shape.'],
  // sizes and points
  [/requires (a )?finite positive radius|requires at least one positive radius|positive radius/i,
    'A radius is zero, negative or not a number.',
    'Type a radius greater than zero.'],
  [/minorRadius smaller than majorRadius/i,
    'The tube of the torus is wider than the ring it goes round.',
    'Make the minor radius smaller than the major radius.'],
  [/requires distinct (axis )?endpoints|at least two distinct consecutive points|requires distinct consecutive points|Two points of the path coincide|axis needs two different points|requires two distinct points/i,
    'Two points that must be apart are in the same place.',
    'Move one of them, or remove the repeated point.'],
  [/requires (a )?nonzero (three-dimensional )?(vector|normal)|needs a nonzero (vector|normal)|requires nonzero normal/i,
    'A direction is 0, 0, 0, so it points nowhere.',
    'Give the direction at least one value that is not zero.'],
  [/requires (2|3)\.\.(\d+) ordered (points|profiles|circular profiles)/i,
    'There are too few or too many points or sections in the list.',
    'Check the list: it needs at least two, in order.'],
  [/requires finite (three-dimensional points|geometry)|is not a finite number|requires a finite plane/i,
    'A value is missing or not a number (an expression may have no value yet).',
    'Check the values and expressions of the inputs.'],
  // operations
  [/loft (construction|through the drawn sections) failed|invalid loft|could not loft/i,
    'The sections cannot be joined into one smooth body.',
    'Put the sections in order along the loft, keep them from crossing, and make them all closed (or all open).'],
  [/could not place the blend|could not fillet the edges|made no fillet faces|could not fill the corner/i,
    'A radius is too large for an edge, or the faces meeting at a corner cannot be rounded together.',
    'Try a smaller radius, or fewer edges at one corner.'],
  [/could not split (the solid|the face|space)/i,
    'The cutting plane or tool does not pass cleanly through the body.',
    'Move the plane or the tool so it crosses the body.'],
  [/could not intersect/i,
    'The two items do not meet, so there is nothing where they cross.',
    'Move them so they cross each other.'],
  [/could not (thicken|offset)/i,
    'The offset or thickness is larger than the shape allows.',
    'Try a smaller distance or thickness.'],
  [/Boolean \w+ failed in Open CASCADE|boolean failed|The difference could not be built|could not join the two solids/i,
    'The bodies could not be combined: they may only touch, or share faces exactly.',
    'Move one body a little so they overlap, or check that both are sound solids.'],
  [/(STEP|IGES)( assembly)? translation failed|STEP file could not be read/i,
    'The file could not be read as a model.',
    'Check that it is a STEP or IGES file and not damaged; export it again from the other program.'],
  [/could not project the curve/i,
    'The curve does not land on the body when it is projected.',
    'Move the curve so it lies over the body, or pick another face.'],
  [/failed in Open CASCADE\s*$/i,
    'This feature could not be built with these values.',
    'Check the sizes and picks: a smaller value or a simpler shape often works.'],
];

const PLACES = /^(?:[\w .()/\\-]+\.mt:\d+:\s*)+/;
const RAW_PREFIX = /^Preview failed:\s*/;
const KEPT_NOTE = /\s*\(the 3D view still shows the last preview that worked\)\s*$/;

// What a kernel error means: { cause, fix, raw } with the kernel's own text as raw, or null when the text is already plain (it names no kernel
// term and matches no rule): the panel then shows it as it is.
export function explainError(text) {
  const raw = String(text ?? '').trim();
  if (!raw) return null;
  const body = raw.replace(RAW_PREFIX, '').replace(KEPT_NOTE, '');
  const sort = wrongSort(body, raw);
  if (sort) return sort;
  const loose = looseCorners(body, raw);
  if (loose) return loose;
  for (const [pattern, cause, fix] of RULES) if (pattern.test(body)) return { cause, fix, raw };
  // Anything else that names the kernel: its own words without the kernel's name, and the advice after a colon when it gives one
  // ("Open CASCADE could not thicken the wrapped outline: try a smaller height")
  const occ = /Open CASCADE\s+(.*)$/i.exec(body);
  if (occ) {
    const [what, advice] = occ[1].split(/:\s+(.+)/);
    const said = what.replace(/\s*\([^)]*\)\s*$/, '').trim();
    return { cause: `${said.charAt(0).toUpperCase()}${said.slice(1)}.`.replace(/\.\.$/, '.'), fix: advice ? `${advice.charAt(0).toUpperCase()}${advice.slice(1)}`.replace(/([^.])$/, '$1.') : 'Check the sizes and picks: a smaller value or a simpler shape often works.', raw };
  }
  // plain words behind the place in the files: the place goes to Details (HA-004)
  const plain = body.replace(PLACES, '').replace(/\s*\n\s*Build error in [^\n]*/g, '').trim();
  return plain && plain !== body && !/\.mt\b/.test(plain) ? { cause: plain.replace(/([^.!?])$/, '$1.'), fix: '', raw } : null;
}

// The line a panel shows: the cause and the fix, led by "Preview failed." when it was the live preview that failed (the 3D view then still shows the
// last one that worked). Null when the text is plain already.
export function errorLine(text) {
  const explained = explainError(text);
  if (!explained) return null;
  const preview = RAW_PREFIX.test(explained.raw);
  return { ...explained, text: `${preview ? 'Preview failed. ' : ''}${explained.cause}${explained.fix ? ` ${explained.fix}` : ''}${preview ? ' The 3D view still shows the last preview that worked.' : ''}` };
}

// Round 3 PF-012 (2026-12-09): the 3D view's message strip shows the build's warnings joined with "; ". Each is put in plain words on its own
// (a plain one stays as it is), so one kernel error does not hide the others; null when none of them needed it.
export function messagesLine(text) {
  const raw = String(text ?? '').trim();
  if (!raw) return null;
  const pieces = raw.split(/;\s+/), lines = pieces.map(errorLine);
  if (!lines.some(Boolean)) return null;
  return { text: pieces.map((piece, index) => lines[index]?.text || piece).join(' '), raw };
}
