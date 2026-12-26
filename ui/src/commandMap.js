import { sketchPlaneOf, planeMeetsBox } from './planeFrames.js';
import { preselectBindings, sketchAxisFor } from './preselect.js';
import { isClickMate, withoutGuessedMateBodies } from './matePicks.js';
import { pointPickedOnly, mayGuess, pairedPlaneInput, profilePlaneOwner, soleBodyInput, soleBody, lineRoute, withoutDuplicatePlanes, clampedBodies, startsWith } from './insertGuesses.js';
import { applySketchFlyouts } from './sketch/sketchFlyouts.js';
import { applyShared } from './ribbonLayout.js';
// The ribbon, curated by what a designer wants to do (Make, Change, Arrange, Check) instead of by library
// folder. Tabs follow SolidCraft's: Model, Geometry, Surface, Assemble, Insert, Inspect, Manage, View, then Sheet
// Metal and Weldments, which come forward by themselves for models that use them. Each command names the MT class
// behind it (an Insert) or an `action` (open a dialog, switch a view, export), an icon and an optional one-key
// shortcut. Classes missing from the library catalog are dropped quietly, so the map never points at something
// that does not exist. The raw library stays reachable in the All modules drawer (the button beside Search).
//
// use: optional, one sentence on when to pick this over its neighbours ("to join bodies; to remove material use Cut"). The feature registry carries it as `use_when`;
// a class says the same in its `about { useWhen "..."; }`. The help bot and agents read both.
// icon: a lucide-react icon name resolved in Ribbon.jsx. key: one lowercase letter, unique across the map.
// action: see actions.js for what each one does.
//
// One button per job (Audit X-003, 2026-12-08; the list is docs/audits/RIBBON_CONSOLIDATION_2026-12-08.md): kinds of one job share a `group`
// (one split button, the kinds under its arrow), and a command sits on one tab of a workspace. The process tabs (Sheet, Weldments, Plastic,
// Threads, Drilling, Pipes, Cables) may repeat a Solid command their process needs, as they can be hidden. The Sketch tab keeps one Plane
// button, as a sketch starts on a plane. Every class stays reachable (All modules, search, old files).
// Layout (2026-12-13): the groups of the Design and Review tabs take their names and order from GROUP_ORDER (ribbonLayout.js); a tab's main group has
// `columns: 6`, the others show 4; `shared` repeats another tab's buttons; `section` is a heading in the group's menu.
export const COMMAND_TABS = [
  // Planes and sketches: a sketch sits on a plane and its profile feeds Extrude or Revolve. The drawing commands only work inside a sketch (`sketching`).
  { id: 'sketch', label: 'Sketch', panels: [
    { label: 'Start', commands: [
      { label: 'New sketch', icon: 'PencilLine', action: 'sketch:new', idle: true, key: 'k', tip: 'Choose a plane (or a flat face) and start drawing a 2D profile on it, for Extrude, Revolve and other features (K).', use: 'Select a plane or flat face to start drawing a 2D profile for features like Extrude or Revolve.' },
      { label: 'Edit sketch', icon: 'PencilLine', action: 'sketch:edit', idle: true, tip: 'Open a sketch of this model again: the one you selected, or the only one. You can also double-click it in the Browser.', use: 'Use it to reopen an existing sketch in the model to modify its geometry.' },
      { label: '3D sketch', icon: 'Move3d', action: 'sketch:sketch3d', idle: true, tip: 'Draw a path through space in the 3D view: points on faces, edges, corners or a work plane, joined by lines, arcs and splines, for sweeps and pipes.', use: 'Use it to draw a path through space using lines, arcs, and splines for sweeps and pipes.' },
    ] },
    { label: 'Draw', columns: 6, commands: [
      { label: 'Line', icon: 'Slash', action: 'sketch:line', sketching: true, tip: 'Draw connected lines (L).', use: 'Draw connected straight segments to form a profile, for a single reference line use Construction line.' },
      { label: 'Arc', icon: 'Radius', action: 'sketch:arc', sketching: true, tip: 'Arc through three clicks: start, end, a point on it (A).', use: 'Draw an arc when you know its start and end points plus one point on the curve, but not its centre.' },
      { label: 'Circle', icon: 'Circle', action: 'sketch:circle', sketching: true, tip: 'Centre, then radius (C).', use: 'Draw a circle when you know its centre and radius, unlike 3-point circle for unknown centres.' },
      { label: 'Rectangle', icon: 'Square', action: 'sketch:rect', sketching: true, tip: 'Two opposite corners (R).', use: 'Draw a standard axis-aligned rectangle by picking two opposite corners.' },
      { label: 'Slot', icon: 'Pill', action: 'sketch:slot', sketching: true, tip: 'A straight slot: the two end centres, then the width (B).', use: 'Draw a straight slot when you know the two end centres and the width.' },
      { label: 'Spline', icon: 'Spline', action: 'sketch:spline', sketching: true, tip: 'A smooth curve through points (S).', use: 'Draw a smooth curve passing through specific points you click, unlike control point splines which use handles.' },
      { label: 'Select', icon: 'MousePointer2', action: 'sketch:select', sketching: true, tip: 'Select shapes and points to move, dimension or add relations to them; drag to move (Esc).', use: 'Pick it to move, dimension, or add relations to existing shapes and points in a sketch.' },
      { label: 'Point', icon: 'Dot', action: 'sketch:point', sketching: true, tip: 'Place a point (P).', use: 'Place a single point in a sketch to mark a location or serve as a reference for other geometry.' },
      { label: 'Polygon', icon: 'Hexagon', action: 'sketch:polygon', sketching: true, tip: 'A regular polygon: the centre, then a corner; 3 to 8 sides (N).', use: 'Draw a regular polygon by picking its centre and a corner, for 3 to 8 sides.' },
      { label: 'Ellipse', icon: 'Egg', action: 'sketch:ellipse', sketching: true, tip: 'Centre, then the end of the long axis (its length and turn), then the width (J).', use: 'Draw an ellipse when you know its centre, the length and direction of its long axis, and its width.' },
      { label: 'Elliptical arc', icon: 'Egg', action: 'sketch:earc', sketching: true, tip: 'Part of an ellipse: centre, the end of the long axis, the width, then where the arc starts and ends (counter-clockwise).', use: 'Draw part of an ellipse, such as an oval end or a cam flank, joined to lines at its ends.' },
      { label: 'Centre line', icon: 'SeparatorVertical', action: 'sketch:axis', sketching: true, tip: 'Construction line; Revolve turns the profile about it (X).', use: 'Draw it to define the axis of symmetry for a profile you plan to revolve.' },
      // P3: the rest of the drawing tools. Rectangle, Circle, Arc, Slot, Polygon, Line and Spline offer their other ways (3-point and rounded
      // rectangles, 2-point and tangent circles, tangent arcs, slot kinds, edge and circumscribed polygons, midpoint lines, control-point
      // splines) as chips above the drawing once picked.
      { label: 'Construction line', icon: 'Minus', action: 'sketch:cline', sketching: true, tip: 'A construction line: free, horizontal, vertical, at an angle, parallel, perpendicular, tangent through a point or at a point, a common tangent of two circles, or an angle bisector (pick the way in the sketch tool panel).', use: 'Draw a reference line with a specific geometric relationship, like tangent or parallel, to guide other sketch entities.' },
      { label: 'Infinite line', icon: 'Slash', action: 'sketch:xline', sketching: true, tip: 'A construction line without ends, through two points.', use: 'Draw a construction line with no ends through two points, for example to define a centre line for a revolve.' },
      { label: 'Ray', icon: 'MoveUpRight', action: 'sketch:ray', sketching: true, tip: 'A construction line from a start point on through a second point, without a far end.', use: 'Draw a guide that starts at a point and runs one way only, unlike Infinite line which runs both ways.' },
      { label: 'Conic', icon: 'Spline', action: 'sketch:conic', sketching: true, tip: 'A conic curve: start, end, then where its end tangents meet (rho 0.5, a parabola).', use: 'Draw a curve defined by start and end points plus where their tangents meet, such as a parabola.' },
      { label: 'Text', icon: 'FileText', action: 'sketch:text', sketching: true, tip: 'Letters as outlines: click where the text starts, type the words and the height. Extrude, Emboss and Engrave take them.', use: 'Use it to draw letter outlines for extrusion or embossing, unlike other shapes like polygons or arcs.' },
      { label: 'Equation curve', icon: 'FunctionSquare', action: 'sketch:equation', sketching: true, tip: 'A curve x(t), y(t) in metres, t from a start to an end.', use: 'Use it to draw a curve defined by parametric equations x(t), y(t), rather than clicking through points or centres.' },
      { label: 'Divide curve', icon: 'Waypoints', action: 'sketch:divide', sketching: true, tip: 'Points spread evenly along a line, arc or circle; they follow it when it changes.', use: 'Use it to place points evenly along an existing line, arc, or circle that you want to update when the shape changes.' },
      { label: 'Aerofoil', icon: 'Waves', action: 'sketch:aerofoil', sketching: true, tip: 'A NACA 4- or 5-digit section: click the leading edge, then the trailing edge.', use: 'Draw a NACA 4- or 5-digit airfoil section by clicking the leading and trailing edges.' },
      { label: 'Centre rectangle', icon: 'Square', action: 'sketch:rect:centre', sketching: true, tip: 'A rectangle from its centre and a corner.', use: 'Draw a rectangle when you know its centre point and one corner, rather than defining it by its edges.' },
      { label: '3-point rectangle', icon: 'Square', action: 'sketch:rect:three', sketching: true, tip: 'A turned rectangle: one edge by two points, then its width.', use: 'Use it to draw a rectangle by defining one edge with two points, then setting its width.' },
      { label: 'Rounded rectangle', icon: 'Square', action: 'sketch:rect:round', sketching: true, tip: 'A rectangle with rounded corners of one radius: covers, panels and pads in one step.', use: 'Draw a rectangle with rounded corners of one radius for covers, panels, or pads in one step.' },
      { label: 'Chamfered rectangle', icon: 'Square', action: 'sketch:rect:chamfer', sketching: true, tip: 'A rectangle with its four corners cut at 45 degrees in one step.', use: 'Draw a rectangle with bevelled corners, such as a plate or a label, in one step.' },
      { label: '3-point circle', icon: 'Circle', action: 'sketch:circle:three', sketching: true, tip: 'A circle through three points you click: round a hole or boss whose centre you do not know.', use: 'Use it to draw a circle when you know three points on its edge but not its centre.' },
      { label: '2-point circle', icon: 'Circle', action: 'sketch:circle:two', sketching: true, tip: 'A circle on a diameter between two points.', use: 'Draw a circle when you know two opposite points on its diameter, rather than its centre or three points on the edge.' },
      { label: '2-tangent circle', icon: 'Circle', action: 'sketch:circle:tan2', sketching: true, tip: 'A circle touching two lines, of a radius you type.', use: 'Draw a circle touching two lines with a specific radius you type, unlike 3-tangent which touches three edges.' },
      { label: '3-tangent circle', icon: 'Circle', action: 'sketch:circle:tan3', sketching: true, tip: 'A circle touching three lines or curves: an inscribed circle or a fillet-like round between three edges.', use: 'Use it to draw a circle touching three existing lines or curves, such as a fillet between three edges.' },
      { label: 'Centre point arc', icon: 'Radius', action: 'sketch:arc:centre', sketching: true, tip: 'An arc from its centre, then its start and end: when you know where the centre is.', use: 'Draw an arc when you know its centre point, then define its start and end positions.' },
      { label: 'Tangent arc', icon: 'Radius', action: 'sketch:arc:tangent', sketching: true, tip: 'An arc that leaves the end of a line or arc smoothly.', use: 'Use it to draw an arc that connects smoothly to the end of a line or another arc.' },
      { label: 'Midpoint line', icon: 'Slash', action: 'sketch:line:midpoint', sketching: true, tip: 'A line drawn from its middle out to one end, so it stays centred on the point you clicked first.', use: 'Use it when you know the midpoint and want the line to extend equally in both directions from that point.' },
      { label: 'Circumscribed polygon', icon: 'Hexagon', action: 'sketch:polygon:circumscribed', sketching: true, tip: 'A regular polygon drawn round a circle: centre, then the middle of a side.', use: 'Use it when you know the circle\'s centre and the midpoint of a side, rather than a corner.' },
      { label: 'Edge polygon', icon: 'Hexagon', action: 'sketch:polygon:edge', sketching: true, tip: 'A regular polygon from one of its edges.', use: 'Use it to draw a regular polygon when you know one of its edges, rather than its centre.' },
      { label: 'Centre point slot', icon: 'Pill', action: 'sketch:slot:centre', sketching: true, tip: 'A straight slot from its centre point out to one end centre, then its width.', use: 'Use it when you know the slot\'s centre and one end, but not the other end.' },
      { label: 'Overall slot', icon: 'Pill', action: 'sketch:slot:overall', sketching: true, tip: 'A straight slot by its overall length (tip to tip), then its width.', use: 'Draw a straight slot when you know its total tip-to-tip length and width, rather than its centre or end points.' },
      { label: 'Centre point arc slot', icon: 'Pill', action: 'sketch:slot:arc', sketching: true, tip: 'A curved slot along an arc from its centre.', use: 'Use it to draw a curved slot when you know the arc\'s centre, unlike 3-point arc slot which uses three points.' },
      { label: '3-point arc slot', icon: 'Pill', action: 'sketch:slot:three', sketching: true, tip: 'A curved slot along an arc through three points.', use: 'Draw a curved slot when you know the start, end, and a point on the arc, but not its centre.' },
      { label: 'Control point spline', icon: 'Spline', action: 'sketch:spline:control', sketching: true, tip: 'A spline by its control points (degree 3).', use: 'Draw a smooth curve defined by control points with degree 3; for a higher-order curve use Control point spline (degree 5).' },
      { label: 'Control point spline (degree 5)', icon: 'Spline', action: 'sketch:spline:control5', sketching: true, tip: 'A spline by its control points, degree 5.', use: 'Choose this for a spline needing higher smoothness than the degree 3 option, defined by its control points.' },
    ] },
    { label: 'Relations', commands: [
      // audit SK-014: one word, relation, in the sketch UI
      { label: 'Dimension', icon: 'Ruler', action: 'sketch:dimension', sketching: true, tip: 'Set a length, radius, diameter or angle, as a value or a model parameter (D). Click a line for its length; a second line while the box is open gives the angle between them (or the distance, if parallel); a point, a second point and a third gives the angle at the second; a point then a sloping line gives its distance to it; an arc offers radius, diameter, length and angle. Tick Reference only for a measurement that holds nothing.', use: 'Use it to set a specific length, radius, diameter, or angle value on a sketch element.' },
      { label: 'Coincident', icon: 'Merge', action: 'sketch:coincident', sketching: true, tip: 'Join two points into one, or put a point on a line, circle or arc.', use: 'Use it to merge two points into one, or place a point on a line, circle, or arc.' },
      { label: 'AutoConstrain', icon: 'Sparkles', action: 'sketch:auto', sketching: true, tip: 'Add the relations the drawing nearly keeps already: nearly level or upright lines, nearly smooth joints, shared centres.', use: 'Use it to add missing relations like level lines or shared centres to a sketch that is already nearly correct.' },
      { label: 'Horizontal', icon: 'MoveHorizontal', action: 'sketch:horizontal', sketching: true, tip: 'Make a line, or two selected points, level (H).', use: 'Use it to make a line or two selected points level; for upright alignment use Vertical.' },
      { label: 'Vertical', icon: 'MoveVertical', action: 'sketch:vertical', sketching: true, tip: 'Make a line, or two selected points, upright (V).', use: 'Use it to make a line or two selected points upright; for level lines use Horizontal.' },
      { label: 'Parallel', icon: 'Pause', action: 'sketch:parallel', sketching: true, tip: 'Make two lines run the same way (I).', use: 'Use it to make two lines run the same way, for a right angle use Perpendicular, for one straight line use Collinear.' },
      { label: 'Perpendicular', icon: 'CornerDownRight', action: 'sketch:perpendicular', sketching: true, tip: 'Make two lines meet at a right angle (T).', use: 'Use it to force two lines to meet at a right angle, unlike Parallel which keeps them running the same way.' },
      { label: 'Tangent', icon: 'Tangent', action: 'sketch:tangent', sketching: true, tip: 'Make a line and an arc or circle, or two arcs or circles, touch without crossing (G): click one, then the other, or select both first.', use: 'Use it to make a line and an arc or circle, or two arcs or circles, touch without crossing.' },
      { label: 'Equal', icon: 'Equal', action: 'sketch:equal', sketching: true, tip: 'Give two lines the same length, or two circles the same radius (E).', use: 'Use it to make two lines the same length or two circles the same radius, instead of setting a specific value with Dimension.' },
      { label: 'Midpoint', icon: 'Crosshair', action: 'sketch:midpoint', sketching: true, tip: 'Put a point halfway along a line (M).', use: 'Use it to place a point exactly halfway along a line, for example to split an edge into two equal parts.' },
      { label: 'Fix / Unfix', icon: 'Pin', action: 'sketch:fix', sketching: true, tip: 'Select points first: they stay where they are, or move again.', use: 'Select points to keep them in place, or to release them so they can move again.' },
      { label: 'Concentric', icon: 'CircleDot', action: 'sketch:concentric', sketching: true, tip: 'Give two circles or arcs one centre: a bore and its counterbore, a ring.', use: 'Use it to force two circles or arcs to share the same centre, such as a bore and its counterbore.' },
      { label: 'Virtual sharp', icon: 'Crosshair', action: 'sketch:sharp', sketching: true, tip: 'Click two lines that do not meet: a point where they would, to dimension to the sharp corner.', use: 'Use it to dimension to the corner a fillet or chamfer cut off.' },      // audit SK-034
      { label: 'Collinear', icon: 'MoveHorizontal', action: 'sketch:collinear', sketching: true, tip: 'Put two lines on one straight line, as two pieces of the same edge.', use: 'Use it to align two separate line segments onto a single straight line, making them one continuous edge.' },
      { label: 'Symmetric', icon: 'FlipHorizontal2', action: 'sketch:symmetric', sketching: true, tip: 'Two points mirror each other across a line (often a centre line): keeps a profile symmetric as you change it.', use: 'Use it to keep two points mirrored across a line, ensuring a profile stays symmetric as you change it.' },
      { label: 'Smooth (G1)', icon: 'Tangent', action: 'sketch:smooth', sketching: true, tip: 'Two curves that share an end meet without a corner.', use: 'Use it when two curves share an end and you want them to meet without a corner.' },
      { label: 'Curvature (G2)', icon: 'Spline', action: 'sketch:curvature', sketching: true, tip: 'Two curves that share an end meet with the same tangent and the same curvature.', use: 'Use it when two curves sharing an end must match both tangent and curvature, unlike Smooth which only removes the corner.' },
      { label: 'Flow (G3)', icon: 'Spline', action: 'sketch:flow', sketching: true, tip: 'Two curves that share an end meet with the same curvature, changing at the same rate.', use: 'Use it for a surface that must reflect light without a break; Curvature (G2) is enough for most parts.' },
      { label: 'Polygon relation', icon: 'Hexagon', action: 'sketch:regular', sketching: true, tip: 'Select lines that close a loop: they are held as a regular polygon.', use: 'Select lines that close a loop to hold them as a regular polygon.' },
      { label: 'AutoConstrain options', icon: 'SlidersHorizontal', action: 'sketch:auto-options', sketching: true, tip: 'The angle and length tolerances AutoConstrain uses, and whether it adds the dimensions as drawn too.', use: 'Set the angle and length tolerances AutoConstrain uses, and whether it adds dimensions as drawn.' },
      { label: 'Relations list', icon: 'ClipboardList', action: 'sketch:constrainer', sketching: true, tip: 'Every relation and dimension in one list: the ones that repeat or fight the others are flagged; remove any.', use: 'Use it to list every relation and dimension in one place, marking those that repeat or fight the others.' },
      { label: 'Scale on first', icon: 'Scaling', action: 'sketch:scale-first', sketching: true, tip: 'On by default, as in SolidWorks: the first dimension of a sketch scales the whole drawing so it holds at once, keeping its proportions. Switch off to move only what it measures.', use: 'Turn it on to resize the whole sketch proportionally with one dimension; turn it off to change only the measured element.' },
      { label: 'Fully define', icon: 'Ruler', action: 'sketch:fully-define', sketching: true, tip: 'Adds the relations the drawing nearly keeps, then dimensions (baseline, chain or ordinate, from the datums you choose) until nothing is free; the list is shown to Accept first.', use: 'Use it to add dimensions to every loose point and circle in an existing sketch until nothing is free.' },
      { label: 'Dimension new shapes', icon: 'Ruler', action: 'sketch:toggle-dimnew', sketching: true, tip: 'While on, each shape you finish is dimensioned fully (like Fully define, for the new shape only).', use: 'Turn it on to automatically add dimensions to each new shape you finish, without affecting existing geometry.' },
    ] },
    { label: 'Change', commands: [
      { label: 'Trim', icon: 'Scissors', action: 'sketch:trim', sketching: true, tip: 'Cut a line, arc, circle, ellipse or spline back to the shapes either side of where you click (U). A circle becomes an arc. A shape that crosses nothing is removed. Drag a path across shapes to trim every piece it crosses (they are marked first).', use: 'Use it to cut a line, arc, or circle back to the shapes either side of where you click.' },
      { label: 'Offset', icon: 'Expand', action: 'sketch:offset', sketching: true, tip: 'Select lines, arcs and circles first: copies of them a distance away; a chain keeps its corners joined.', use: 'Select lines, arcs, or circles to create parallel copies at a set distance, keeping connected chains joined.' },
      { label: 'Fillet', icon: 'CornerUpRight', action: 'sketch:fillet', sketching: true, tip: 'Round a corner where two lines or arcs meet (O): click the corner, then type the radius.', use: 'Pick it to round a corner where two lines or arcs meet; for a flat cut use Chamfer.' },
      { label: 'Linear pattern', icon: 'Grid3x3', action: 'sketch:pattern', sketching: true, tip: 'Repeat the selected shapes a number of times, a step apart (Q). Select them first.', use: 'Use it to repeat selected shapes in a straight line with a constant step; for copies around a centre use Circular pattern.' },
      { label: 'Mirror', icon: 'FlipHorizontal2', action: 'sketch:mirror', sketching: true, tip: 'Copy the selected shapes reflected in a line (K). Select them first; Shift adds more.', use: 'Select shapes to create a static reflected copy across a line, for continuous symmetry while drawing use Dynamic mirror.' },
      { label: 'Extend', icon: 'ArrowUpToLine', action: 'sketch:extend', sketching: true, tip: 'Lengthen a line, arc or open spline to the next shape it would meet (W). Click near the end to lengthen.', use: 'Use it to lengthen a line, arc, or open spline until it meets the next shape.' },
      { label: 'Chamfer', icon: 'CornerDownRight', action: 'sketch:chamfer', sketching: true, tip: 'Cut a corner where two lines meet: equal, two distances, or a distance and an angle.', use: 'Pick it to cut a corner with a flat edge; for a rounded corner use Fillet.' },
      { label: 'Dynamic mirror', icon: 'FlipHorizontal2', action: 'sketch:dynamic-mirror', sketching: true, tip: 'Select a line (or centre line), then click this: every shape you draw afterwards gets its mirror image across it, tied by symmetric relations. Click again to stop.', use: 'Use it before drawing to create new shapes that are automatically mirrored across a line, unlike Mirror which copies existing shapes.' },
      { label: 'Circular pattern', icon: 'Disc', action: 'sketch:pattern-circular', sketching: true, tip: 'Select shapes first, click the centre: copies round it, held there (a construction ray to each, one shared angle step), as in SolidWorks.', use: 'Select shapes to copy them in a circle around a centre, using a shared angle step for each copy.' },
      { label: 'Path pattern', icon: 'Waypoints', action: 'sketch:pattern:path', sketching: true, tip: 'Select shapes first, then click a line, arc or curve: copies spread evenly along it, turning with it.', use: 'Use it to repeat shapes along a curve, such as holes along a bent edge or teeth along an arc.' },
      { label: 'Align', icon: 'Move', action: 'sketch:align', sketching: true, tip: 'Select shapes, then click a point on them, where it goes, a second point, and the way it should point.', use: 'Use it to move and turn shapes so one of their edges lines up with another place.' },
      { label: 'Stretch', icon: 'MoveHorizontal', action: 'sketch:stretch', sketching: true, tip: 'Select points with a window, click a base point and where it goes: those points move and the edges running out of the window stretch.', use: 'Use it to make part of an outline longer or shorter without redrawing it.' },
      { label: 'Lengthen', icon: 'Ruler', action: 'sketch:lengthen', sketching: true, tip: 'Click a line or arc near an end: change it by an amount, to a total length, or by a percent.', use: 'Use it to make one line or arc an exact amount longer or shorter.' },
      { label: 'Join', icon: 'Link', action: 'sketch:join', sketching: true, tip: 'Select lines in line, or arcs of one circle, that meet end to end, then click: they become one.', use: 'Use it to tidy an outline whose straight or round run was drawn in pieces.' },
      { label: 'Move', icon: 'Move', action: 'sketch:move', sketching: true, tip: 'Select shapes first, then click from and to.', use: 'Select shapes and click from and to to shift them to a new location without leaving a copy behind.' },
      { label: 'Copy', icon: 'Layers2', action: 'sketch:copy-move', sketching: true, tip: 'Select shapes first, then click from and to: a copy goes there. Ctrl+C, Ctrl+X and Ctrl+V copy, cut and paste.', use: 'Select shapes and click from and to to place a duplicate at a specific location, or use Ctrl+C and Ctrl+V.' },
      { label: 'Rotate', icon: 'RotateCcw', action: 'sketch:rotate', sketching: true, tip: 'Select shapes first, click the centre, type the angle.', use: 'Use it to turn selected shapes around a centre point by a specific angle.' },
      { label: 'Scale', icon: 'Scaling', action: 'sketch:scale', sketching: true, tip: 'Select shapes first, click the centre, type the factor.', use: 'Select shapes to enlarge or shrink them from a specific centre point by a numeric factor.' },
      { label: 'Break', icon: 'Scissors', action: 'sketch:break', sketching: true, tip: 'Split a line or arc in two where you click.', use: 'Use it to split a single line or arc into two segments at a specific point you click.' },
      { label: 'Lines to spline', icon: 'Spline', action: 'sketch:to-spline', sketching: true, tip: 'Select a chain of connected lines and splines: they become one smooth spline through their points. Points that do not shape it can be dropped (a traced or imported outline made of many short lines).', use: 'Use it to turn a chain of connected lines and splines into one smooth spline, dropping points that do not shape it.' },
      { label: 'Blend curve', icon: 'Spline', action: 'sketch:blend', sketching: true, tip: 'A smooth curve across the gap between the ends of two curves (G1, G2 with curvature, or G3 / G4).', use: 'Use it to create a smooth curve connecting the ends of two existing curves with specific continuity.' },
      { label: 'Spline handle', icon: 'Spline', action: 'sketch:spline-handle', sketching: true, tip: 'Click a fit point of a spline, then the way the curve should leave it: a tangent handle.', use: 'Select a spline fit point to adjust the tangent direction of the curve leaving that specific location.' },
      { label: 'Reset handles', icon: 'Spline', action: 'sketch:spline-handle-reset', sketching: true, tip: 'Select fit points of a spline first: their tangent handles are taken away.', use: 'Select fit points of a spline first to remove their tangent handles.' },
      { label: 'Handle size', icon: 'Spline', action: 'sketch:spline-handle-pull', sketching: true, tip: 'Select fit points that have tangent handles first, then type the angle and the length (12 mm). A plain number is the pull: 1 plain, 2 twice as hard. A double-click on the size at a handle opens the same box.', use: 'Use it to make the curve hold its direction longer, or shorter, at a handle, as the handle length does in SolidWorks.' },      // audit SK-069
      { label: 'Reverse spline', icon: 'Repeat', action: 'sketch:spline-reverse', sketching: true, tip: 'Click a spline to run it the other way round: its start becomes its end, its handles turn with it.', use: 'Use it when a sweep, a loft or a pattern along the spline should go the other way.' },      // audit SK-069
      { label: 'Curvature comb', icon: 'Activity', action: 'sketch:comb', sketching: true, tip: 'Show or hide the curvature comb on the splines of the sketch: each tooth stands out by how sharply the curve bends there.', use: 'Use it while you shape a spline to see flat spots, kinks in the bending and where it changes side.' },      // audit SK-069
      { label: 'Add spline point', icon: 'Dot', action: 'sketch:spline-point-add', sketching: true, tip: 'Click a spline where a new fit point should go.', use: 'Click a spline to insert a new fit point where you need more control over the curve\'s shape.' },
      { label: 'Remove spline point', icon: 'Dot', action: 'sketch:spline-point-remove', sketching: true, tip: 'Select fit points of a spline first: they are taken out of it.', use: 'Select fit points of a spline to delete them, for adding a point use Add spline point.' },
      { label: 'Kink spline', icon: 'Spline', action: 'sketch:kink', sketching: true, tip: 'Click a point a spline runs through: it is split there into two splines, so the curve can turn a corner.', use: 'Use it to make a sharp corner at one point of a smooth curve.' },
      { label: 'Spline weight', icon: 'Weight', action: 'sketch:weight', sketching: true, tip: 'Click a control point of a control point spline and type its weight: above 1 pulls the curve closer to it, below 1 lets it go (1 is plain).', use: 'Use it to shape a control point spline near one point without moving the point.' },
      { label: 'Elevate degree', icon: 'ChevronsUp', action: 'sketch:elevate', sketching: true, tip: 'Click a control point spline: it goes up one degree with one control point more, keeping its shape (exact for one span, a close fit for more).', use: 'Use it to get more control points to shape a control point spline finely without changing it first.' },
      { label: 'Paste at point', icon: 'ClipboardList', action: 'sketch:paste-at', sketching: true, tip: 'Click where the copied shapes go; what is copied in one sketch pastes into another.', use: 'Use it to place copied shapes at a specific point in a different sketch.' },
      { label: 'Pick region', icon: 'PaintBucket', action: 'sketch:region', sketching: true, tip: 'Click inside a closed region of crossing lines: the profile is the regions you pick.', use: 'Use it when you have crossing lines and need to select the enclosed area to define a profile.' },
    ] },
    { label: 'Bring in', commands: [
      { label: 'Project', icon: 'Scan', action: 'sketch:project', sketching: true, tip: 'Bring the body seen through the sketch plane (its folds and outline) into the sketch as fixed construction, linked to the part (Keep link).', use: 'Use it to bring the body\'s folds and outline, seen through the sketch plane, into the sketch as fixed construction.' },
      { label: 'Convert edge', icon: 'Link', action: 'sketch:convert-edge', sketching: true, tip: 'Click an edge or a corner of the part, or Ctrl+click for the whole loop: it comes into the sketch as a line of the profile, linked to the part.', use: 'Use it to take one edge, hole or corner of the part into the sketch, rather than a whole face or body.' },
      { label: 'Keep link', icon: 'Link2', action: 'sketch:keep-link', sketching: true, tip: 'Switch whether Project, Silhouette and Spun profile keep their edges linked to the part (on) or copies them as they are now.', use: 'Turn it off when projected edges should stay where they are while the part changes.' },
      { label: 'Link snaps', icon: 'LocateFixed', action: 'sketch:link-snaps', sketching: true, tip: 'Switch whether a point drawn on a corner or an edge of the part is held to it, so it follows the part (on), or takes the place only.', use: 'Turn it off to draw on the part without tying the sketch to it.' },
      { label: 'Insert DXF', group: 'Insert file', icon: 'FileInput', action: 'sketch:insert-dxf', sketching: true, starts: true, tip: 'Lines, arcs, circles, polylines and splines of a DXF file into the sketch, in the unit the file says.', use: 'Use it to import lines and curves from a millimetre-based DXF file into the sketch.' },
      { label: 'Insert SVG', group: 'Insert file', icon: 'FileImage', action: 'sketch:insert-svg', sketching: true, starts: true, tip: 'The paths, lines and shapes of an SVG drawing into the sketch (96 pixels to the inch).', use: 'Use it to import vector paths from an SVG file into the sketch, for DXF files use Insert DXF.' },
      { label: 'Aerofoil file', group: 'Insert file', icon: 'Waves', action: 'sketch:insert-aerofoil', sketching: true, starts: true, tip: 'An aerofoil coordinate file (Selig or Lednicer .dat), 100 mm chord, as a closed spline.', use: 'Use it to import a Selig or Lednicer aerofoil coordinate file as a closed spline with a 100 mm chord.' },
      { label: 'Insert shape', group: 'Block', icon: 'Component', action: 'sketch:insert-shape', sketching: true, starts: true, tip: 'A list with pictures: ready shapes, your own, and the blocks of this file. Set the sizes, then click where it goes.', use: 'Use it for a star, a keyhole, a profile or any shape drawn before, and for one more copy of a block.' },
      { label: 'Make block', group: 'Block', icon: 'Boxes', action: 'sketch:make-block', sketching: true, tip: 'The selected lines become one block with a name. Copies of it move as one piece and all follow when the block is changed.', use: 'Use it when the same shape is needed more than once, or for the links of a mechanism tried flat.' },
      { label: 'Edit block', group: 'Block', icon: 'PencilLine', action: 'sketch:edit-block', sketching: true, tip: 'Open the block of the selected copy. Press Done: every copy has the change.', use: 'Use it to change all copies of a block at once; to change one copy only, explode it.' },
      { label: 'Explode block', group: 'Block', icon: 'Expand', action: 'sketch:explode-block', sketching: true, tip: 'Write the selected copy out as plain lines. The other copies and the block stay.', use: 'Use it when one copy has to differ from the others.' },
      { label: 'Canvas', group: 'Canvas', icon: 'FileImage', action: 'sketch:canvas', sketching: true, starts: true, tip: 'Lay a picture under the sketch to trace over; it is kept with the sketch.', use: 'Use it to place a picture under the sketch to trace over, keeping it with the sketch.' },
      { label: 'Edit canvas', group: 'Canvas', icon: 'SlidersHorizontal', action: 'sketch:edit-canvas', sketching: true, tip: 'Move, size, turn and fade the picture under the sketch.', use: 'Use it to move, size, turn, or fade the picture under the sketch; for scaling to true distance use Calibrate canvas.' },
      { label: 'Calibrate canvas', group: 'Canvas', icon: 'Ruler', action: 'sketch:canvas-calibrate', sketching: true, tip: 'Click two points on the picture and type the true distance between them: the picture is scaled to match.', use: 'Use it when you know the true distance between two points on the picture and need to scale the image to match.' },
      { label: 'Straighten canvas', group: 'Canvas', icon: 'MoveHorizontal', action: 'sketch:canvas-straighten', sketching: true, tip: 'Click two points on the picture along a line that should be level: the picture turns until it is.', use: 'Use it when a line in your reference image is tilted and you need it horizontal to trace accurately.' },
      { label: 'Face edges', icon: 'Layers2', action: 'sketch:convert', sketching: true, tip: 'Bring the edges of the face you are sketching on into the sketch as fixed lines and circles, to dimension and relate your own shapes to (like Convert Entities).', use: 'Use it to dimension against the specific edges of the face you are sketching on, rather than the body\'s outline or silhouette.' },
      { label: 'Silhouette', icon: 'SquareDashed', action: 'sketch:silhouette', sketching: true, tip: 'Bring the outline of the body, seen square onto the plane, into the sketch, linked to the part (Keep link).', use: 'Use it to bring the body\'s outline, seen square onto the plane, into the sketch.' },
      { label: 'Intersect', icon: 'Scissors', action: 'sketch:intersect', sketching: true, tip: 'Bring in where the sketch plane cuts the body.', use: 'Use it to bring in the lines where the sketch plane cuts through the body, for the outline seen from the front use Silhouette.' },
      { label: 'Include 3D', icon: 'Layers3', action: 'sketch:include', sketching: true, tip: 'Keep linked 3D edges at their original depth and project their outlines into the sketch.', use: 'Use it to keep 3D edges linked at their original depth, unlike Project which brings them into the sketch plane.' },
      { label: 'Pierce', icon: 'LocateFixed', action: 'sketch:pierce', sketching: true, tip: 'Choose a curve or a path: a fixed point comes in where it goes through the sketch plane, and follows it.', use: 'Use it to hold a sweep or loft section on its path or guide.' },
      { label: 'Link curve', icon: 'Spline', action: 'sketch:curve', sketching: true, tip: 'Choose a curve of the model: it comes into the sketch as seen square onto the plane, linked.', use: 'Use it to draw against a space curve; click a line of another sketch with Convert edge instead.' },
      { label: 'Link axis', icon: 'Minus', action: 'sketch:datum', sketching: true, tip: 'Choose an axis or a line of the model: it comes into the sketch as a linked construction line.', use: 'Use it to size or relate to an axis feature.' },
      { label: 'Derived sketch', icon: 'Layers2', action: 'sketch:derived', sketching: true, starts: true, tip: 'Bring another sketch in whole: one of this file, or one a part gives out. It follows its source and stands where you put it.', use: 'Use it for the same outline on another plane or in another part; Unlink makes it a block of this sketch.' },
      { label: 'Link point', icon: 'Dot', action: 'sketch:spot', sketching: true, tip: 'Choose a point of the model: it comes into the sketch dropped square onto the plane, linked.', use: 'Use it to draw from a point feature.' },
      { label: 'Spun profile', icon: 'RotateCw', action: 'sketch:spun', sketching: true, tip: 'Select a centre line first: brings in the outline the body sweeps spinning about it, linked to the part (Keep link).', use: 'Select a centre line to bring in the outline of a body spinning about it.' },
      { label: 'Project as profile', icon: 'Scan', action: 'sketch:project-profile', sketching: true, tip: 'Switch whether Project, Silhouette, Intersect and Include bring edges in as construction (the default) or as profile edges.', use: 'Use it when you need Project, Silhouette, Intersect, or Include edges to act as profile geometry instead of fixed construction lines.' },
    ] },
    { label: 'Reference', shared: { geometry: ['Axis', 'Construct point'] }, commands: [
      { label: 'On face', group: 'Plane', icon: 'SquareMousePointer', action: 'sketch:plane-on-face', idle: true, tip: 'Click a flat face of a solid to place a plane on it (Plane from face): it follows the face when the part changes.', use: 'Pick it to place a sketch plane directly on an existing flat face, keeping it attached as the part changes.' },
      { label: 'Origin plane', group: 'Plane', kind: 'Origin plane (XY, XZ, YZ)', icon: 'Layers', class: 'Geometry.Planes.StandardPlane', idle: true, tip: 'Pick Top (XY), Front (XZ) or Right (YZ) from the list. You get that plane through the origin, to sketch on or to offset from.' },
      { label: 'Offset plane', group: 'Plane', kind: 'Offset', icon: 'Layers2', class: 'Geometry.Planes.OffsetPlane', idle: true, tip: 'Click a plane or flat face, then type the distance (a negative distance goes the other way). You get a parallel plane that far away, to sketch on.' },
      { label: 'Angle plane', group: 'Plane', kind: 'At an angle', icon: 'DraftingCompass', class: 'Geometry.Planes.AnglePlane', idle: true, tip: 'Click a plane or flat face, choose which of its axes to tilt about (or a hinge line), type the angle. You get a plane tilted that far, to sketch on.' },
      { label: 'Through point', group: 'Plane', kind: 'Through a point', icon: 'LocateFixed', class: 'Geometry.Planes.PlaneThroughPoint', idle: true, tip: 'Click the point it goes through (a corner or a point you made), then the plane or flat face it stays parallel to. You get a parallel plane through that point.' },
    ] },
    { label: 'Check', commands: [
      { label: 'Inspect sketch', icon: 'Search', action: 'sketch:inspect', sketching: true, tip: 'Degrees of freedom, loose ends, branches, crossing curves and repeated relations, shown on the drawing.', use: 'Use it to find missing dimensions, loose ends, or crossing curves before finishing a sketch.' },
      { label: 'Look at', icon: 'Target', action: 'sketch:look', sketching: true, tip: 'Face the sketch plane and fit the drawing.', use: 'Use it to face the sketch plane and fit the drawing when the view is tilted or zoomed out.' },
      { label: 'Grid', icon: 'Grid2x2', action: 'sketch:toggle-grid', sketching: true, tip: 'Show or hide the grid (Snap to grid is in the properties panel).', use: 'Use it to toggle the background grid for visual alignment, while Snap to grid in properties controls actual point locking.' },
      { label: 'Construction', icon: 'SquareDashed', action: 'sketch:construction-toggle', sketching: true, tip: 'Switch the selected lines and curves between profile and construction.', use: 'Use it to mark lines and curves as construction geometry, so they guide other shapes without becoming part of the final profile.' },
      { label: 'Dimensions', icon: 'Ruler', action: 'sketch:toggle-dims', sketching: true, tip: 'Show or hide the dimensions in the sketch, to see the shape without the numbers.', use: 'Use it to hide the numbers in a sketch so you can see the shape outline without the dimension values.' },
      { label: 'Relations', icon: 'Equal', action: 'sketch:toggle-rules', sketching: true, tip: 'Show or hide the relations (horizontal, tangent, equal ...) on the shapes.', use: 'Use it to see the relation symbols on your sketch; for the numbers use Dimensions, for the dots use Points.' },
      { label: 'Points', icon: 'Dot', action: 'sketch:toggle-points', sketching: true, tip: 'Show or hide the sketch points (ends, centres, spline points) to see the outline alone.', use: 'Use it to hide sketch points like ends and centres so you can see the outline alone.' },
      { label: 'Free directions', icon: 'Move', action: 'sketch:toggle-freedom', sketching: true, tip: 'Show an arrow on each point that can still move: one line along its only way, a cross when it can go any way.', use: 'Use it to find what is still missing when a sketch is not fully defined: a point with one arrow needs one more size or relation, a cross needs two.' },   // gap audit SK-091
      { label: 'Shaded part', icon: 'Box', action: 'sketch:toggle-shaded', sketching: true, tip: 'Show the part shaded behind the sketch (the 3D view, normal to the plane at the same scale), or only its outlines.', use: 'Use it to see the solid you are sketching on behind the drawing; turn it off for a plain background.' },   // SK-019
      { label: 'Orbit', icon: 'Orbit', action: 'sketch:orbit', sketching: true, tip: 'Turn the 3D view to see the sketch on its plane in the part; Normal to (Esc, Ctrl+8) brings it back to draw on.', use: 'Use it to check where the sketch sits on the part in 3D; drawing happens only while normal to the plane.' },   // SK-019
      { label: 'Slice', icon: 'Scissors', action: 'sketch:slice', sketching: true, tip: 'Cut the body away at the sketch plane: only the cut through it is drawn under the sketch.', use: 'Use it to see the cross-section of a solid at the sketch plane, drawing only the cut through it.' },
      { label: 'Select points', icon: 'Dot', action: 'sketch:select-points', sketching: true, tip: 'Selection filter: can a click select points.', use: 'Turn it on to click and select specific points in a sketch, rather than curves or dimensions.' },
      { label: 'Select curves', icon: 'Spline', action: 'sketch:select-curves', sketching: true, tip: 'Selection filter: can a click select lines and curves.', use: 'Turn it on to click and select lines or curves, instead of points, dimensions, or relations.' },
      { label: 'Select dimensions', icon: 'Ruler', action: 'sketch:select-dims', sketching: true, tip: 'Selection filter: can a click select dimensions.', use: 'Turn it on to click and select dimensions in a sketch, instead of points, curves, or relations.' },
      { label: 'Select relations', icon: 'Equal', action: 'sketch:select-rules', sketching: true, tip: 'Selection filter: can a click select relations.', use: 'Turn it on to click and select relations, unlike Select points or Select curves which target geometry.' },
      { label: 'Finish + Auto', icon: 'CheckCheck', action: 'sketch:auto-finish', sketching: true, tip: 'Finish first adds the relations the drawing nearly keeps (AutoConstrain).', use: 'Use it to add the missing relations a sketch nearly keeps, for a full definition from the origin use Fully define.' },
    ] },
    { label: 'Finish', end: true, commands: [
      { label: 'Undo', icon: 'Undo2', action: 'sketch:undo', sketching: true, tip: 'Undo the last sketch change (Ctrl+Z).', use: 'Use it to reverse the most recent change you made while drawing a sketch.' },
      { label: 'Cancel sketch', caption: 'Cancel', icon: 'X', action: 'sketch:cancel', sketching: true, tip: 'Leave the sketch without changing the model; asks first when you have drawn something (Esc).', use: 'Use it to exit the sketch without applying changes to the model, discarding any geometry you have drawn.' },
      { label: 'Finish', icon: 'Check', action: 'sketch:finish', sketching: true, tip: 'Write the sketch into the model (Ctrl+Enter).', use: 'Use it to commit the current sketch to the model, unlike Cancel sketch which discards changes.' },
    ] },
  ] },
  // The Model tab is grouped by the question you are asking, not by kind of tool: where am I working (Reference), make a shape (Form),
  // add or remove material (Material), finish edges (Refine), copy and place (Repeat), the aircraft-structure parts (Structure), moulded-part features (Plastic), and
  // make it parametric (Drive). Each panel promotes a few buttons; its label opens a menu of everything else (ribbonMenu.js).
  // `more` lists classes that are not buttons but keep a one-key shortcut.
  { id: 'model', label: 'Solid', panels: [
    { label: 'Make', columns: 6, more: [{ class: 'Geometry.Solids.Box', key: 'b' }], commands: [
      // columns: 6 — Sweep is a first-row feature in the CAD programs this follows (pass 8: it sat in the drop-down, behind Loft)
      // Extrude and Cut are one class with end conditions per direction, draft, thin and From (Audit PF-001, PF-004, 2026-12-08); the older classes,
      // one end condition each, stay below them in the split-button menus so files that use them still open and can be edited.
      { label: 'Extrude', icon: 'ArrowUpToLine', group: 'Extrude', kind: 'Extrude (all end conditions)', class: 'Geometry.Solids.Extrude', key: 'e', tip: 'Click a closed sketch, then choose how each direction ends: blind, through all, up to next, a vertex, a face, a body or a plane, or mid plane. Tick Direction 2, Draft or Thin feature to add them. New, Join or Cut with the bodies.' },
      { label: 'Extrude blind', icon: 'ArrowUpToLine', group: 'Extrude', kind: 'Blind', class: 'Geometry.Solids.ExtrudeClosedProfile', tip: 'Click a closed sketch, then type the depth or drag the arrow in the 3D view, and choose New, Join or Cut. You get a solid grown square out of the sketch plane.' },
      { label: 'Extrude both ways', icon: 'MoveVertical', group: 'Extrude', kind: 'Mid plane (both ways)', class: 'Geometry.Solids.ExtrudeSymmetric', tip: 'Half the distance each way from the profile plane, so the distance is the whole thickness: a divider or web on a mid-plane.' },
      { label: 'Extrude to plane', icon: 'Layers2', group: 'Extrude', kind: 'Up to a plane', class: 'Geometry.Solids.ExtrudeToPlane', tip: 'Extrude up to another plane (a plane on a face, an offset plane): the distance is worked out, and an offset can go past it or stop short.' },
      { label: 'Extrude to face', icon: 'Layers2', group: 'Extrude', kind: 'Up to a face', class: 'Geometry.Solids.ExtrudeToFace', tip: 'Extrude up to a face of a solid, flat or curved: pick a point on the face. Offset goes past the face or stops short of it (offset from surface).' },
      { label: 'Extrude to point', icon: 'ArrowUpToLine', group: 'Extrude', kind: 'Up to a vertex', class: 'Geometry.Solids.ExtrudeToPoint', tip: 'Extrude up to a vertex or a point: the end lies on the plane through it square to the extrusion. Offset goes past it or stops short.' },
      { label: 'Extrude to body', icon: 'Layers2', group: 'Extrude', kind: 'Up to a body', class: 'Geometry.Solids.ExtrudeToBody', tip: 'Extrude until the profile meets a body, ending on the first face of it that the profile reaches, flat or curved. Reverse goes the other way.' },
      { label: 'Extrude up to next', icon: 'ArrowUpToLine', group: 'Extrude', kind: 'Up to next', class: 'Geometry.Solids.ExtrudeUpToNext', tip: 'Extrude until the profile meets the next face of a solid, and join it to that solid: no distance, no face to pick. Reverse goes the other way.' },
      { label: 'Extrude two sides', icon: 'SeparatorVertical', group: 'Extrude', kind: 'Two sides', class: 'Geometry.Solids.ExtrudeTwoSides', tip: 'Click a closed sketch, then type the depth on side 1 (the way the sketch faces) and on side 2 (the other way); you get one solid reaching a different distance each way.' },
      { label: 'Extrude drafted', icon: 'Triangle', group: 'Extrude', kind: 'Drafted', class: 'Geometry.Solids.ExtrudeDrafted', tip: 'Click a closed sketch, then type the depth and the draft angle (positive narrows it as it grows); you get a solid with leaning side walls, for moulded and cast parts. A second side and the corner rule wait folded.' },
      { label: 'Extrude thin', icon: 'SquareDashed', group: 'Extrude', kind: 'Thin wall', class: 'Geometry.Solids.ExtrudeThin', tip: 'Click a closed sketch, type the depth and the wall, then choose where the wall goes (inside the outline, centred on it, outside or both); you get a thin-walled tube, channel or sleeve.' },
      { label: 'Feature extrude', icon: 'ArrowUpToLine', group: 'Extrude', kind: 'Feature (up to a face)', class: 'Geometry.Operations.FeatureExtrude', tip: 'Click the solid and a closed sketch on it, choose Add or Cut, then how far: up to a face you click (flat or curved), through all, or a distance; draft is optional. You get a boss or a pocket on that solid.' },
      { label: 'Cut', icon: 'Scissors', group: 'Cut', caption: 'Cut', kind: 'Cut (all end conditions)', class: 'Geometry.Solids.Extrude', bindings: { operation: '"cut"' }, key: 'd', tip: 'Click a closed sketch on the part, then choose how far the cut goes: blind, through all, up to next, a vertex, a face, a body or a plane, or mid plane, with a second direction, draft or a thin wall if you want them.' },
      { label: 'Extrude cut', icon: 'Scissors', group: 'Cut', caption: 'Cut', kind: 'Extrude to a depth', class: 'Geometry.Operations.ExtrudeCut', tip: 'Click the sketch, then the body to cut (a model with one body takes it), type the depth. You get the profile cut into the solid, one way or both ways.' },
      { label: 'Cut to face', icon: 'Scissors', group: 'Cut', caption: 'Cut', kind: 'Up to a face', class: 'Geometry.Operations.CutToFace', tip: 'Cut a profile into a solid up to a face: a pocket that stops on that face.' },
      { label: 'Revolve cut', icon: 'RotateCw', group: 'Cut', caption: 'Cut', kind: 'Revolve', class: 'Geometry.Operations.RevolveCut', tip: 'Cut what a profile sweeps out turning about an axis: a groove, a bore, a turned neck. Click the round face or edge to turn it about.' },
      { label: 'Cut through all', icon: 'Scissors', group: 'Cut', caption: 'Cut', kind: 'Through all', class: 'Geometry.Operations.ExtrudeCutThroughAll', tip: 'Cut a profile out of a solid all the way through it: no distance to type. A cut that splits the part keeps both pieces.' },
      { label: 'Solid sweep', icon: 'Waypoints', group: 'Cut', caption: 'Cut', kind: 'Tool body along a path', class: 'Geometry.Operations.SolidSweep', tip: 'Click the tool body (a ball or a flat-ended cylinder, drawn at the start of the path), then the path: the space the tool sweeps is cut from the bodies, as a cutter would.' },   // Audit PF-024
      { label: 'Cut up to next', icon: 'Scissors', group: 'Cut', caption: 'Cut', kind: 'Up to next', class: 'Geometry.Operations.CutUpToNext', tip: 'Click the solid and a closed sketch on it; you get a cut through the first wall it meets that stops on the far side of that wall, with no depth to type.' },
      { label: 'Cut by solid', icon: 'Scissors', group: 'Cut', caption: 'Cut', kind: 'By another solid', class: 'Geometry.Boolean.BooleanDifference', tip: 'Click the body to keep, then the body to cut away (more cutters go in Tools). You get the first body with the second taken out of it: holes, slots, pockets.' },
      { label: 'Revolve', group: 'Revolve', kind: 'Revolve a sketch', icon: 'RotateCw', class: 'Geometry.Solids.RevolveProfile', key: 'r', tip: 'Click a closed sketch, then the axis to turn it about (a centre line, an axis or a straight edge), set the angle (360 for all round). You get a turned solid: a hub, a bottle, a pulley.' },
      { label: 'Feature revolve', group: 'Revolve', kind: 'Feature (add or cut on a solid)', icon: 'RotateCw', class: 'Geometry.Operations.FeatureRevolve', tip: 'Add or cut a profile turned about an axis on a solid: a collar or a groove. Click the round face or edge to turn it about.' },
      { label: 'Hole', icon: 'CircleDot', group: 'Hole', kind: 'Click on a face', class: 'Geometry.Operations.HoleAtPoints', key: 'h', tip: 'Click where each hole goes on a face of the solid, then set the diameter and depth (0 = through).' },
      { label: 'Hole by coordinates', icon: 'CircleDot', group: 'Hole', kind: 'By coordinates', class: 'Geometry.Operations.HoleSolid', tip: 'Click the face where the hole goes (inside a round face it takes the centre), then set the diameter and the depth: the hole goes square into that face. Typed x, y, z (under More) drill straight down instead. Hole wizard gives standard sizes.' },
      { label: 'Hole wizard', icon: 'CircleDot', group: 'Hole', kind: 'Standard sizes', class: 'Geometry.Hardware.HoleWizard', tip: 'Simple, counterbore, counterdrill, countersink or tapped holes by standard size (M1.6-M64), with a fit and a depth, at one point or several. Listed in the bill of materials.' },
      { label: 'Thread', icon: 'Cable', group: 'Hole', kind: 'On a round face', class: 'Geometry.Hardware.ThreadOnFace', tip: 'Click the round face of a shaft or bore, then choose the size (auto fits it) and the length; you get an outside or inside thread. Inch, trapezoidal, Acme or buttress forms and more starts wait under Thread form.' },
      { label: 'Sweep', icon: 'Waypoints', group: 'Sweep', class: 'Geometry.Solids.Sweep', key: 'w', tip: 'A profile swept along a path: bent bars, rails, channels. Pipe is the round case.' },
      { label: 'Pipe', icon: 'Spline', group: 'Sweep', class: 'Geometry.Solids.PipeAlongCurve', key: 't', tip: 'Click the path (a 3D sketch, a polyline or a curve), type the diameter, and a wall for a hollow tube. You get a round pipe along the path with rounded bends and flat ends.' },
      { label: 'Sweep through sections', icon: 'Waypoints', group: 'Sweep', class: 'Geometry.Solids.SweepSections', tip: 'Click the path, then the sections in order along it; you get a solid that changes smoothly from one section to the next. With one section, open Size along the path to grow or shrink it.' },
      { label: 'Evolved sweep', icon: 'Frame', group: 'Sweep', class: 'Geometry.Solids.EvolvedSweep', tip: 'Click a closed sketch for the outline, then a sketch of the section on the Front plane (Sketch it now draws either). The section runs round the outline, outside corners rounded: mouldings, rails round a panel, gutters.' },
      { label: 'Feature sweep', icon: 'Waypoints', group: 'Sweep', class: 'Geometry.Operations.FeatureSweep', tip: 'Add or cut a profile swept along a path on a solid: a channel or a rail.' },
      // the loft a SolidWorks user means: through the profiles of sketches (pass 5: Loft opened the circles-only loft, and a sketch could not be
      // picked into it); the loft through circle sections keeps its own entry
      { label: 'Loft sketches', icon: 'Layers3', group: 'Loft', class: 'Geometry.Solids.LoftSketches', tip: 'A solid through outlines you drew in sketches on different planes: click each sketch in order (rectangles, circles, ovals: fuselages, hulls, ducts).' },
      { label: 'Loft circles', icon: 'Mountain', group: 'Loft', class: 'Geometry.Solids.LoftSolid', tip: 'A solid through circle sections in order (straight sides between them): a fuselage, a bottle or a tapered tube from round stations.' },
      { label: 'Guided loft', icon: 'Mountain', group: 'Loft', class: 'Geometry.Solids.GuidedLoft', tip: 'Click the sections in order, then the guide curves the skin should follow; you get a loft whose sides run along the guides.' },
      { label: 'Loft with options', icon: 'Mountain', group: 'Loft', class: 'Geometry.Solids.LoftOptions', tip: 'Click the sections in order, then open Skin, Ends or Thin feature if you need them; you get a loft that can have flat or smooth sides, close to a point (a nose, a spire) or leave an end straight.' },
      { label: 'Box', icon: 'Box', group: 'Primitive', class: 'Geometry.Solids.Box', tip: 'Click where the corner goes (it starts at the origin), type the length, width and height along X, Y and Z; anchor centre puts the click at its middle. You get a box, no sketch needed.' },
      { label: 'Cylinder', icon: 'Cylinder', group: 'Primitive', class: 'Geometry.Solids.Cylinder', tip: 'A cylinder from radius and height: click a hole or shaft face for a pin or sleeve along it, a rim for a boss out of it, or nothing to stand it on the origin along Z.' },
      { label: 'Sphere', icon: 'Globe', group: 'Primitive', class: 'Geometry.Solids.Sphere', tip: 'Click where the centre goes (it starts at the origin), type the radius or the diameter. You get a ball, as a new body or joined to or cut from others.' },
      { label: 'Cone', icon: 'Triangle', group: 'Primitive', class: 'Geometry.Solids.Cone', tip: 'A cone or frustum from two radii and a height: click a round face, a rim or a straight edge for its axis, or nothing to stand it on the origin along Z.' },
      { label: 'Torus', icon: 'Donut', group: 'Primitive', class: 'Geometry.Solids.Torus', tip: 'Click where the centre goes (it starts at the origin), set the axis it rings round (0, 0, 1 lies flat), the ring radius and the tube radius. You get a ring: tyres, o-rings, rims.' },
      { label: 'Wedge', icon: 'Triangle', group: 'Primitive', class: 'Geometry.Solids.Wedge', tip: 'A block whose top is narrowed in X: a ramp, a chock, a tapered block.' },
      { label: 'Coil', icon: 'Waves', group: 'Primitive', class: 'Geometry.Solids.Coil', tip: 'Click a shaft or bore face (or an edge) for the axis it winds round, type the coil radius, the pitch (rise per turn), the turns and the wire size. You get a coil spring.' },
      { label: 'Rib', icon: 'Cuboid', class: 'Geometry.Solids.Rib', tip: 'Click an open sketch line between walls, type the thickness and depth, then choose whether it stands out of the sketch plane or grows in it; you get a thin wall: a stiffener, web or gusset. Join it with Union.' },
      { label: 'Bounding solid', icon: 'BoxSelect', class: 'Geometry.Solids.BoundingSolid', tip: 'The smallest box round a part, square to the axes or turned to fit: the stock size for Make > Cost.' },
      { label: 'Boundary fill', icon: 'PaintBucket', class: 'Geometry.Solids.BoundaryFill', tip: 'Click the solids (and any planes or surfaces) that close off a space, then a face of each region to keep. You get those regions as one solid: fill between parts or keep one slice.' },
      { label: 'Web', icon: 'Triangle', class: 'Geometry.Operations.Web', tip: 'Click a sketch of the free edge (or Sketch it now); its plane comes with it. You get a thin wall from that edge out to the walls it meets.' },
      { label: 'Emboss', icon: 'ArrowUpToLine', class: 'Geometry.Operations.Emboss', tip: 'Raise a closed profile out of a face: logos, labels, pads (as Plastic > Emboss).' },
      { label: 'Boss', icon: 'CircleDot', class: 'Geometry.Operations.Boss', tip: 'Click the face where the boss stands, at its middle, then the diameter, height and hole. You get a round post square to that face with a blind hole for a screw or insert.' },
      { label: 'Lip', icon: 'Frame', class: 'Geometry.Operations.Lip', tip: 'Click the face, where the middle of the rectangle goes, then its size, wall and height. You get a thin wall round the rectangle: the tongue of a lid-and-case joint. Groove is the mating slot.' },
      { label: 'Snap fit', icon: 'CornerUpRight', class: 'Geometry.Operations.SnapHook', tip: 'Click the face where the hook stands, at the middle of its base, then its size and catch. You get a cantilever snap-fit arm with a ramped catch (as Plastic > Snap hook).' },
      { label: 'Rest', icon: 'Layers2', class: 'Geometry.Operations.Rest', tip: 'A ledge a lid or circuit board rests on (as Plastic > Rest).' },
      { label: 'Beam', section: 'Ready shapes', icon: 'Frame', class: 'Geometry.Solids.RectBeam', tip: 'Click the edge it runs along (or a round face for its axis), type the width, height and wall (0 gives a solid bar). You get a rectangular beam or tube: frames and weldments.' },
      { label: 'SubD from outline', section: 'Ready shapes', icon: 'Egg', class: 'Geometry.Solids.SubDFromOutline', tip: 'Make an organic solid from a flat outline: give its points in order, the thickness and the plane normal; the cage is made for you and smoothed (a chess knight head, a handle, a leaf).' },
      { label: 'SubD form', section: 'Ready shapes', icon: 'Egg', class: 'Geometry.Solids.SubDSolid', tip: 'Shape an organic solid from a coarse cage of quads that is smoothed (subdivision): give the cage points and its quads, mark edges to keep sharp, and choose how smooth. For figures, heads, animals, handles and smooth housings.' },
      { label: 'Edit cage', section: 'Ready shapes', icon: 'Egg', action: 'subd:edit-cage', needs: 'Geometry.Solids.SubDSolid', tip: 'Show the cage of a SubD form in the 3D view and shape it by hand: drag its points, edges and faces, insert a loop, crease an edge from 0 to 100 % or mirror it across a plane.', use: 'Use it to shape an organic form by eye: a mouse, a handle, a helmet.' },
      { label: 'SubD from scan', section: 'Ready shapes', icon: 'Egg', class: 'Geometry.Solids.SubDFromMesh', tip: 'Click a closed scan and say how many cage faces each way. You get a smooth SubD body over it, with its cage to edit by hand.' },
      { label: 'Shaped tube', section: 'Ready shapes', icon: 'Cable', class: 'Geometry.Solids.ShapedTube', tip: 'A tube or bar along a path with an oval, aero, rounded rectangle, rectangle or round section that can change size and shape from start to end: pick the path, choose the section and its width and height (and at the end), and a wall for a hollow tube.' },
      { label: 'Round tube', section: 'Ready shapes', icon: 'Cable', class: 'Geometry.Solids.HollowTube', tip: 'Click the start, then the end (a corner, an edge or a face; a click near a corner takes the corner), then set the outside radius and the wall. You get a straight hollow tube between them: frame tubes, seatposts, pipes. Weldments > Structural member runs tubes along sketch lines.' },
      { label: 'Sheet flange', section: 'Ready shapes', icon: 'FoldVertical', class: 'Geometry.SheetMetal.SheetMetalFlange', tip: 'Click where its corner goes, or click a face to stand it on that face (its flange rises along the face normal); type the thickness, inside bend radius, base length, flange height and width. You get an L-shaped sheet-metal part that unfolds; Sheet Metal > Base flange starts from your own sketch.' },
      { label: 'Space frame', section: 'Ready shapes', icon: 'Network', class: 'Geometry.Assembly.SolidSpaceFrame', tip: 'Click the upper surface, then the lower one, set how many bays across each way and the tube radius. You get a lattice of round members between them: top, bottom and diagonal web.' },
      { label: 'Sprocket', section: 'Ready shapes', icon: 'Cog', class: 'Geometry.Solids.Sprocket', tip: 'Click the face it lies on, where its centre goes (its axis runs along the face normal), then the number of teeth, the root and tip radius, the thickness and the bore. With no click it stands at the typed centre, its axis along Y.' },
      { label: 'Diagrid', section: 'Ready shapes', icon: 'Grid2x2', class: 'Geometry.Assembly.DiagridOnSurface', tip: 'Click a surface, set how many divisions each way. You get a diagonal grid of lines over it, one diagonal per patch alternating, and its nodes: a base for diagrid members.' },
    ] },
    { label: 'Change', commands: [
      { label: 'Fillet', icon: 'CornerUpRight', group: 'Fillet', kind: 'Constant radius', class: 'Geometry.Operations.FilletEdges', key: 'f', tip: 'Round off the edges of a solid, such as a box, with a constant radius: pick the edges, then set the radius.' },
      { label: 'Variable fillet', icon: 'CornerUpRight', group: 'Fillet', kind: 'Variable radius', class: 'Geometry.Operations.FilletEdgesVariable', tip: 'Round edges with a radius that changes steadily from one end of the edge to the other.' },
      { label: 'Multiple radius fillet', icon: 'CornerUpRight', group: 'Fillet', kind: 'Multiple radius', class: 'Geometry.Operations.FilletMultiRadius', tip: 'Round several edges in one fillet, each edge picked with its own radius (the radii list matches the picks in order).' },
      { label: 'Face fillet', icon: 'CornerUpRight', group: 'Fillet', kind: 'Face fillet', class: 'Geometry.Operations.FilletBetweenFaces', tip: 'Round the edge two faces share by picking the two faces instead of the edge. Faces with a gap between them need Surface fillet.' },
      { label: 'Full round fillet', icon: 'CornerUpRight', group: 'Fillet', kind: 'Full round', class: 'Geometry.Operations.FilletFullRound', tip: 'Round away a strip face between two parallel side faces into one half-round: pick the middle face.' },
      { label: 'Junction blend', icon: 'CornerUpRight', group: 'Fillet', kind: 'Where bodies meet', class: 'Geometry.Operations.JunctionBlend', tip: 'Join a tube, boss or handle to a body and round the seam where they meet in one step: pick the target and the tool, type the radius, or pick points along the seam with their own radii for a blend that varies.' },
      { label: 'Setback fillet', icon: 'CornerUpRight', group: 'Fillet', kind: 'Setback corner', class: 'Geometry.Operations.FilletSetback', tip: 'Click the corner point where three or more edges meet, then type the fillet radius and the setback (how far back along each edge the corner patch starts, more than the radius); you get one smooth corner patch.' },
      { label: 'Fillet radius law', icon: 'CornerUpRight', group: 'Fillet', kind: 'Radius law', class: 'Geometry.Operations.FilletLaw', tip: 'Click the edges (or name them with a word), then type the radii along each edge: two make a taper, three a swell or a waist. Nothing is rounded until edges are chosen.' },
      { label: 'Chamfer', icon: 'CornerDownRight', group: 'Chamfer', kind: 'Equal distance', class: 'Geometry.Operations.ChamferEdges', key: 'c', tip: 'Bevel the edges of a solid with a flat cut of equal distance on both faces: pick the edges, then set the distance.' },
      { label: 'Corner chamfer', icon: 'CornerDownRight', group: 'Chamfer', kind: 'A corner', class: 'Geometry.Operations.ChamferVertex', tip: 'Cut a corner off with one flat face: click near the corner and type how far along each edge the cut starts.' },
      { label: 'Chamfer two distances', icon: 'CornerDownRight', group: 'Chamfer', kind: 'Two distances', class: 'Geometry.Operations.ChamferEdgesTwoDistances', tip: 'Bevel edges with a different distance on each of the two faces.' },
      { label: 'Chamfer distance and angle', icon: 'CornerDownRight', group: 'Chamfer', kind: 'Distance and angle', class: 'Geometry.Operations.ChamferEdgesAngle', tip: 'Bevel edges by a distance along one face and the angle the bevel makes with it.' },
      { label: 'Shell', icon: 'SquareDashed', class: 'Geometry.Operations.ShellSolid', key: 's', tip: 'Click the solid, then the faces to remove as openings, or choose Open (top, bottom or both); type the wall thickness. You get the part hollowed to that wall.' },
      { label: 'Union', icon: 'Combine', group: 'Combine', class: 'Geometry.Boolean.BooleanUnion', key: 'u', tip: 'Join solids into one: the target, the tool and any further solids listed in Tools, for example [boss.solid, rib.solid].' },
      { label: 'Intersect', icon: 'Merge', group: 'Combine', class: 'Geometry.Boolean.BooleanIntersection', key: 'i', tip: 'Click the first body, then the second (more go in Tools). You get only the volume they share; everything else of both is taken away.' },
      { label: 'Glue', icon: 'Combine', group: 'Combine', class: 'Geometry.Operations.GlueSolids', tip: 'Join a part that sits face to face on another, on the faces where they touch: quicker than a union.' },
      { label: 'Trim', icon: 'Scissors', group: 'Trim', class: 'Geometry.Operations.TrimByPlane', tip: 'Click the solid, then the plane or flat face to cut with, then click the part on the side to keep; you get that part only: a half-model, a section or a part cut to length. Split keeps both sides.' },
      { label: 'Split', icon: 'Scissors', group: 'Trim', class: 'Geometry.Operations.SplitSolid', tip: 'Cut a solid by a plane and keep both halves as separate solids.' },
      { label: 'Split by surface', icon: 'Scissors', group: 'Trim', class: 'Geometry.Operations.SplitBySurface', tip: 'Click the solid, then the surfaces to cut with, or a sketch of lines (Sketch it now) swept through it along the sketch plane normal. Every piece is kept.' },
      { label: 'Trim by side', icon: 'Scissors', group: 'Trim', class: 'Geometry.Operations.HalfSpaceTrim', tip: 'Keep the part of a solid on the side of a plane that holds a point: no need to know which way the plane faces.' },
      { label: 'Grip texture', icon: 'Grid2x2', class: 'Geometry.Operations.SkinTexture', tip: 'Click the skin where the middle of the patch goes. You get evenly spaced dots or ribs that follow the curve, raised or cut.' },
      { label: 'Knurl', icon: 'Grid3x3', class: 'Geometry.Operations.Knurl', tip: 'Straight or diamond knurling on a round face: click the face, set the pitch and depth.' },
      { label: 'Indent', icon: 'Mountain', class: 'Geometry.Operations.Indent', tip: 'Press the shape of one body into another: a pocket, or a dent with a wall for thin plates and shells.' },
      { label: 'Draft', icon: 'Triangle', class: 'Geometry.Operations.DraftFaces', tip: 'Click the part, the faces to tilt, then the neutral plane they tilt about (often the parting plane); type the angle. The part then leaves the mould square to that plane.' },
      { label: 'Draft wall', icon: 'Triangle', class: 'Geometry.Operations.DraftWall', tip: 'Click a curved part standing on its parting plane, then the plane; type the angle. Where the skin leans too little you get a straight drafted wall down to the plane.' },
      { label: 'Press pull', icon: 'Move3d', class: 'Geometry.Operations.PressPullFaces', key: 'q', tip: 'Click the flat faces to move, then type how far: positive pulls them out and adds material, negative pushes them in; you get the part with those faces moved and their neighbours following.' },
      { label: 'Face distance', icon: 'MoveHorizontal', class: 'Geometry.Operations.FaceDistance', tip: 'Type the size between two parallel faces: the second face moves. For imported bodies.' },
      { label: 'Delete face', icon: 'Minus', class: 'Geometry.Operations.DeleteFaces', tip: 'Remove faces and let the neighbours close the gap: a rounded edge, a hole or a boss taken off.' },
      { label: 'Offset face', icon: 'Expand', group: 'Faces', kind: 'Offset', class: 'Geometry.Operations.OffsetFace', tip: 'Move the faces you click along their normals, flat or curved: a bore made wider, a boss fatter. The other faces stay.' },
      { label: 'Move face', icon: 'Move', group: 'Faces', kind: 'Move or turn', class: 'Geometry.Operations.MoveFace', tip: 'Move the faces you click by a distance, or turn them about an axis: a hole or boss moves as a whole, one flat face takes the solid with it.' },   // Audit PF-049
      { label: 'Replace face', icon: 'Layers', group: 'Faces', kind: 'Replace', class: 'Geometry.Operations.ReplaceFace', tip: 'Click the faces to replace, then the face to go to (on this part or another), or choose a plane. The solid is run on or cut back to it.' },
      { label: 'Reshape face', icon: 'Mountain', group: 'Faces', kind: 'Reshape', class: 'Geometry.Operations.ReshapeFace', tip: 'Rebuild a face as a smooth surface through its edges and points you give: a domed lid, a bulged panel.' },
      { label: 'Split face', icon: 'Scissors', group: 'Faces', kind: 'Split', class: 'Geometry.Operations.SplitFace', tip: 'Click the faces to split, then a flat face whose plane cuts them (an offset moves it), or choose a plane. You get each face cut in two along that line: split lines for draft, decals and parting.' },
      { label: 'Radiate surface', icon: 'Layers', group: 'Faces', kind: 'Radiate from an edge', class: 'Geometry.Surfaces.RadiateSurface', tip: 'A flat surface running out from an edge of a part within a reference plane: a mould parting surface or a flange.' },
      { label: 'Mid-surface', icon: 'Layers', group: 'Faces', kind: 'Middle of a wall', class: 'Geometry.Surfaces.MidSurface', tip: 'The surface half way through a thin wall: pick a face of the wall.' },
      { label: 'Offset surface', icon: 'Layers', group: 'Faces', kind: 'Offset surface', class: 'Geometry.Surfaces.OffsetFaceSurface', tip: 'A copy of a face as a surface, a distance off it.' },
      { label: 'Remove body', icon: 'Minus', class: 'Geometry.Operations.RemoveBody', tip: 'Click each body to leave out of a multi-body result. The features that made them stay in the history.' },
      { label: 'Offset', icon: 'Expand', class: 'Geometry.Operations.OffsetSolid', tip: 'Grow or shrink every face of a solid by a distance: a skin, a clearance, a mould cavity.' },
      { label: 'Scale', group: 'Scale', kind: 'One body', icon: 'Scaling', class: 'Geometry.Operations.ScaleSolid', tip: 'Click the body, type one factor (2 doubles it) and click a point to scale about (empty: its middle). Non-uniform gives a factor per axis.' },
      { label: 'Scale bodies', group: 'Scale', kind: 'Multiple bodies', icon: 'Scaling', class: 'Geometry.Operations.ScaleSolids', tip: 'Click the bodies, type one factor and click a point to scale about (empty: the middle of them all). Non-uniform gives a factor per axis.' },
      { label: 'Flex', icon: 'Waves', class: 'Geometry.Operations.FlexSolid', tip: 'Bend, twist, taper or stretch a whole body along an axis line: pick the body and the line (the part between its start and end is deformed, the rest is carried along), then choose the mode and the angle or factor. Push moves the skin out round places you click; along lays a straight body along a curve.' },
    ] },
    { label: 'Arrange', commands: [
      { label: 'Move', icon: 'Move', group: 'Place', class: 'Geometry.Operations.TranslateSolid', key: 'm', tip: 'Click the body, choose the way (X, Y, Z or an edge you click) and type the distance, or drag the arrow in the 3D view. You get the body in its new place, material kept. Move/Copy also turns and copies.' },
      { label: 'Rotate', icon: 'RotateCcw', group: 'Place', class: 'Geometry.Operations.RotateSolid', key: 'o', tip: 'Turn a body about an axis: click the body, then a round face, a hole rim or a straight edge to turn it about (on it or on another part), and type the angle.' },
      { label: 'Move/Copy', icon: 'Move', group: 'Place', class: 'Geometry.Operations.MoveCopy', tip: 'Click the body and type how far along X, Y and Z. Turn turns it about an axis or a clicked face or edge; Copies keeps the original and repeats the move.' },
      { label: 'Align', icon: 'Link', group: 'Place', class: 'Geometry.Operations.AlignSolid', tip: 'Click a face or edge of the body to move, then the face or edge it lines up with on another body (the clicks pick the bodies): face to face, in one plane, or axis on axis.' },
      { label: 'Move to touch', icon: 'ArrowDownToLine', group: 'Place', class: 'Geometry.Operations.MoveToTouch', tip: 'Move a body along a direction until it touches another, then on into it by an overlap: a ball set on a dome, a bar against a curved body.' },
      // the feature versions first: the button shows the first until another is used, and SolidWorks' Mirror and Pattern start on features (sketch pass 6:
      // Linear pattern of a slot cut opened on whole solids, which copies the whole plate)
      { label: 'Mirror', icon: 'FlipHorizontal2', group: 'Mirror', kind: 'A feature', key: 'x', class: 'Geometry.Operations.MirrorFeature', tip: 'The same hole, cut, boss or fillet on the other side of a plane: pick the feature, then the plane (Origin.YZ, Origin.XZ or a plane of your own). Mirror the result again to reach all four corners.' },
      { label: 'Mirror features', icon: 'FlipHorizontal2', group: 'Mirror', kind: 'Several features', class: 'Geometry.Operations.MirrorFeatures', tip: 'Click the features in the Browser (or their bodies in the 3D view), then the plane or flat face to mirror about. They are mirrored on the same body at once.' },
      { label: 'Mirror bodies', icon: 'FlipHorizontal2', group: 'Mirror', kind: 'Whole body', class: 'Geometry.Operations.MirrorSolid', tip: 'The mirror image of a whole solid across a plane (pick a plane, or a point and a normal). Keep original is on: you get the solid and its image joined in one; turn it off for the image alone.' },
      { label: 'Linear pattern', icon: 'LayoutGrid', group: 'Pattern', kind: 'A feature in a row', key: 'n', class: 'Geometry.Operations.LinearFeaturePattern', tip: 'Copies of a hole, cut or boss on the same body in a row: pick the feature, a direction, the spacing and how many in all.' },
      { label: 'Circular pattern', icon: 'Disc', group: 'Pattern', kind: 'A feature round an axis', key: 'g', class: 'Geometry.Operations.CircularFeaturePattern', tip: 'Copies of a hole, cut or boss on the same body round an axis, spread evenly over an angle (360 deg for all round): a bolt circle. Click the feature, then the bore or rim it goes round.' },
      { label: 'Pattern at points', icon: 'Grid3x3', group: 'Pattern', kind: 'At points (sketch or table)', class: 'Geometry.Operations.PatternAtPoints', tip: 'Copies of a body at a list of points, each turned by its own angle: the sketch- and table-driven pattern.' },
      { label: 'Fill pattern', icon: 'Grid3x3', group: 'Pattern', kind: 'Fill a region', class: 'Geometry.Operations.FillPattern', tip: 'Copies of a body filling a closed outline on a square or staggered grid, a margin in from the edge: perforations, vents, studs.' },
      { label: 'Rectangular pattern', icon: 'Grid3x3', group: 'Pattern', kind: 'Whole solids in a grid', class: 'Geometry.Operations.RectangularPattern', tip: 'Click the body, then for each direction choose the way (X, Y, Z or an edge you click), the spacing (or drag its arrow) and how many. You get a two-way grid of copies; "2,3" in Skip leaves column 2, row 3 empty.' },
      { label: 'Linear pattern (bodies)', icon: 'Grid3x3', group: 'Pattern', kind: 'Whole solids in a row', class: 'Geometry.Operations.LinearPattern', tip: 'Click the body, choose the way (X, Y, Z or an edge you click), type the spacing or drag the arrow, and how many in all (the original counts as one). You get a row of copies; Skip leaves places out.' },
      { label: 'Circular pattern (bodies)', icon: 'Repeat', group: 'Pattern', kind: 'Whole solids round an axis', class: 'Geometry.Operations.CircularPattern', tip: 'Copies of a whole body round an axis: click the body, then the hub or shaft face (or a rim) they go round; set how many and over what angle.' },
      { label: 'Path pattern', icon: 'Spline', group: 'Pattern', class: 'Geometry.Operations.PatternOnPath', tip: 'Click the solid and the path (a sketch or an edge curve; or Sketch it now), then give the count: spread evenly, or set a spacing. The copies start at the start of the path.' },
    ] },
    { label: 'Reference', shared: { geometry: ['Plane', 'Axis', 'Construct point'] }, commands: [
    ] },
    { label: 'Check', shared: { inspect: ['Measure', 'Section', 'Mass properties'] }, commands: [
    ] },
    { label: 'Set up', commands: [
      { label: 'Parameters', icon: 'FunctionSquare', action: 'parameters', key: 'p', tip: 'The values that drive the model (lengths, angles, counts): change one and every feature that uses it follows. Also sweeps, configurations and the parameter graph.', use: 'Change a single value like a length or angle to update every feature that uses it.' },
      { label: 'Assign material', icon: 'Palette', class: 'Geometry.Operations.AssignMaterial', key: 'a', tip: 'Click the body, then choose its material (Steel, Aluminium 6061, ABS Plastic and more) or type a density. The shape stays; mass, centre of gravity, colour and the bill of materials use it.' },
      { label: 'Configuration table', caption: 'Config table', icon: 'TableProperties', action: 'parameters:table', tip: 'Every configuration as a row and every parameter as a column (as Manage > Parameters).', use: 'Use it to view all configurations as rows and parameters as columns, for saving named sets use Configure.' },
      { label: 'Configure', icon: 'SlidersHorizontal', action: 'parameters:configurations', tip: 'Save and apply named sets of parameter values.', use: 'Use it to save and apply named sets of parameter values for a part.' },
      { label: 'Study', icon: 'Waves', action: 'parameters:sweep', tip: 'Rebuild across a parameter range and see what holds at each value.', use: 'Use it to rebuild the model across a parameter range and see what holds at each value.' },
      { label: 'Library', icon: 'Database', action: 'materials:browse', tip: 'Browse the materials library, including recycled and bio-based options, and import an EduPack table.', use: 'Browse the materials library, including recycled and bio-based options, or import an EduPack table.' },
    ] },
  ] },
  { id: 'geometry', label: 'Reference', panels: [
    { label: 'Make', columns: 6, commands: [
      // the plane drawn most (SolidWorks' Plane with a distance): first in the Plane button, so it is there at any window width (pass 5: it was in
      // the Planes group past the right edge at 1280 px, and the Plane button's list had no offset plane)
      { label: 'Offset plane', icon: 'Layers2', group: 'Plane', kind: 'Offset', class: 'Geometry.Planes.OffsetPlane', tip: 'Click a plane or flat face, then type the distance (a negative distance goes the other way). You get a parallel plane that far away, to sketch on.' },
      { label: 'Angle plane', icon: 'DraftingCompass', group: 'Plane', kind: 'At an angle', class: 'Geometry.Planes.AnglePlane', tip: 'Click a plane or flat face, choose which of its axes to tilt about (or a hinge line), type the angle. You get a plane tilted that far, to sketch on.' },
      // Audit PF-037: one Plane entry driven by the references, as SolidWorks' Plane: AutoPlane works the construction out from 1 to 3 picks
      { label: 'Plane from picks', icon: 'Layers', group: 'Plane', kind: 'From 1 to 3 picks', class: 'Geometry.Planes.AutoPlane', tip: 'Click 1 to 3 faces, edges or corners of the part: the plane is worked out from them (on a flat face, touching a round face, halfway between two faces, through two edges, through an edge and a corner, parallel to a face through a corner, or through three corners). Or give each pick a constraint (coincident, parallel, perpendicular, angle, offset, mid) and a number of planes.', use: 'Use it when you know what the plane should touch or pass through rather than which kind of plane it is.' },
      { label: 'Mid plane', icon: 'SeparatorVertical', group: 'Plane', kind: 'Midplane', class: 'Geometry.Planes.MidPlane', tip: 'The plane halfway between two flat faces: click one point on each. Parallel faces give the mid-plane of a slab; faces at an angle give the plane that halves it.' },
      { label: 'Plane through two edges', icon: 'Layers2', group: 'Plane', kind: 'Through two edges', class: 'Geometry.Planes.PlaneThroughEdges', tip: 'The plane through two straight edges that lie in one plane: click a point on each edge.' },
      { label: 'Plane through axis and point', icon: 'Layers', group: 'Plane', kind: 'Axis and point', class: 'Geometry.Planes.PlaneThroughAxisPoint', tip: 'Click a straight edge or an axis, then a point or corner off it. You get the plane that holds both, to sketch on along the axis.' },
      { label: 'Plane through three points', icon: 'Triangle', group: 'Plane', kind: 'Three points', class: 'Geometry.Planes.PlaneThreePoints', tip: 'The plane through three points; anticlockwise seen from above gives a normal pointing up.' },
      { label: 'Tangent plane', icon: 'SquareMousePointer', group: 'Plane', kind: 'Tangent to a face', class: 'Geometry.Planes.TangentPlane', tip: 'The plane touching a face at the point you click, flat or curved: sketch on a cylinder or sphere.' },
      { label: 'Plane along path', icon: 'Waypoints', group: 'Plane', kind: 'Along a path', class: 'Geometry.Planes.PlaneAlongPath', tip: 'The plane square to a path a distance (or a fraction of its length) along it: sweep sections, cuts along a path.' },
      { label: 'Perpendicular plane', icon: 'Square', group: 'Plane', kind: 'Perpendicular', class: 'Geometry.Planes.PerpendicularPlane', tip: 'A plane through an axis square to another plane, or square to the axis through a point. Click a shaft (its round face) or an edge for the axis.' },
      { label: 'Standard plane', group: 'Plane', kind: 'Origin plane (XY, XZ, YZ)', icon: 'Layers', class: 'Geometry.Planes.StandardPlane', tip: 'Pick Top (XY), Front (XZ) or Right (YZ) from the list. You get that plane through the origin, to sketch on or to offset from.' },
      { label: 'Plane through point', group: 'Plane', kind: 'Through a point', icon: 'LocateFixed', class: 'Geometry.Planes.PlaneThroughPoint', tip: 'Click the point it goes through (a corner or a point you made), then the plane or flat face it stays parallel to. You get a parallel plane through that point.' },
      { label: 'Axis through cylinder', icon: 'Cylinder', group: 'Axis', kind: 'Through a round face', class: 'Geometry.Curves.AxisThroughRound', tip: 'The axis of a cylinder, cone, torus or sphere face you click, as long as the face: for joints, patterns and Revolve.' },
      { label: 'Axis normal to face', icon: 'ArrowUpToLine', group: 'Axis', kind: 'Normal to a face', class: 'Geometry.Curves.AxisNormalToFace', tip: 'An axis standing square out of a face at the point you click.' },
      { label: 'Axis through two planes', icon: 'Slash', group: 'Axis', kind: 'Two planes', class: 'Geometry.Curves.AxisThroughPlanes', tip: 'Click two planes or flat faces that are not parallel, then set the length. You get the axis line where they meet.' },
      { label: 'Axis through edge', icon: 'Slash', group: 'Axis', kind: 'Through an edge', class: 'Geometry.Curves.AxisThroughEdge', tip: 'A straight edge as an axis, or the axis of a circular edge you click.' },
      // TG-044 (tool guide re-check 2026-12-09): the one Two point line on this tab; Lines > Line was the same class again, so its key and tip came here
      { label: 'Axis', group: 'Axis', kind: 'Through two points', icon: 'Slash', class: 'Geometry.Curves.TwoPointLine', key: 'l', idle: true, tip: 'Click the start point, then the end point (corners or points you made). You get a straight line between them: an axis for Revolve, patterns and Rotate, a path or a beam line.' },
      { label: 'Point at vertex', icon: 'MapPin', group: 'Construct point', kind: 'At a vertex', class: 'Geometry.Points.PointAtVertex', tip: 'The corner of a solid nearest to where you click, as a point that follows the part.' },
      { label: 'Point through two edges', icon: 'Crosshair', group: 'Construct point', kind: 'Two edges', class: 'Geometry.Points.PointThroughEdges', tip: 'Where two edges cross (or halfway across the gap where they pass): click a point on each edge.' },
      { label: 'Point through three planes', icon: 'Crosshair', group: 'Construct point', kind: 'Three planes', class: 'Geometry.Points.PointThroughPlanes', tip: 'Click three planes or flat faces that meet at a corner. You get the one point all three share: a datum point.' },
      { label: 'Point at centre', icon: 'CircleDot', group: 'Construct point', kind: 'Centre of a circle', class: 'Geometry.Points.PointAtCentre', tip: 'The centre of the circular edge, sphere or torus you click, with its axis: hole and bolt-circle work.' },
      { label: 'Point at edge and plane', icon: 'LocateFixed', group: 'Construct point', kind: 'Edge and plane', class: 'Geometry.Points.PointAtEdgePlane', tip: 'Click the edge, then the plane it passes through (Extend lets the edge run on past its ends). You get the point where the edge pierces the plane.' },
      { label: 'Point at edge and face', icon: 'LocateFixed', group: 'Construct point', kind: 'Edge and face', class: 'Geometry.Points.PointAtEdgeFace', tip: 'Where an edge you click pierces a face of another (or the same) solid.' },
      { label: 'Point on curve', icon: 'LocateFixed', group: 'Construct point', kind: 'Along a curve', class: 'Geometry.Points.PointOnCurve', tip: 'The point a fraction of the way along any curve (0 its start, 1 its end), with the curve direction there.' },
      { label: 'Point on face', icon: 'LocateFixed', group: 'Construct point', kind: 'On a face', class: 'Geometry.Points.PointOnFace', tip: 'A point lying on a face you click, slid across it by u and v (0 to 1), with the face normal there.' },
      { label: 'Point', group: 'Construct point', kind: 'At x, y, z', icon: 'MapPin', class: 'Geometry.Points.PointXYZ', tip: 'Click a corner, edge or face in the 3D view (a click near a corner takes the corner), or type x, y and z. You get a fixed point there, to place or aim other features at.' },
      // Audit PF-038: a named datum frame Measure, Mass properties and Export read their numbers in
      { label: 'Coordinate system', icon: 'Move3d', class: 'Geometry.Operations.CoordinateSystem', tip: 'Click the part, then a point for the origin (a point on a face takes the face normal as Z) and set the X axis. Measure, Mass properties and Export can give their numbers in it.', use: 'Use it when numbers must be read from a datum other than the world origin: centre of mass about a mounting point, distances along the axes of the part, or a STEP file with its origin at the base of the part.' },
      { label: 'Grid', icon: 'Grid3x3', class: 'Geometry.Points.RectangularGrid', tip: 'Type how many rows and columns of points (they count points, not gaps) and the spacing in X and Y. You get a grid of points from the origin; Then makes holes, tapped holes or fasteners at them.' },
      { label: 'Offset point', icon: 'Dot', class: 'Geometry.Points.PointOffset', tip: 'Click the point to start from, then type how far to move along X, Y and Z. You get a new point that far away, which follows the first one.' },
    ] },
    { label: 'Curves', commands: [
      // Audit SK-033 (2026-12-08): 3D curves, not sketch tools: hidden while a sketch is open (Spiral stayed enabled in a sketch)
      { label: 'Polyline', icon: 'Waypoints', class: 'Geometry.Curves.Polyline', idle: true, tip: 'Click points one after another in the 3D view, in order. You get an open chain of straight lines through them: a sweep path or a route.' },
      { label: 'Spline', icon: 'Spline', class: 'Geometry.Curves.SplineCurve', idle: true, tip: 'Click the points the curve passes through, in order; turn on Closed for a loop. You get a smooth curve through them, for sweeps, lofts and guides.' },
      { label: '3D arc', icon: 'Spline', group: 'Construct curve', kind: 'Arc through three points', class: 'Geometry.Curves.Arc3D', tip: 'The exact arc through three points in space: a path for Sweep and Plane along path.' },
      { label: 'Surface intersection', icon: 'Merge', group: 'Construct curve', kind: 'Two faces', class: 'Geometry.Curves.SurfaceIntersection', tip: 'Click a face of one solid, then a face of another (or of the same one); the clicks pick the solids. You get the exact line where they meet, or where their surfaces would meet if they ran on.' },
      { label: 'Spiral', icon: 'Waves', class: 'Geometry.Curves.Spiral', idle: true, tip: 'A curve winding from a start radius to an end radius over a number of turns, flat or rising: a path for a clock spring, a scroll or a spiral groove.' },
      { label: 'Curve along edges', icon: 'Link', class: 'Geometry.Curves.EdgeChainCurve', tip: 'Edges of a body you click, joined end to end into one curve: a sweep path, a loft guide or a patch boundary.' },
      { label: 'Iso curve', icon: 'Grid2x2', class: 'Geometry.Curves.IsoCurve', tip: 'Click a point on a face, choose which of its two grid directions the line runs in. You get the curve across the face through that point: a guide curve, or a look at how the surface is laid out.' },
      { label: 'Two-view curve', icon: 'Spline', class: 'Geometry.Curves.TwoViewCurve', tip: 'Click the side view of a curve, then its top view. You get the one curve in space that looks like both.', use: 'Draw the spine of a handle or the edge of a hull.' },
      { label: 'Blend curve', icon: 'Merge', class: 'Geometry.Curves.BlendCurve', tip: 'Click two curves. You get a smooth bridge between their nearest ends: tangent (G1) or with the same curvature (G2).' },
      { label: 'Control curve', icon: 'Spline', class: 'Geometry.Curves.ControlCurve', idle: true, tip: 'Click the control points in order. You get a smooth curve that leans toward them and touches only the first and the last.' },
      { label: 'Rebuild curve', icon: 'Waves', class: 'Geometry.Curves.RebuildCurve', tip: 'Click a curve with too many points (traced, projected, scanned). You get the same curve with few, even control points, and how far it strays.' },
      { label: 'Offset on surface', icon: 'Copy', class: 'Geometry.Curves.OffsetOnSurface', tip: 'Click a curve that lies on a curved part, then the part, and type the distance. You get the curve moved sideways over the skin.' },
      { label: 'Draft curve', icon: 'Triangle', class: 'Geometry.Curves.DraftCurve', tip: 'Click a part and type an angle. You get the line where its skin leans that much to the pull; at 0 it is the parting line.', use: 'Find where a mould should part on a curved housing.' },
      { label: 'Project to surface', icon: 'Scan', class: 'Geometry.Curves.NormalProjectCurve', tip: 'Click the sketch curve, then the face to project onto (it names the solid too). The curve is wrapped onto the face along its normals.' },
      { label: 'Outline', icon: 'SquareDashed', class: 'Geometry.Curves.OutlineProjection', tip: 'Click the solid, then the plane to look square onto. You get its visible edges and silhouette drawn on that plane, to trace or dimension against.' },
      { label: 'Divide curve', icon: 'Waypoints', class: 'Geometry.Curves.DivideCurve', tip: 'Click a curve or edge, type how many equal pieces to divide it into. You get the points between the pieces, both ends included (4 pieces give 5 points).' },
      { label: 'Sketch on surface', icon: 'Scan', class: 'Geometry.Curves.ProjectProfileToSurface', tip: 'A sketch laid on a surface: a closed profile projected onto it, along its normals or straight along a direction (an outline drawn in plan, laid on a skin).' },
      // sketch-made profiles the Model tab uses directly (P3)
      { label: 'Text', icon: 'FileText', class: 'Geometry.Sketches.TextProfile', tip: 'Click the plane to write on, type the words and the letter height. You get the letters as a closed profile on it: Extrude, Emboss or Engrave them next.' },
    ] },
    { label: 'Profiles', commands: [
      { label: 'Rectangle', icon: 'Square', class: 'Geometry.Profiles.RectangleProfile2', tip: 'Click an origin plane (XY, XZ or YZ) for its plane, then where its middle goes, and type the two side lengths. You get a closed rectangle to extrude; Sketch > Rectangle draws one with two clicks on any face.' },
      { label: 'Rounded rectangle', icon: 'BoxSelect', class: 'Geometry.Profiles.RoundedRectangleProfile', tip: 'Choose the plane it lies in (XY, XZ or YZ), click where its centre goes (or type it), then the width, height and corner radius. You get a closed rounded rectangle to extrude or loft.' },
      { label: 'Circle', icon: 'Circle', class: 'Geometry.Profiles.CircleProfile', tip: 'Click the plane or flat face, then the centre point, then type the radius. You get a closed circle to extrude, revolve or loft; Sketch > Circle draws one in a sketch.' },
      { label: 'Polygon', icon: 'Hexagon', class: 'Geometry.Profiles.ClosedPolygonProfile', tip: 'Click the corners in order, all in one plane; the last one joins back to the first. You get a closed straight-sided outline to extrude.' },
      { label: 'Project profile', icon: 'Scan', class: 'Geometry.Curves.NormalProjectProfile', tip: 'Click the closed sketch, then the curved face to project onto (it names the solid too). For embossing on curved parts.' },
      { label: 'Spun profile', icon: 'RotateCw', class: 'Geometry.Curves.SpunProfile', tip: 'The outline a part sweeps when turned about an axis (approximate). Click its round face or an edge for the axis.' },
      { label: 'Fit section', icon: 'Spline', class: 'Geometry.Curves.FitSectionCurve', tip: 'Click a scanned or triangulated body, then choose the plane to cut it with; you get a smooth curve fitted to that section, to sketch or loft from (reverse engineering).' },
      { label: 'Mesh section', icon: 'FileInput', class: 'Geometry.Curves.FitMeshFileSection', tip: 'Browse for an STL file in the model library, then choose the plane to cut it with; you get a smooth curve fitted to that section of the scan (reverse engineering).' },
      { label: 'Reference sketch', icon: 'Layers2', class: 'Geometry.Sketches.ReferenceSketch', tip: 'A sketch that projects, intersects, includes or spins the edges of solids onto its plane, linked to them.' },
      { label: '2D fillet', icon: 'CornerUpRight', class: 'Geometry.Sketches.FilletProfile2D', tip: 'Round corners of a closed profile with the exact 2D fillet.' },
      { label: '2D chamfer', icon: 'CornerDownRight', class: 'Geometry.Sketches.ChamferProfile2D', tip: 'Click a closed sketch or profile, type the distance. You get the same outline with every sharp corner cut back that far along both edges.' },
    ] },
  ] },
  { id: 'surface', label: 'Surface', panels: [
    { label: 'Make', columns: 6, commands: [
      { label: 'Loft', group: 'Loft', kind: 'Straight between sections', icon: 'Mountain', class: 'Geometry.Surfaces.LoftSurface', tip: 'Click the section circles in order, two or more. You get an open surface through them, straight between sections; Smooth loft takes away the kinks.' },
      { label: 'Smooth loft', group: 'Loft', kind: 'Smooth through sections', icon: 'Waves', class: 'Geometry.Surfaces.SmoothLoftSurface', tip: 'Click the section circles in order, two or more. You get a smooth open surface through them with no kinks between sections: a nose or a tail cone.' },
      { label: 'Multi-section', group: 'Loft', kind: 'Sections and guide curves', icon: 'Layers3', class: 'Geometry.Surfaces.MultiSectionSurface', tip: 'Click the first section, then the last section, then the two guide curves that run between them. You get a surface from one section to the other that follows the guides.' },
      { label: 'Extrude surface', icon: 'MoveHorizontal', class: 'Geometry.Surfaces.ExtrudeSurface', tip: 'Click a sketch curve (or Sketch it now), choose the direction and type the length. You get a surface swept along it: a wing skin, a duct wall. Thicken it next.' },
      { label: 'Revolve surface', icon: 'RotateCw', class: 'Geometry.Surfaces.RevolveSurface', tip: 'A surface made by turning an open curve about an axis: a nozzle wall, a dome skin. Click a round face or an edge for the axis.' },
      { label: 'Sweep surface', icon: 'Waypoints', class: 'Geometry.Surfaces.SweepSurface', tip: 'A surface made by sweeping an open curve along a path: a gutter, a duct wall, a trim strip.' },
      { label: 'Boundary surface', icon: 'BoxSelect', class: 'Geometry.Surfaces.BoundarySurface', tip: 'Click the curves round the opening, end to end, then choose how it meets the surfaces next to it: touching, tangent (G1, no crease) or smooth (G2); you get a patch that closes the opening.' },
      { label: 'Net surface', icon: 'Grid3x3', class: 'Geometry.Surfaces.NetSurface', tip: 'Click the curves that run one way, then the curves that cross them. You get one smooth surface through all of them; its outer edges can run smoothly into the surfaces next to it.' },
      { label: 'Fill surface', icon: 'PaintBucket', class: 'Geometry.Surfaces.FillSurface', tip: 'Click the curves round the opening, one closed loop: a closed sketch (or Sketch it now), or edges as curves. You get a smooth surface across it.' },
      { label: 'Planar face', icon: 'Square', class: 'Geometry.Surfaces.PlanarFace', tip: 'Click a closed sketch or profile that lies flat. You get a flat surface filling the outline, to sew, thicken or trim.' },
      { label: 'Ruled surface', icon: 'Slash', class: 'Geometry.Surfaces.RuledSurface', tip: 'Straight lines from one curve to another: a developable panel, a strake.' },
      { label: 'Blend surface', icon: 'Merge', class: 'Geometry.Surfaces.BlendSurface', tip: 'Click the first surface near the edge the bridge starts from, then the second near the edge it ends on (the clicks pick the surfaces). You get a bridge across the gap, tangent to both.' },
      { label: 'Section', group: 'Section', kind: 'A surface', icon: 'Scissors', class: 'Geometry.Surfaces.SectionSolid', tip: 'The cross-section a plane cuts out of a solid, as a surface.' },
      { label: 'Section curve', group: 'Section', kind: 'A curve, with its length', icon: 'Scissors', class: 'Geometry.Curves.SectionCurve', tip: 'The exact line a plane cuts on a solid, with its length (a cut length or perimeter) and how many loops.' },
      { label: 'Intersection curve', icon: 'Spline', class: 'Geometry.Curves.IntersectionCurve', tip: 'The exact line where two solids meet or cross, with its length.' },
      { label: 'Bilinear patch', group: 'Patch', kind: 'Four corners', icon: 'Diamond', class: 'Geometry.Surfaces.BilinearPatch', tip: 'Click four corners: a corner, the one beside it, the one on its other side, then the far corner. You get a surface with straight edges between them, twisted if they are not in one plane.' },
      { label: 'Rectangular patch', group: 'Patch', kind: 'Width and depth', icon: 'Grid2x2', class: 'Geometry.Surfaces.RectangularPatch', tip: 'Type the width and depth, and the rises that tilt it or a twist that lifts its far corner. You get a rectangular surface from the origin, for quick panels and tests.' },
      { label: 'Saddle', group: 'Patch', kind: 'Saddle', icon: 'Waves', class: 'Geometry.Surfaces.SaddleSurface', tip: 'Type the width and depth, the height, and how far two opposite corners rise above the other two. You get a saddle-shaped surface, for trying out surface tools.' },
      { label: 'Control-point patch', group: 'Patch', kind: 'By control points', icon: 'Grid3x3', class: 'Geometry.Surfaces.ControlPointSurface', tip: 'A surface drawn by a grid of control points at the degree you choose (3 is usual): it is pulled toward the points, not through them, so it stays fair. Then use Edit points to drag them.', use: 'Use it for class-A surfaces shaped by a few points: a car side, a phone back.' },
      { label: 'Fit curve', section: 'Convert', icon: 'Spline', class: 'Geometry.Curves.FitCurve', tip: 'Click the measured points in order (corners snap), or choose a list of points. You get a smooth curve within the tolerance of them.' },
      { label: 'Faired curve', section: 'Convert', icon: 'Waves', class: 'Geometry.Curves.FairedCurve', tip: 'Click the start and end points, choose the plane they lie in, set the angle the line leaves each end at (same angles: an arch; opposite: an S). You get a smooth fair curve: hull and fuselage lines.' },
      { label: 'Join curves', section: 'Convert', icon: 'Link', class: 'Geometry.Curves.JoinCurves', tip: 'Curves that meet end to end joined into one B-spline.' },
    ] },
    { label: 'Change', commands: [
      { label: 'Trim', group: 'Trim', kind: 'Trim', icon: 'Scissors', class: 'Geometry.Surfaces.TrimSurface', tip: 'Cut a surface where another surface crosses it and keep the side of a point.' },
      { label: 'Untrim', group: 'Trim', kind: 'Untrim', icon: 'Maximize', class: 'Geometry.Surfaces.UntrimSurface', tip: 'The whole surface a trimmed surface lies on: holes and trimmed corners removed.' },
      { label: 'Extend', icon: 'Expand', class: 'Geometry.Surfaces.ExtendSurface', tip: 'Grow a surface past its edge nearest a point (or every edge) by a length, smoothly.' },
      { label: 'Offset surface', icon: 'Layers2', class: 'Geometry.Surfaces.OffsetSurface', tip: 'The surface moved along its normal by a distance.' },
      { label: 'Surface fillet', group: 'Surface fillet', kind: 'Between two faces', icon: 'CornerUpRight', class: 'Geometry.Surfaces.SurfaceFillet', tip: 'Click a point on each of the two faces, on the side where the round should go, then set the radius and what is trimmed. You get a rounded corner between two separate surfaces or bodies.' },
      { label: 'Fillet solids', group: 'Surface fillet', kind: 'Between two solids', icon: 'CornerUpRight', class: 'Geometry.Surfaces.SurfaceFilletSolids', tip: 'Click the face of the first solid, then the face of the second where they cross (the clicks pick the solids), type the radius. You get the corner rounded: the two joined with the fillet, or the fillet added to the first.' },
      { label: 'Thicken', icon: 'Layers', class: 'Geometry.Surfaces.ThickenSurface', tip: 'A solid from a surface: it is thickened along its normal, against it, or half each way.' },
      { label: 'Plies', icon: 'Layers3', class: 'Geometry.Operations.PlyStack', tip: 'Click a surface and list the plies: name, material, thickness, angle. You get the laminate as one solid with its mass.', use: 'Keep the lay-up of a composite part.' },   // TR-144
      { label: 'Drape ply', icon: 'Grid3x3', class: 'Geometry.Operations.PlyDrape', tip: 'Click one curved or flat surface and set the angle of the ply. You get the net of the cloth, red where it shears too much, and the flat ply to cut.', use: 'See whether a ply can be laid on a curved face, and get its flat pattern.' },
      { label: 'Stitch', group: 'Stitch', kind: 'Into a solid', icon: 'Combine', class: 'Geometry.Surfaces.StitchSurfaces', tip: 'Click every surface round a volume (top, bottom and sides); you get one closed solid, and a gap is refused. To join surfaces into an open skin instead, use Sew.' },
      { label: 'Sew', group: 'Stitch', kind: 'Into one surface', icon: 'Link', class: 'Geometry.Surfaces.SewSurfaces', tip: 'Click surfaces that share edges; you get them joined into one surface that may stay open, as the panels of a skin. To close surfaces round a volume into a solid, use Stitch.' },
      { label: 'Unstitch', icon: 'Boxes', class: 'Geometry.Surfaces.Unstitch', tip: 'Take a solid apart into its faces, each its own surface.' },
      { label: 'Mirror surface', icon: 'FlipHorizontal2', class: 'Geometry.Surfaces.MirrorSurface', tip: 'Click a surface, then the mirror plane. You get the other half, sewn to the first when Join is on.', use: 'Draw half of a symmetric product and get the whole.' },
      { label: 'Move surface', icon: 'Move3d', class: 'Geometry.Surfaces.MoveSurface', tip: 'Click a surface and type how far it goes, turns or grows. You get a moved copy; the original stays.' },
      { label: 'Reverse normal', icon: 'FlipHorizontal2', class: 'Geometry.Surfaces.ReverseNormal', tip: 'The same surface facing the other way, so a thicken or offset goes to the other side.' },
      { label: 'Fair', icon: 'Waves', class: 'Geometry.Surfaces.FairSurface', tip: 'Smooth a surface: rebuilt as a thin plate on its boundary through a few of its own points.' },
      { label: 'Filler', icon: 'PaintBucket', class: 'Geometry.Surfaces.SurfaceFiller', tip: 'Click the surface, then the edge of the hole. You get a patch across the hole, tangent to the surface round it; sew it on next.' },
      { label: 'Match', icon: 'Link2', class: 'Geometry.Surfaces.MatchSurface', tip: 'Click the surface to change, then the surface to match it to; click near the edge that moves, choose tangent or curvature. You get the first surface pulled onto the edge of the second, with no gap or kink.' },
      { label: 'Rebuild', icon: 'RefreshCw', class: 'Geometry.Surfaces.RebuildSurface', tip: 'Click a surface and choose the degree and how many control points each way: it is rebuilt as a clean, even B-spline, and you see how far it moved (deviation).', use: 'Use it to make an imported or heavy surface light and fair before you shape it.' },
      { label: 'Merge', icon: 'Merge', class: 'Geometry.Surfaces.MergeSurfaces', tip: 'Click two surfaces that meet along an edge: they become one B-spline surface with no seam; you see how far it moved (deviation).', use: 'Use it to join two patches into one before shaping it by its points.' },
      { label: 'Edit points', icon: 'Grid3x3', action: 'patch:edit-points', needs: 'Geometry.Surfaces.ControlPointSurface', tip: 'Show the control points of a control-point patch in the 3D view and drag them: one point, a whole row or column, in the screen or along the surface normal.', use: 'Use it to shape a class-A surface by eye.' },
      { label: 'To B-spline', section: 'Convert', icon: 'Spline', class: 'Geometry.Surfaces.ConvertToNurbs', tip: 'Every face of a surface as a B-spline (NURBS) surface; the shape does not change.' },
      { label: 'Convert mesh', section: 'Convert', icon: 'Cuboid', class: 'Geometry.Surfaces.ConvertMesh', tip: 'A watertight mesh from Insert mesh as a solid; triangles in one plane merged into one face.' },
      { label: 'Surface from points', section: 'Convert', icon: 'Scan', class: 'Geometry.Surfaces.PointCloudSurface', tip: 'Click the measured points or choose a list of them; From a points file reads a scan file instead. You get a smooth surface through them.' },
    ] },
    { label: 'Reference', commands: [
      { label: 'Sample grid', icon: 'Grid3x3', class: 'Geometry.Surfaces.SampleGrid', tip: 'Click a surface, set how many rows and columns of samples (edges included). You get a grid of points on the surface with the direction square to it at each one.' },
      { label: 'Cell centres', icon: 'Crosshair', class: 'Geometry.Surfaces.SampleCellCenters', tip: 'Click a surface, set how many divisions each way. You get one point at the middle of each patch of that grid, with the direction square to the surface there.' },
      { label: 'Point and normal', icon: 'Move3d', class: 'Geometry.Surfaces.SurfacePointNormal', tip: 'Click a surface, type u and v (0 to 1 across each way; 0.5 and 0.5 is the middle). You get the point there and the direction square to the surface.' },
      // TG-087 (2026-12-09): Offset triangles is construction data (point pairs and grid places from a sample grid): All modules and this panel's more menu only
    ] },
    { label: 'Check', shared: { an_surface: ['Continuity', 'Zebra', 'Curvature map'] }, commands: [
    ] },
  ] },
  // Assemble: joints put a part's frame on a parent's and leave it the motion of its type; couplings and motion links move one joint by another's value. Positions,
  // reach, studies, traces and contact sets work on the model's joint parameters (mtstudio/motion/assembly_study.py), so the MT file stays the one record.
  { id: 'assemble', label: 'Assemble', panels: [
    { label: 'Make', columns: 6, commands: [
      { label: 'Insert design', icon: 'Library', action: 'app:library-open', tip: 'Open the Model Library: the + beside a design or a library part inserts it into the open model as a component you can mate and move. Its parameters stay editable.', use: 'Insert a design or library part from the Model Library into your open model as a component you can mate and move.' },
      { label: 'New component', icon: 'Component', class: 'Geometry.Assembly.Component', tip: 'Name a set of parts as one component, listed in the bill of materials: pick the parts. They stay where they are drawn (its origin is the world origin unless you move it under More).' },
      { label: 'Standard parts', icon: 'CircleDot', class: 'Geometry.Hardware.StandardPart', tip: 'Pins, bearings, retaining rings, keys, seals, bushes, screws, nuts and washers by standard and size: click where it goes, then pick the family and size.' },
      { label: 'Fastener', group: 'Fastener', kind: 'Screw, washers and nut', icon: 'Layers3', class: 'Geometry.Hardware.IsoFastenerStack', tip: 'A screw or bolt with washers and a nut through a grip, listed in the bill of materials. Click the hole rim it goes in.' },
      { label: 'Screws in holes', group: 'Fastener', kind: 'Screws in holes, sized by them', icon: 'Layers3', class: 'Geometry.Hardware.FastenersInHoles', tip: 'Click a hole, then the parts it goes through. You get the screw, washers and nut that fit, long enough for the stack, in every hole like it.' },
      { label: 'ISO screw', group: 'Fastener', kind: 'Screw', icon: 'Pin', class: 'Geometry.Hardware.IsoScrew', tip: 'An ISO screw: click the rim of the hole it goes in, then the size and length.' },
      { label: 'Bolt', group: 'Fastener', kind: 'Bolt', icon: 'Pin', class: 'Geometry.Hardware.IsoHexBolt', tip: 'An ISO hex bolt: click the rim of the hole it goes in, then the size and length.' },
      { label: 'Nut', group: 'Fastener', kind: 'Nut', icon: 'Hexagon', class: 'Geometry.Hardware.IsoNut', tip: 'An ISO nut: click the rim it sits on, then the size.' },
      { label: 'Washer', group: 'Fastener', kind: 'Washer', icon: 'Circle', class: 'Geometry.Hardware.IsoWasher', tip: 'An ISO washer: click the rim of the hole it sits on, then the size.' },
      { label: 'Key', group: 'Machine part', kind: 'Parallel key with its slots', icon: 'Link', class: 'Geometry.Hardware.KeyJoint', tip: 'Click the shaft on the side of the key, then the hub. You get the key and the slots in both parts, sized by the shaft (DIN 6885).' },
      { label: 'Retaining ring', group: 'Machine part', kind: 'Retaining ring in its groove', icon: 'CircleDot', class: 'Geometry.Hardware.RingGroove', tip: 'Click a shaft or a bore. You get the groove and the ring for that diameter (DIN 471, DIN 472).' },
      { label: 'O-ring', group: 'Machine part', kind: 'O-ring in its groove', icon: 'Circle', class: 'Geometry.Hardware.ORingGroove', tip: 'Click a shaft, a bore or a flat face, then the ring size. The groove follows from the squeeze and the fill.' },
      { label: 'Spur gear', group: 'Machine part', kind: 'Spur gear', icon: 'Cog', class: 'Geometry.Hardware.SpurGear', tip: 'A gear with involute teeth by module and number of teeth. Click a shaft end for its axis.' },
      { label: 'Gear pair', group: 'Machine part', kind: 'Two gears that mesh', icon: 'Cog', class: 'Geometry.Hardware.GearPair', tip: 'Two spur gears at the right centre distance. Turn the first and the second follows.' },
      { label: 'Rack', group: 'Machine part', kind: 'Rack for a spur gear', icon: 'Cog', class: 'Geometry.Hardware.GearRack', tip: 'A straight rack that a spur gear of the same module runs on.' },
      { label: 'Bevel gears', group: 'Machine part', kind: 'Two bevel gears that mesh', icon: 'Cog', class: 'Geometry.Hardware.BevelGearPair', tip: 'Two gears for shafts that cross, 90 degrees or another angle. Turn the first and the second follows.' },
      { label: 'Worm gear', group: 'Machine part', kind: 'Worm and wheel', icon: 'Cog', class: 'Geometry.Hardware.WormGearPair', tip: 'A worm and the wheel it turns, at the right centre distance. One start and 30 teeth turn 30 to 1.' },
      { label: 'Compression spring', group: 'Machine part', kind: 'Compression spring', icon: 'Waves', class: 'Geometry.Hardware.CompressionSpring', tip: 'Click the two faces it stands between, then its wire, diameter, turns and free length. You get its rate and load.' },
      { label: 'Extension spring', group: 'Machine part', kind: 'Extension spring with hooks', icon: 'Waves', class: 'Geometry.Hardware.ExtensionSpring', tip: 'A spring with a hook at each end, by wire, diameter and turns. You get its rate and load.' },
      { label: 'Torsion spring', group: 'Machine part', kind: 'Torsion spring with two legs', icon: 'Waves', class: 'Geometry.Hardware.TorsionSpring', tip: 'A spring with two straight legs. Wind it up by an angle and you get its moment.' },
      { label: 'Disc spring', group: 'Machine part', kind: 'Disc springs (DIN 2093)', icon: 'Waves', class: 'Geometry.Hardware.DiscSpring', tip: 'A stack of disc springs by size. Press it and you get its force and height.' },
      { label: 'Pulley', group: 'Machine part', kind: 'Pulley for a belt', icon: 'CircleDot', class: 'Geometry.Hardware.Pulley', tip: 'A pulley for a V belt, a toothed belt or a flat belt. Click a shaft end for its axis.' },
      { label: 'Sprocket', group: 'Machine part', kind: 'Sprocket for a roller chain', icon: 'Cog', class: 'Geometry.Hardware.ChainSprocket', tip: 'A sprocket by chain number and teeth (ISO 606). Click a shaft end for its axis.' },
      { label: 'Belt or chain', group: 'Machine part', kind: 'Belt or chain round wheels', icon: 'RefreshCw', class: 'Geometry.Hardware.BeltDrive', tip: 'Click the round outside of each wheel. You get the belt, its length and the shaft distance for a standard one.' },
      { label: 'Disc cam', group: 'Machine part', kind: 'Cam from a lift table', icon: 'Egg', class: 'Geometry.Hardware.DiscCam', tip: 'Give angles and lifts, and the outline follows for a roller, a point or a flat follower.' },
      { label: 'Stepped shaft', group: 'Machine part', kind: 'Shaft from a list of steps', icon: 'Pin', class: 'Geometry.Hardware.SteppedShaft', tip: 'Give the diameter and length of each step. With a moment and a torque you get the stress.' },
      { label: 'Spline', group: 'Machine part', kind: 'Splines on a shaft and its hub', icon: 'Link', class: 'Geometry.Hardware.SplineJoint', tip: 'Click the shaft, then the hub on it. Both get the splines for that diameter (ISO 14).' },
      { label: 'Hole through parts', group: 'Cut in assembly', kind: 'One hole through several parts', icon: 'CircleDot', class: 'Geometry.Hardware.HoleThroughParts', tip: 'Click where the drill goes in, then the parts. Each gets its own hole: clearance, counterbore or tapped. The part files stay as they are.' },
      { label: 'Assembly cut', group: 'Cut in assembly', kind: 'A cut across several parts', icon: 'Scissors', class: 'Geometry.Assembly.AssemblyCut', tip: 'Cut a sketch through the parts you pick, where they stand in the assembly. The part files stay as they are.' },
      { label: 'From bodies', icon: 'Boxes', class: 'Geometry.Assembly.ComponentsFromBodies', tip: 'Every separate body of one part becomes a component of its own, named Component 1, 2 and so on.' },
      { label: 'Place parts', icon: 'MousePointer2', action: 'app:parts:place', tip: 'Tick the parts, then click where each one goes: a pin goes in the hole, a block sits on the face, and the mate is written. Esc stops.' },
      { label: 'New part here', icon: 'FilePlus', action: 'app:parts:new', tip: 'Name a part, then click the face it starts on. It gets a file of its own with a first sketch on that face, mated there.' },
      { label: 'Replace component', icon: 'Repeat', action: 'module:replaceClass', tip: 'Select a component in the Browser, then choose the part that takes its place. Its mates stay; for a mate that lost its face you click the new one.', use: 'Select a component in the Browser to put another part in its place, keeping its mates.' },   // Audit AS-016 (2026-12-08)
      { label: 'Change part size', icon: 'Scaling', action: 'module:edit', tip: 'Select a standard part or fastener in the Browser, then change its size or length here.', use: 'Select a standard part or fastener in the Browser to change its size or length.' },
      { label: 'Find mates', icon: 'ScanSearch', action: 'app:parts:mates', tip: 'Finds the mates that hold the parts where they stand, from shared axes and touching faces. You tick the ones to keep. No part moves.' },
      { label: 'Part links', icon: 'Link2', action: 'app:parts:links', tip: 'Every size or point of a part that reads another part: freeze it at its value now, let it follow again, or break it.' },
    ] },
    { label: 'Change', commands: [
      // Audit AS-001 (2026-12-08): the mates and joints were twelve buttons side by side (Mate, Mate many, Face mate, Constrain, Mate set and seven joints).
      // They are one Mate split button now: its caret lists every kind, and the panel's Kind row switches between them keeping the picks.
      // Two picked faces or edges on two parts also offer the likely mates straight away (Quick mates, quickMates.js in the 3D view's pick bar).
      { label: 'Mate', icon: 'Link', group: 'Mate', tab: 'Standard', kind: 'Mate: face, hole or edge', class: 'Geometry.Assembly.MateSolid', key: 'j', tip: 'Click a face, hole or edge on the part, then the one it goes onto on the other part: flat faces go against each other, holes and pins line up on one axis. It can still turn and slide on that axis; the joints below limit that.' },
      { label: 'Mate many', icon: 'Link2', group: 'Mate', tab: 'Standard', kind: 'Mate many: a group of parts', class: 'Geometry.Assembly.MateSolids', tip: 'Mate a group of parts as one: pick them, click a face or hole on one of them, then the one it goes onto. The group moves together.' },
      { label: 'Rigid', icon: 'Anchor', group: 'Mate', tab: 'Standard', kind: 'Rigid: fixed', class: 'Geometry.Joints.RigidJoint', tip: 'Fix a part onto another: click a face or hole on it, then the one it goes onto. Nothing moves after that (a fixed turn or gap may be set).' },
      { label: 'Revolute', icon: 'RotateCw', group: 'Mate', tab: 'Mechanical', kind: 'Revolute: hinge', class: 'Geometry.Joints.RevoluteJoint', tip: 'A hinge: click the hole or pin on the part, then the matching one on the other part. It turns about that axis between two stops.' },
      { label: 'Slider', icon: 'MoveHorizontal', group: 'Mate', tab: 'Mechanical', kind: 'Slider: slide on a line', class: 'Geometry.Joints.SliderJoint', tip: 'A slide: click a face or straight edge on the part, then the one it slides along. It moves along that line between two stops.' },
      { label: 'Cylindrical', icon: 'Cylinder', group: 'Mate', tab: 'Mechanical', kind: 'Cylindrical: turn and slide', class: 'Geometry.Joints.CylindricalJoint', tip: 'Turn and slide on one axis: click the round face on the part, then the shaft or hole it runs on. Each motion has its own stops.' },
      { label: 'Ball', icon: 'Globe', group: 'Mate', tab: 'Mechanical', kind: 'Ball: tilt and spin', class: 'Geometry.Joints.BallJoint', tip: 'A ball joint: click the ball (or a face) on the part, then the socket on the other part. It tilts in any direction within a cone and spins.' },
      { label: 'Planar', icon: 'Square', group: 'Mate', tab: 'Advanced', kind: 'Planar: slide over a face', class: 'Geometry.Joints.PlanarJoint', tip: 'Slide over a surface: click the flat face of the part, then the face it slides on. It moves over that plane and turns about its normal, within limits.' },
      { label: 'Pin-slot', icon: 'Waypoints', group: 'Mate', tab: 'Mechanical', kind: 'Pin-slot: pin in a slot', class: 'Geometry.Joints.PinSlotJoint', tip: 'A pin in a slot: click the pin on the part, then the hole or slot on the other part. It turns about the pin and slides along the slot.' },
      { label: 'Face mate', icon: 'Link', group: 'Mate', tab: 'Standard', kind: 'Face mate: against or flush', class: 'Geometry.Joints.MateFaces', tip: 'Put a flat face of one part against a flat face of another: click each face, near where they should touch. Mate (against) or align (flush), with a gap and a turn.' },
      { label: 'Constrain', icon: 'Tangent', group: 'Mate', tab: 'Standard', kind: 'Constrain: one relation', class: 'Geometry.Joints.Constrain', tip: 'One mate between a face or edge of each part: click both, choose the mate type (coincident, distance, angle, parallel, perpendicular, tangent, concentric). The part moves as little as it can.' },
      { label: 'Mate set', icon: 'Network', group: 'Mate', tab: 'Advanced', kind: 'Mate set: solved together', class: 'Geometry.Joints.MateSet', tip: 'Click a face on the part that moves, then the face it goes onto: every two clicks are one mate (coincident; change its type). All are solved together, so no mate undoes another.' },
      // Audit AS-009 round 3 (2026-12-09): the advanced mates are kinds of Constrain (its kind written in), the universal joint and path mate classes of their own
      { label: 'Symmetric', icon: 'Tangent', group: 'Mate', tab: 'Advanced', kind: 'Symmetric: mirror about a plane', class: 'Geometry.Joints.Constrain', bindings: { kind: '"symmetric"' }, tip: 'Click a face on the part, the face on the other part it mirrors, then the plane of symmetry (under More): the face of the part lands on the mirror image.' },
      { label: 'Width', icon: 'Tangent', group: 'Mate', tab: 'Advanced', kind: 'Width: tab centred in a slot', class: 'Geometry.Joints.Constrain', bindings: { kind: '"width"' }, tip: 'Centre a tab between two faces: click a face of the tab and a face of the slot, then (under More) the other face of the tab and the other face of the slot.' },
      { label: 'Profile centre', icon: 'Tangent', group: 'Mate', tab: 'Advanced', kind: 'Profile centre: face on face, middles together', class: 'Geometry.Joints.Constrain', bindings: { kind: '"profileCentre"' }, tip: 'Click a flat face on the part, then the one it sits on: face against face, with the middle of one on the middle of the other.' },
      { label: 'Limit distance', icon: 'Tangent', group: 'Mate', tab: 'Advanced', kind: 'Limit distance: a gap between two values', class: 'Geometry.Joints.Constrain', bindings: { kind: '"limitDistance"' }, tip: 'Click two flat faces: the part stays where it is while the gap is between the two distances, and goes to the nearer one when it is not.' },
      { label: 'Limit angle', icon: 'Tangent', group: 'Mate', tab: 'Advanced', kind: 'Limit angle: an angle between two values', class: 'Geometry.Joints.Constrain', bindings: { kind: '"limitAngle"' }, tip: 'Click a face or edge on each part: the part only turns, and only when the angle between them is outside the two angles.' },
      { label: 'Path', icon: 'Spline', group: 'Mate', tab: 'Advanced', kind: 'Path: a point along a chain of curves', class: 'Geometry.Joints.PathMate', tip: 'Run a point of the part along a path: click an edge of the path on the other part (a slot rim takes its whole smooth run), or pick curves; then where along it (0 to 1); align turns the part along the path.' },
      { label: 'Universal', icon: 'Move3d', group: 'Mate', tab: 'Mechanical', kind: 'Universal: two crossed hinges', class: 'Geometry.Joints.UniversalJoint', tip: 'A Cardan joint: click the centre on the part, then on the other part. It bends about two crossed axes and passes turning on, as a drive shaft joint.' },
      { label: 'General', icon: 'Move3d', group: 'Mate', tab: 'Mechanical', kind: 'General: choose what is free', class: 'Geometry.Joints.GeneralJoint', tip: 'Tick the ways the part is free: slide along X, Y, Z and turn about X, Y, Z. A ball that also slides is three turns and slide Z.', use: 'Use it when no other joint is free in the right ways: a ball that slides, a gimbal.' },
      { label: 'Weld parts', icon: 'Flame', class: 'Geometry.Joints.WeldJoint', tip: 'Weld two parts of an assembly: click one part, then the other, and set the leg size. The beads follow every edge where they touch and move with the parts. The parts keep their own files; an assembly welded into one piece is one item in the parts list above it.', use: 'Use it when the parts keep files of their own. For a bead inside one part, use Weld bead.' },
      { label: 'Couple joints', section: 'Couplings', group: 'Coupling', kind: 'Two joints, by clicks', icon: 'Link2', action: 'app:couple-joints', tip: 'Click the joint or part that drives, then the one that follows, and type the teeth, the ratio or the travel. The second moves with the first.', use: 'Use it to make one joint move with another: gears, a belt, two sliders, a rack or a screw.' },
      { label: 'Gear', section: 'Couplings', group: 'Coupling', icon: 'Cog', class: 'Geometry.Joints.GearCoupling', tip: 'A follower gear that turns by the driver\'s angle times the tooth ratio: external the other way, internal or belt the same way. Click the follower bore for its axis.' },
      { label: 'Rack and pinion', section: 'Couplings', group: 'Coupling', icon: 'Cog', class: 'Geometry.Joints.RackPinion', tip: 'A rack that slides by pitch radius times the pinion angle, or a pinion turned by the rack. Click the rack edge it slides along, or the pinion bore.' },
      { label: 'Screw', section: 'Couplings', group: 'Coupling', icon: 'RefreshCw', class: 'Geometry.Joints.ScrewJoint', tip: 'A joint that turns and advances one pitch per turn, right or left hand. Click the screw face or the nut bore for its axis.' },
      { label: 'Cam', section: 'Couplings', group: 'Coupling', icon: 'Egg', class: 'Geometry.Joints.CamFollower', tip: 'A follower that slides along its line to keep touching a cam turned by the cam angle. Click the cam bore for the axis it turns about.' },
      { label: 'Motion link', section: 'Couplings', group: 'Coupling', icon: 'Link2', class: 'Geometry.Joints.MotionLink', tip: 'Bind Driver angle (or length) to the joint that drives, then bind the follower joint to this link\'s angle or length; you get the follower moving by ratio times the driver, plus an offset. Length per radian ties a slide to a turn.' },
      { label: 'Ground', icon: 'ArrowDownToLine', action: 'module:ground', tip: 'Select a part in the Browser or the 3D view, then click: it stays where it is and mates move the other parts. Click again to free it. The first part of an assembly is grounded by itself.', use: 'Select the part that should stay still, then click. The same as Fix in place and Float in its menu.' },
      { label: 'Joint origin', icon: 'LocateFixed', class: 'Geometry.Joints.JointOrigin', tip: 'A named point and axis on a part that moves with it: joints snap to it.' },
      { label: 'Origin point', icon: 'Dot', class: 'Geometry.Joints.OriginPoint', tip: 'A joint origin read back where the joints put its part: the point to trace or to reach with.' },
      { label: 'As-built', icon: 'Link', class: 'Geometry.Joints.AsBuiltJoint', tip: 'A hinge or slider made where the part already sits, with stops. Click the pin, hole or edge it turns about or slides along.' },
      { label: 'At origins', icon: 'Crosshair', class: 'Geometry.Joints.OriginJoint', tip: 'Click the part and the parent, each carrying a joint origin (Add joint origin makes one and comes back). You get a rigid, revolute, slider or cylindrical joint between them.' },
      { label: 'Rigid / flexible', icon: 'Component', action: 'module:flexible', tip: 'Select an inserted sub-assembly in the Browser. Flexible: its joints get parameters here, so Positions, Drive and Drag move them. Click again to make it rigid: it builds at its own values.', use: 'Select an inserted sub-assembly in the Browser to move its joints from this assembly, or to make it one rigid piece again.' },   // Audit AS-014 (2026-12-08)
    ] },
    { label: 'Arrange', commands: [
      { label: 'Place', group: 'Place', kind: 'One part', icon: 'Anchor', class: 'Geometry.Operations.PlaceSolid', tip: 'Click the part, then a round face, hole rim or edge to turn it about and the angle; choose the way to shift it (X, Y, Z or an edge you click) and the distance, or drag the arrow in the 3D view.' },
      { label: 'Place many', group: 'Place', kind: 'Several parts', icon: 'Boxes', class: 'Geometry.Operations.PlaceSolids', tip: 'Pick the parts, then click a round face, hole rim or edge for the hinge and drag the ring round it (or type the angle); choose the way to shift them and the distance, or drag the arrow. They keep their places relative to each other.' },
      { label: 'Component pattern', icon: 'LayoutGrid', class: 'Geometry.Assembly.ComponentPattern', tip: 'Click a part, then how many and how far apart, an axis to go round, or a hole: every like hole gets one. The copies follow the first part.', use: 'Use it to repeat a part that is already in place: a row, a ring, or a bolt in every hole.' },   // Audit AS-015; one step that follows the part since 2026-12-13
      { label: 'Mirror component', icon: 'FlipHorizontal2', class: 'Geometry.Assembly.ComponentMirror', tip: 'Click a part or a sub-assembly, then the flat face or plane between it and its image. Choose the opposite hand or the same part. The image follows the first part.', use: 'Use it to put a part on the other side too, as its mirror image or as the same part.' },   // Audit AS-015 round 3; a step of its own since 2026-12-13
      { label: 'Explode', section: 'Explode', group: 'Explode', kind: 'One part', icon: 'Maximize', class: 'Geometry.Assembly.ExplodeSolid', tip: 'Click the part, then the point it moves away from, and type the factor (0.5 adds half its distance from that point, 1 doubles it); you get the part moved out in the model itself, so checks and exports see it there. For a picture only, use Exploded views.' },
      { label: 'Explode many', section: 'Explode', group: 'Explode', kind: 'Several parts', icon: 'Grid2x2', class: 'Geometry.Assembly.ExplodeSolids', tip: 'Explode a list of parts together in the model itself. For a picture only, use Exploded views. Drive the factor in Drive joints to open and close the view.' },
      { label: 'Capture position', group: 'Positions', icon: 'Save', action: 'parameters:positions', tip: 'Store the joint values as a named position, kept in the MT file.', use: 'Save the current joint values as a named position to return to that specific assembly configuration later.' },
      { label: 'Revert position', group: 'Positions', icon: 'Undo2', action: 'parameters:positions', tip: 'Set the joints back to a captured position (one undo step).', use: 'Use it to return joints to the last captured position, acting as a single undo step for assembly moves.' },
      { label: 'Auto explode', section: 'Explode', icon: 'Maximize', action: 'run:explode.auto:{"distance":50}', tip: 'A named exploded view from the mates: each part comes off along its mate, 50 mm, the part mated last first. The model does not change.' },   // Audit AS-022 round 3 (2026-12-09)
      { label: 'Explode trail', section: 'Explode', icon: 'Move3d', class: 'Geometry.Assembly.ExplodeTrail', tip: 'Click the exploded part. You get the line it travels, from where it is designed to where the exploded view shows it.' },
      { label: 'Exploded views', section: 'Explode', icon: 'List', action: 'manage:exploded', tip: 'Named views of the assembly taken apart, each with its own steps and trails. The model does not change.', use: 'Use it to show how an assembly goes together, or in what order it comes apart.' },
      { label: 'Group', icon: 'Package', class: 'Geometry.Assembly.SolidGroup', tip: 'Name a set of parts as one assembly; the name is listed in the bill of materials.' },
    ] },
    { label: 'Check', commands: [
      // Audit AS-021 (2026-12-08): interference now and across the joints' range are one Interference button (its kinds), not two tools in two workspaces
      { label: 'Interference', section: 'Motion', group: 'Interference', kind: 'This pose', icon: 'Scan', action: 'inspect:interference', tip: 'Find parts that overlap or sit closer than a clearance in the pose the model is in now.', use: 'Run it on an assembly to find parts that overlap in the pose it is in now.' },
      { label: 'Clashes across the range', section: 'Motion', group: 'Interference', kind: 'Across the range of every joint', icon: 'Crosshair', action: 'motion:clashes', tip: 'Rebuild the model with every joint at points across its range, looking closer where a clash starts, and list what runs into what.', use: 'Run it to find clashes anywhere in the ranges of the joints, not only in the pose the model is in.' },
      { label: 'Drive joints', section: 'Motion', icon: 'Play', action: 'parameters:drive', tip: 'Move a joint with a slider that stops at its limits; the model rebuilds when you let go.', use: 'Use it to move a single joint with a slider to check its limits before running a full motion study.' },
      { label: 'Check contact', section: 'Contact', group: 'Check contact', icon: 'Scan', action: 'parameters:contact', tip: 'Which parts touch or overlap in the pose the model is in now.', use: 'Use it to see which parts touch or overlap in the model\'s current pose.' },
      { label: 'Edit contact set', section: 'Contact', group: 'Check contact', icon: 'PenLine', action: 'parameters:contact', tip: 'Switch single contact sets on or off; double-click one in the Browser to change its parts or clearance.', use: 'Use it to turn a specific contact set on or off, or to change which parts it includes.' },
      { label: 'List contact sets', section: 'Contact', group: 'Check contact', icon: 'ListOrdered', action: 'parameters:contact', tip: 'The contact sets of the model, their parts and whether each is on.', use: 'View the list of contact sets, their parts, and whether each is on, before deciding which to edit or disable.' },
      { label: 'Motion study', section: 'Motion', icon: 'Clapperboard', action: 'parameters:study', tip: 'Drive a joint across its range: where it stops, and which parts touch or run into each other at each frame.', use: 'Use it to see where a joint stops and which parts collide at each frame, not just the final overlap.' },
      { label: 'Drag parts', section: 'Motion', icon: 'Hand', action: 'parameters:drag', tip: 'Drag a jointed part in the 3D view: a hinge turns, a slider slides, within the stops; letting go writes the joint value.', use: 'Use it to quickly position a jointed part by dragging in the view, writing the value when you let go.' },
      { label: 'Reach point', section: 'Motion', icon: 'Target', action: 'parameters:reach', tip: 'Drive the joints so a point output of the model reaches a target, within their stops, and write the values.', use: 'Use it to drive joints until a specific point output reaches a target location, writing the resulting values.' },
      { label: 'Motion trace', section: 'Motion', icon: 'Spline', action: 'parameters:trace', tip: 'The path a point output takes while a joint moves; keep it as a curve in the model.', use: 'Use it to capture the path a point output takes while a joint moves, keeping it as a curve in the model.' },
      { label: 'New contact set', section: 'Contact', icon: 'Combine', class: 'Geometry.Joints.ContactSet', tip: 'Click the parts that may not pass through each other (Ctrl+A in the Browser picks every part); you get a set that stops a joint where parts meet, as at a limit, while Check while moving is on.' },
      { label: 'Turn all contact sets on', section: 'Contact', group: 'Contact on or off', icon: 'Combine', action: 'run:contact.enable:{"all":true,"enabled":true}', tip: 'Switch on every contact set of the model: joints driven into an overlap stop there.', use: 'Use it to turn on every contact set so joints stop at overlaps; for a single set use Edit contact set.' },
      { label: 'Turn all contact sets off', section: 'Contact', group: 'Contact on or off', icon: 'Minus', action: 'run:contact.enable:{"all":true,"enabled":false}', tip: 'Switch off every contact set: parts move through each other again (the sets are kept).', use: 'Use it to let parts pass through each other again, keeping the existing contact sets for later.' },
    ] },
  ] },
  { id: 'insert', label: 'Insert', panels: [
    { label: 'Bring in', columns: 6, commands: [
      { label: 'Import a file', group: 'Import', icon: 'Upload', action: 'app:import', tip: 'Bring in any file from this computer as a new project: a STEP part or assembly (each part exact, joints kept), IGES, BREP, XBF, an STL, OBJ, glTF, PLY or 3MF mesh, or a point cloud. Pick it or drop it; the same as File > Import.', use: 'Use it to bring a CAD, mesh or point-cloud file from this computer into LOOM as a new project; to add a library file to this model as one feature, use the kinds under its arrow.' },
      { label: 'STEP as a feature', group: 'Import', kind: 'STEP as a feature', icon: 'FileInput', class: 'Geometry.Import.ImportStep', tip: 'Add a STEP file kept in the model library to this model as one feature: type its path (User Library/Parts/bracket.step), then check its unit. You get the part as a plain body, no feature history, ready for holes and fillets.' },
      { label: 'Insert mesh', group: 'Import', kind: 'Mesh', icon: 'Triangle', class: 'Geometry.Surfaces.InsertMesh', tip: 'Browse for an STL, OBJ or glTF file in the model library, then say its unit; you get the mesh shown as it is. Surface > Convert mesh makes it a solid.' },
      { label: 'Insert point cloud', group: 'Import', kind: 'Point cloud', icon: 'Scan', class: 'Geometry.Surfaces.InsertPointCloud', tip: 'Read a point cloud (x y z per line) from the model library and fit a surface through it.' },
      { label: 'Import IGES', group: 'Import', kind: 'IGES', icon: 'FileInput', class: 'Geometry.Import.ImportIges', tip: 'A solid from an IGES file in the model library; surface models are sewn closed.' },
      { label: 'Import BREP', group: 'Import', kind: 'BREP', icon: 'FileInput', class: 'Geometry.Import.ImportBrep', tip: 'Type the path of a .brep file kept in the model library, then check its unit. You get the solid in it as a plain body, ready for holes, fillets and cuts.' },
      { label: 'Import surfaces', group: 'Import', kind: 'Surfaces from a file', icon: 'FileInput', class: 'Geometry.Surfaces.ImportSurfaceFile', tip: 'The faces of an IGES, BREP or STEP file as a surface, for models that do not close.' },
      { label: 'Sheet from DXF', icon: 'FileInput', class: 'Geometry.SheetMetal.SheetFromDxf', tip: 'A sheet-metal base flange from a DXF outline.' },
      { label: 'Insert PCB', icon: 'Cpu', class: 'Geometry.Import.PcbFromGerber', tip: 'Browse for the board outline Gerber (Edge.Cuts, GKO or GM1: the one file needed), then if you have them the drill file and the placement CSV; you get the board with its holes and parts as boxes, to design its enclosure round.' },
      { label: 'Picture plane', icon: 'FileImage', class: 'Geometry.Decals.PicturePlane', tip: 'Choose a photo or drawing, the side it was taken from and its real width. It stands faded in the 3D view; add one each for front, side and top.', use: 'Model a product between pictures of more than one side.' },
      { label: 'Canvas', icon: 'FileImage', class: 'Geometry.Decals.FaceCanvas', tip: 'Lay a picture from the library on a face to model over, drawn faded. Inside a sketch, Sketch > Reference > Canvas puts it under the sketch.' },
      { label: 'Decal', icon: 'Stamp', class: 'Geometry.Decals.SurfaceDecal', tip: 'Print a logo, label or text on a face: pick a point on the face, then give text or an image from the library.' },
      { label: 'Update links', group: 'Links', icon: 'Link2', action: 'manage:links', tip: 'The files this model reads (STEP, DXF, Gerber): see which changed and rebuild from them.', use: 'Use it when the external files this model reads have changed and you need to rebuild the model from them.' },
      { label: 'Break link', group: 'Links', icon: 'Link', action: 'manage:links', tip: 'Make a linked file the model\'s own copy, so later changes to the original do not reach it.', use: 'Use it to stop a linked file from updating when the original changes, making it a permanent local copy.' },
    ] },
    { label: 'Change', commands: [   // the meshes a file brought in (or a solid made) are changed here
      { label: 'Mesh from solid', icon: 'Triangle', class: 'Geometry.Surfaces.MeshFromSolid', tip: 'Turn a solid into a closed mesh of triangles, to combine it with other meshes or make it light.' },
      { label: 'Combine meshes', icon: 'Combine', class: 'Geometry.Surfaces.MeshCombine', tip: 'Join, cut or intersect closed meshes: pick the target mesh, the tool meshes and how.' },
      { label: 'Reduce mesh', icon: 'Minus', class: 'Geometry.Surfaces.MeshReduce', tip: 'Make a heavy closed mesh lighter, staying within a tolerance of its shape.' },
      { label: 'Fill holes', icon: 'PaintBucket', class: 'Geometry.Surfaces.MeshFill', tip: 'Click a scan with holes. You get the holes closed by smooth patches, so the mesh is closed.' },
      { label: 'Line up mesh', icon: 'Move3d', class: 'Geometry.Surfaces.MeshAlign', tip: 'Click a scan that came in at an odd angle. You get it turned to lie along X, Y and Z, the longest way along X.' },
      { label: 'Smooth mesh', icon: 'Waves', class: 'Geometry.Surfaces.MeshSmooth', tip: 'Smooth a scanned or faceted mesh without shrinking it: choose passes and strength.' },
      { label: 'Remesh', icon: 'Grid3x3', class: 'Geometry.Surfaces.MeshRemesh', tip: 'Split long thin triangles of a closed mesh until no edge is longer than a length.' },
      { label: 'Plane cut mesh', icon: 'Scissors', class: 'Geometry.Surfaces.MeshPlaneCut', tip: 'Cut a closed mesh with a plane and keep one side, capped so it stays closed.' },
    ] },
    { label: 'Output', commands: [
      { label: 'Export', group: 'Export', icon: 'Download', action: 'app:export', tip: 'Download the model, or only the selected parts, as STEP, STL, IGES, glTF, VRML, BREP or XBF; STL in the unit you choose. The arrow beside it has the one-click STEP and STL downloads.' },
      { label: 'Export STEP', group: 'Export', icon: 'FileDown', action: 'export:step', tip: 'Download the model as a STEP file (exact geometry, with the assembly structure).', use: 'Choose it to share exact geometry and assembly structure with other CAD software, unlike STL which approximates curves with flat facets.' },
      { label: 'Export STL', group: 'Export', icon: 'Download', action: 'export:stl', tip: 'Download the model as an STL triangle mesh, for 3D printing or another program. Curves become small flat facets.', use: 'Use it to download a standard ASCII STL mesh for 3D printing or other programs.' },
      { label: 'STL binary', group: 'Export', icon: 'Download', action: 'export:stlbinary', tip: 'Download the model as a binary STL mesh (smaller than the plain ASCII STL).', use: 'Choose this when you need the smallest STL file size, unlike the default ASCII export.' },
      { label: 'STL fine', group: 'Export', icon: 'Download', action: 'export:stlfine', tip: 'Download the model as an STL mesh with finer triangles on curved faces (0.1 mm).', use: 'Choose this when you need an STL mesh with finer triangles on curved faces than the standard export.' },
      { label: 'STL per body', group: 'Export', icon: 'Download', action: 'export:stlbodies', tip: 'Download a zip of one binary STL per body, named after the body, for a slicer that wants one object per file.', use: 'Use it when your slicer requires one separate STL file per body, rather than a single combined mesh.' },
      { label: 'Drawing', icon: 'Printer', action: 'export:pdf', tip: 'Download an ISO drawing sheet as PDF: standard views, border and zones, title block and scale. For a full drawing with dimensions, use Documents > Drawing.', use: 'Download a standard ISO drawing sheet as PDF with views and title block, for dimensions use Documents > Drawing.' },
      { label: 'Bill of materials', group: 'Bill of materials', icon: 'FileSpreadsheet', action: 'export:bom', tip: 'Download parts, sizes, volumes and masses as CSV.', use: 'Use it to download parts, sizes, volumes, and masses as CSV; for JSON output with totals, use BOM as JSON.' },
      { label: 'BOM as JSON', group: 'Bill of materials', icon: 'FileSpreadsheet', action: 'export:bomjson', tip: 'Download the bill of materials as JSON: one object per part group, numbers as numbers, and the totals.', use: 'Use it when you need the bill of materials as structured JSON data for software integration, rather than a CSV table.' },
      { label: 'Divide faces', group: 'Prepare for export', icon: 'Scissors', class: 'Geometry.Operations.DivideFaces', tip: 'Split closed faces at their seams and spline faces at kinks, for older CAD programs and meshers.' },
      { label: 'Restrict geometry', group: 'Prepare for export', icon: 'Settings2', class: 'Geometry.Operations.RestrictGeometry', tip: 'Convert to B-splines, limit degree and spans, or turn cylinders into revolutions for an exchange partner.' },
      { label: 'Send to slicer', icon: 'Send', action: 'make:slicer', tip: 'Open the model as 3MF in the slicer on this machine (PrusaSlicer, OrcaSlicer, Bambu Studio).', use: 'Use it to open the current model as a 3MF file in a slicer like PrusaSlicer or OrcaSlicer.' },
    ] },
  ] },
  { id: 'drawing_check', label: 'Drawing check', panels: [
    { label: 'Check', commands: [
      { label: 'Check again', icon: 'RefreshCw', action: 'drawing:render', tip: 'Draw the sheet again and run the redraw test: can the part be made from this drawing alone?', use: 'Run it to verify the drawing sheet contains all data needed to manufacture the part.' },
      { label: 'Fit sheet', icon: 'Maximize', action: 'drawing:fit', tip: 'Zoom so the whole drawing sheet fits the view.', use: 'Use it to zoom the view so the entire drawing sheet is visible, before running geometry checks or redraw tests.' },
    ] },
    { label: 'Sign off', commands: [
      { label: 'Mark checked', icon: 'Check', action: 'drawing:checked', tip: 'Record you as the checker and set the status to in review.', use: 'Use it to record your name as the checker and set the drawing status to in review, before releasing the revision.' },
      { label: 'Release', icon: 'Stamp', action: 'drawing:release', tip: 'Release this revision. Refused while the redraw test finds anything missing, hidden or unchecked.', use: 'Use it to finalize a drawing revision after the redraw test passes, moving it past the in-review status.' },
      { label: 'Open in Documents', icon: 'PencilLine', action: 'drawing:edit', tip: 'Drawings are changed in Documents > Drawing; Review only checks and signs them off.', use: 'Use it to switch from checking a drawing to editing it in Documents when you need to make changes.' },
    ] },
  ] },
  // The Analysis workspace (2026-12-23, the user's choice): the model measured and checked as it is drawn, with no loads and no time; Simulation has those.
  // Its three tabs were Review > Inspect. The first keeps the id `inspect`, which saved settings and the shared buttons of Design name.
  { id: 'inspect', label: 'Measure', panels: [
    { label: 'Measure', commands: [
      { label: 'Measure', icon: 'Ruler', action: 'inspect:measure', tip: 'Pick one or two things (vertex, edge, face, body): distance, angle, radius, length and area, from the exact shape.', use: 'Pick it to get exact distance, angle, radius, length, or area between specific geometry elements.' },
      { label: 'Section X', group: 'Section', icon: 'SquareSplitHorizontal', action: 'view:section:x', tip: 'Cut the model across the X axis to see inside it. Display only; the model does not change.', use: 'Use it to view the model\'s interior with a cut perpendicular to the X axis; for a cut at any other angle use Section on plane.' },
      { label: 'Section Y', group: 'Section', icon: 'SquareSplitHorizontal', action: 'view:section:y', tip: 'Cut the model across the Y axis to see inside it.', use: 'Use it to view the model\'s interior with a cut perpendicular to the Y axis.' },
      { label: 'Section Z', group: 'Section', icon: 'SquareSplitVertical', action: 'view:section:z', tip: 'Cut the model across the Z axis to see inside it.', use: 'Use it to view the model\'s interior with a cut perpendicular to the Z axis; for a cut at an arbitrary angle use Section on plane.' },
      { label: 'Section on plane', group: 'Section', icon: 'SquareDashed', action: 'inspect:section', tip: 'Cut the model on any plane (a point and a direction): the exact outline, the cut area and its length.', use: 'Use it to cut the model on any plane defined by a point and direction, unlike Section X, Y, or Z which only cut along axes.' },
      { label: 'Clear section', icon: 'X', action: 'view:section:off', tip: 'Remove the section cut and show the whole model again.', use: 'Select it to remove an active section cut and display the entire model again.' },
      { label: 'Properties', group: 'Mass properties', icon: 'Weight', action: 'inspect:properties', tip: 'Volume, mass, centre of volume and size of the model.', use: 'Use it to check the total volume, mass, and size of the entire model, not per-body inertia or specific distances.' },
      { label: 'Mass properties', group: 'Mass properties', icon: 'Scale', action: 'inspect:mass', tip: 'Per body and for the assembly: mass, centre of mass, inertia, principal moments and axes, radii of gyration.', use: 'Use it to list mass, inertia, and gyration data for a body or assembly, rather than just visualising the centre point.' },
      { label: 'Stability', icon: 'Anchor', action: 'inspect:stability', tip: 'Check whether the model still stands in this pose: where its centre of mass falls against its footprint.', use: 'Check if the model stands upright in its current pose by comparing its centre of mass to its footprint.' },
    ] },
    { label: 'Display', commands: [
      { label: 'Colour by value', icon: 'ChartColumn', action: 'inspect:by-value', tip: 'Colour every part by its mass, material, density, volume, area or size.', use: 'Use it to see where the mass sits, or which parts have no material yet.' },
      { label: 'Component colours', icon: 'Palette', action: 'inspect:components', tip: 'One colour per component, to tell the parts of an assembly apart.', use: 'Use it to assign one colour per component so you can visually distinguish the parts of an assembly.' },
    ] },
  ] },
  { id: 'an_check', label: 'Check', panels: [
    { label: 'Parts', commands: [
      { label: 'Interference', icon: 'Scan', action: 'inspect:interference', tip: 'One panel for parts that overlap, touch or sit closer than a clearance, between all parts or set A and set B; see each one and accept the ones that are meant to be there.', use: 'Use it to go through overlapping parts one by one; accepted ones (a press fit, a thread) are kept with the project.' },
      { label: 'Hole alignment', icon: 'CircleDot', action: 'inspect:hole-alignment', tip: 'Holes of neighbouring parts that should line up and do not: how far off, and the move that mends it.', use: 'Use it before bolting parts together, to find holes that are out of line. Imported parts count too.' },
      { label: 'Compare bodies', icon: 'Combine', action: 'inspect:compare', tip: 'What one body or version has that the other has not: added and removed material, coloured, with volumes.', use: 'Use it to see added and removed material between two versions, with volumes and colours.' },
    ] },
    { label: 'Manufacture', commands: [
      { label: 'Thickness', icon: 'Layers', action: 'inspect:thickness', tip: 'Colour the part by its wall thickness, with the thinnest wall marked.', use: 'Use it to see wall thickness across a part and identify the thinnest wall.' },
      { label: 'Draft analysis', icon: 'Triangle', action: 'inspect:draft', tip: 'Colour the part by its draft against a pull direction: positive, negative, too little, none.', use: 'Use it to check if a part can be pulled from a mold, colouring faces by their draft angle.' },
      { label: '3D print check', icon: 'Printer', action: 'inspect:print-check', tip: 'What needs support, what lies on the bed, which walls are too thin, and a better way up.', use: 'Use it before printing a part, to choose which side goes up.' },
      { label: 'Sheet check', icon: 'ShieldCheck', action: 'inspect:sheet-check', tip: 'Sheet-metal parts against their sheet rule: failing bends drawn as red lines, holes too near a bend or too small as markers.' },   // audit SM-015
      { label: 'Accessibility', icon: 'Flashlight', action: 'inspect:accessibility', tip: 'Can a tool coming from these directions reach each face? Reached, blocked or facing away.', use: 'Check if a tool can reach each face from specific directions to spot blocked or facing-away areas.' },
    ] },
    { label: 'Tolerances', commands: [
      { label: 'Tolerance stack-up', icon: 'ListOrdered', action: 'inspect:stack', tip: 'How the tolerances of a chain of dimensions add up to a gap or a fit: the worst case and the likely range.', use: 'Use it to see whether parts still fit when every dimension is at its limit, and which dimension matters most.' },
      { label: 'Tolerance status', icon: 'Palette', action: 'inspect:tolerance-status', tip: 'Colour each face by its tolerances: fully, partly, or the general tolerance only.', use: 'Use it to see which faces still have no tolerance of their own before the part goes to the shop.' },
    ] },
    { label: 'Shape', commands: [
      { label: 'Geometry check', icon: 'ShieldCheck', action: 'inspect:geometry', tip: 'Valid shape, closed skin, small and strip faces, tolerances, self-intersection and what each body is made of.', use: 'Run it to verify a single body\'s validity, closed skin, and self-intersections before exporting.' },
      { label: 'Symmetry', icon: 'FlipHorizontal2', action: 'inspect:symmetry', tip: 'The planes the model is symmetric in, and where it nearly is but is not.', use: 'Use it to find the part or hole that is not the same on both sides.' },
      { label: 'Self-intersection', icon: 'Bug', action: 'inspect:self-intersection', tip: 'Find faces of a body that cross each other: a broken solid that will not export or print properly.', use: 'Use it to find faces of a single body that cross each other, unlike Interference which finds overlapping parts.' },
      { label: 'Repair report', icon: 'Hammer', action: 'inspect:repair', tip: 'What repair would change: validity, tolerances, small faces and small solids, and the module that fixes it.', use: 'Use it after a geometry check to see which specific repair fixes validity, tolerances, or small faces.' },
    ] },
  ] },
  { id: 'an_surface', label: 'Surface', panels: [
    { label: 'Reflection', commands: [
      { label: 'Zebra', icon: 'SeparatorVertical', action: 'inspect:zebra', tip: 'Zebra stripes on the exact normals: a kink in the stripes is a kink in the surface.', use: 'Use it to spot kinks in surface normals; for curvature values use Curvature map, for edge continuity use Continuity.' },
      { label: 'Environment map', icon: 'Globe', action: 'inspect:environment', tip: 'A mirror finish that reflects a room: uneven reflections show uneven surfaces.', use: 'Use it to check if a mirror finish reflects evenly, revealing uneven surfaces that other maps might miss.' },
    ] },
    { label: 'Curvature', commands: [
      { label: 'Curvature map', icon: 'Activity', action: 'inspect:curvature', tip: 'Colour the surface by its Gaussian, mean, largest or smallest curvature.', use: 'Use it to see where a surface is flat or curved, unlike Zebra which shows kinks in the normals.' },
      { label: 'Curvature comb', icon: 'Spline', action: 'inspect:comb', tip: 'Combs on the curved edges: tooth length is the curvature there.', use: 'Use it to see how curvature changes along a specific edge, unlike Curvature map which colours the whole surface.' },
      { label: 'Minimum radius', icon: 'Radius', action: 'inspect:min-radius', tip: 'The tightest radius of curvature on the part and where it is; places under a limit (a bend radius, a cutter) in red.', use: 'Check if the tightest bend radius meets a manufacturing limit, highlighting areas that are too sharp in red.' },
    ] },
    { label: 'Structure', commands: [
      { label: 'Continuity', icon: 'Tangent', action: 'inspect:continuity', tip: 'How faces meet along each edge: G0 at an angle, G1 tangent, G2 curvature continuous.', use: 'Check how faces meet along an edge to see if they are G0, G1, or G2 continuous.' },
      { label: 'Control points', icon: 'Grid3x3', action: 'inspect:control-points', tip: 'The control points of each free-form face drawn on the part as a net, with its degree, how many points and spans. Click faces to see only theirs.', use: 'Use it to see how a surface is built: few points and a low degree make a smooth, fair surface.' },
      { label: 'Isocurves', icon: 'Grid3x3', action: 'inspect:isocurves', tip: 'Draw each face\'s own u and v grid lines: shows how a surface is built and where it bunches or twists.', use: 'Use it to see how a surface is built and where it bunches or twists, unlike Zebra which shows normal kinks.' },
    ] },
  ] },
  // Review > Model check: the checks a model is signed off with, beside Drawing check.
  { id: 'model_check', label: 'Model check', panels: [
    { label: 'Check', commands: [
      { label: 'Review checklist', caption: 'Checklist', icon: 'ListChecks', action: 'inspect:checklist', tip: 'Run the checks that apply to this model in one go, each with pass, warn or fail against the project\'s check profile; save a dated report and pin notes to the model.', use: 'Use it before a design review or a release to see in one list whether the model is ready, rather than running each check by hand.' },
      { label: 'Build quality', icon: 'HeartPulse', action: 'inspect:quality', tip: 'How well the model is built: every size is changed a little on a copy, and the steps are read for left-overs, typed numbers and blocks. A score and the worst first.', use: 'Use it before you hand a model over or build on it, to find what breaks or stays behind when a size changes.' },
      { label: 'Watched values', icon: 'Gauge', action: 'inspect:watched', tip: 'Keep an eye on a mass, a gap or a wall: it is measured after every change and you are told when it leaves its range.', use: 'Use it for limits you must not cross while you model, such as the mass or the gap between two parts.' },
    ] },
  ] },
  { id: 'manage', label: 'Manage', panels: [
    { label: 'Parameters', commands: [
      { label: 'Parameters', icon: 'FunctionSquare', action: 'parameters', tip: 'The values that drive the model (lengths, angles, counts): change one and every feature that uses it follows. Also sweeps, configurations and the parameter graph.' },
      { label: 'Parameter graph', icon: 'Network', action: 'parameters:graph', tip: 'Which parameter drives which other parameters and modules.', use: 'Use it to see which parameters drive other parameters and modules, rather than editing the values themselves.' },
    ] },
    { label: 'Materials', commands: [
      { label: 'Material', icon: 'Palette', action: 'manage:material', tip: 'Give a part a physical material: its density, strength and colour.', use: 'Assign physical properties like density and strength to a part for mass or stress calculations, not just visual colour.' },
      { label: 'Appearance', icon: 'PaintBucket', action: 'manage:appearance', tip: 'A colour for a part, or for one face: right-click the face in the 3D view.', use: 'Use it to change the colour of a part or a single face without altering its physical material or mass.' },
      { label: 'Body appearance', icon: 'PaintBucket', class: 'Geometry.Operations.BodyAppearance', tip: 'A colour and an opacity on a whole part or component; its material and mass stay.' },
      { label: 'Validate data', icon: 'ShieldCheck', action: 'manage:validate-materials', tip: 'Check one material or the library for physical sense (density, stiffness for its weight, yield under ultimate) as CSV.', use: 'Run it to check if a material\'s density, stiffness, and yield values are physically consistent before using them.' },
      { label: 'Sustainable', icon: 'Leaf', action: 'materials:sustainable', tip: 'Recycled, bio-based and renewable materials, with their embodied energy and CO2 beside the virgin equivalents.', use: 'Select it to assign recycled or bio-based materials to a part, seeing their embodied energy and CO2 compared to virgin equivalents.' },
      { label: 'Import EduPack table', icon: 'FileInput', action: 'materials:import', tip: 'Choose a CSV or text table exported from Granta EduPack (Tools, Export). It stays on this computer and only adds materials.', use: 'Use it to add materials from a CSV or text table exported from Granta EduPack to this computer.' },
      { label: 'Remove imports', icon: 'RotateCcw', action: 'materials:clear', tip: 'Delete every imported EduPack material from this machine. The built-in materials stay.', use: 'Use it to delete every imported EduPack material from this machine, leaving built-in materials intact.' },
      { label: 'Export library', icon: 'Upload', action: 'manage:export-library', tip: 'The User Library and your custom materials as ZIP or JSON, to share or back up.', use: 'Use it to save your custom materials and the User Library as a ZIP or JSON file for sharing or backup.' },
      { label: 'Pack and go', icon: 'Package', action: 'manage:pack', tip: 'One zip with every file this model reads, and the list of them.', use: 'Use it to send a model to someone else, or to keep it apart with everything it needs.' },
      { label: 'Library', icon: 'Database', action: 'materials:browse', tip: 'Browse the materials library, including recycled and bio-based options, and import an EduPack table.' },
      { label: 'Property', icon: 'Info', class: 'Geometry.Operations.SetProperty', tip: 'A named text property on a part: part number, stock, finish. Listed in the bill of materials.' },
    ] },
    { label: 'Tolerances', commands: [
      { label: 'Surface finish', icon: 'Check', class: 'Geometry.Operations.SurfaceFinish', tip: 'Say how smooth a face must be, such as Ra 0.8 on a bearing seat. Click the face.' },
      { label: 'Datum', icon: 'Crosshair', class: 'Geometry.Operations.DatumFeature', tip: 'Name a face A, B or C: the faces the part is located from.' },
      { label: 'Geometric tolerance', icon: 'Frame', class: 'Geometry.Operations.GeometricTolerance', tip: 'How flat, round, square or well placed a face or a hole must be, measured from the datums.' },
    ] },
    { label: 'Rules', commands: [
      { label: 'Sheet metal rules', icon: 'Settings2', action: 'rules:sheet', tip: 'See, change and add the sheet rules Base flange offers.', use: 'Use it to set the base flange limits that sheet metal features follow, unlike Plastic rules which govern moulded parts.' },
      { label: 'Plastic rules', icon: 'Settings2', action: 'rules:plastic', tip: 'See, change and add the plastic rules Mould check judges by.', use: 'Use it to define the wall, draft, and rib limits that Mould check uses to judge parts.' },
      { label: 'Assign plastic rule', icon: 'Settings2', class: 'Geometry.Operations.AssignPlasticRule', tip: 'Click the moulded part, then choose its plastic rule (wall range, least draft, rib limits). Mould check then judges the part by that rule; the shape does not change.' },
    ] },
    { label: 'Links', commands: [
      { label: 'Update links', group: 'Links', icon: 'Link2', action: 'manage:links', tip: 'The files this model reads (STEP, DXF, Gerber): see which changed and rebuild from them.' },
      { label: 'Break link', group: 'Links', icon: 'Link', action: 'manage:links', tip: 'Make a linked file the model\'s own copy, so later changes to the original do not reach it.' },
      { label: 'Used in', icon: 'List', action: 'manage:used-in', tip: 'The assemblies, drawings and documents that use this file.', use: 'Use it before you change a part that several assemblies share.' },
      { label: 'Open parts', icon: 'Boxes', action: 'manage:open-parts', tip: 'Choose which parts of this assembly are built and shown. Checks and exports use them all.', use: 'Use it to work quickly on one corner of a large assembly.' },
      { label: 'Copy design', icon: 'Copy', action: 'manage:copy-design', tip: 'A new assembly where the parts you tick become new files. The others stay shared.', use: 'Use it to start a new version of an assembly without changing the parts of the first one.' },
      { label: 'Insert PCB', icon: 'Cpu', class: 'Geometry.Import.PcbFromGerber', tip: 'Browse for the board outline Gerber (Edge.Cuts, GKO or GM1: the one file needed), then if you have them the drill file and the placement CSV; you get the board with its holes and parts as boxes, to design its enclosure round.' },
      { label: 'PCB layer sketch', icon: 'PenLine', action: 'manage:pcb-sketch', tip: 'Create an editable sketch from a copper, silkscreen or solder mask layer.', use: 'Use it to create an editable sketch from a copper, silkscreen, or solder mask layer.' },
      { label: 'Glue parts', icon: 'Combine', class: 'Geometry.Assembly.GlueParts', tip: 'Click the part to keep, then the parts that sit face to face on it. You get them joined on the faces they share: quicker and steadier than a union. Parts that overlap need Union.' },
    ] },
    { label: 'Design', commands: [
      { label: 'Checkpoint', icon: 'Save', action: 'manage:checkpoint', tip: 'Save the whole project as a version you can go back to.', use: 'Save the current project state to create a version you can return to later.' },
      { label: 'Restore checkpoint', icon: 'History', action: 'manage:restore', tip: 'Open this model as it was at a checkpoint, as an unsaved draft.', use: 'Use it to open a previous checkpoint as an unsaved draft, for example to inspect changes before saving.' },
      { label: 'Design units', icon: 'Ruler', action: 'browser:doc', tip: 'Length and angle units and the number of decimals of this design (Document Settings in the Browser).', use: 'Set the length and angle units and decimal precision for the current design, not the whole application.' },
      { label: 'Compute all', icon: 'RefreshCw', action: 'file:reload', tip: 'Read the MT file again and rebuild every feature (Ctrl+Q).', use: 'Use it to rebuild every feature from the file after you suspect the model state is out of sync.' },
      { label: 'Delete', icon: 'X', action: 'module:delete', tip: 'Delete the feature selected in the Browser (Del).', use: 'Select a feature in the Browser and press Del to remove it from the design history.' },
      { label: 'Preferences', icon: 'Cog', action: 'preferences', tip: 'Settings for the whole app: units, view and mouse, toolbar and panels, sketching, assistant models, and more (Ctrl+,).', use: 'Change global app settings like units, view, mouse, or panels, not the specific design units of the current file.' },
      { label: 'Shortcuts', icon: 'Keyboard', action: 'shortcuts', tip: 'Every keyboard shortcut, searchable, and where to change them.', use: 'Look it up when you need to find or change a keyboard shortcut, rather than adjusting app-wide settings in Preferences.' },
    ] },
    { label: 'History', commands: [
      { label: 'Play history', icon: 'Play', action: 'inspect:history-play', tip: 'Replay the build step by step in the 3D view.', use: 'Use it to watch the model build step by step in the 3D view to understand the creation order.' },
      { label: 'Feature dependents', icon: 'Network', action: 'inspect:dependents', tip: 'What uses a feature and what changes with it, highlighted in the view.', use: 'Use it to see which features depend on a specific one and how they change, rather than reading the full code.' },
      { label: 'Inspect design', icon: 'ScrollText', action: 'inspect:design', tip: 'The features, their classes and how they depend on each other, with the compact reading of the code.', use: 'Use it to read the feature tree, classes, and dependencies as compact code, rather than replaying steps in the 3D view.' },
    ] },
  ] },
  // Review > What if (the Explore workspace until 2026-12-18; the user moved it here): try values without changing the model. Interference
  // and Properties are in Analysis, the parameter values on Manage; Configure, the table and the rules moved here; Motion and Flight are Simulation's.
  { id: 'whatif', label: 'What if', panels: [
    { label: 'Parameters', commands: [
      { label: 'Gallery', icon: 'LayoutGrid', action: 'explore:gallery', tip: 'The variants of the model side by side as pictures with their volume, mass and size: several values of one parameter, or every saved configuration. Pick two to compare them in 3D, one over the other.', use: 'Use it to see variants of the model next to each other and compare two in 3D before choosing one.' },
      { label: 'Sweep', icon: 'Waves', action: 'parameters:sweep', tip: 'Rebuild the model across a parameter range, or two on a grid: a chart of how its mass, volume, size or any measure follows, and which values fail.', use: 'Run it to rebuild the model across a parameter range and report what fails.' },
      { label: 'Configure', icon: 'SlidersHorizontal', action: 'parameters:configurations', tip: 'Save and apply named sets of parameter values, and build two or more side by side to compare their volume, mass, size and any measure.', use: 'Use it to save named sets of parameter values and compare them side by side; for a single range check use Sweep.' },
      { label: 'Configuration table', caption: 'Config table', group: 'Configuration table', icon: 'TableProperties', action: 'parameters:table', tip: 'Every configuration as a row and every parameter as a column; preview or apply a row.' },
      { label: 'Drive joints', icon: 'Play', action: 'parameters:drive', tip: 'Move a joint with a slider; the model rebuilds when you let go. The window steps aside so the 3D view shows.' },
      { label: 'Configuration rules', icon: 'ShieldCheck', action: 'parameters:rules', tip: 'Rules every configuration must keep, such as length >= 2 * width; a configuration that breaks one is not applied.', use: 'Set rules every configuration must keep, such as length >= 2 * width, so invalid sets are not applied.' },
    ] },
  ] },
  { id: 'view', label: 'View', panels: [
    { label: 'Views', columns: 6, commands: [
      { label: 'Fit', icon: 'Maximize', action: 'fit', tip: 'Zoom and pan so the whole model fills the view (F6).', use: 'Use it when the model is off-screen or too small to see, to quickly centre and scale the entire view.' },
      { label: 'Isometric', icon: 'Cuboid', action: 'view:iso', tip: 'The standard three-quarter view, with X, Y and Z equally foreshortened: the usual way to see a whole part.', use: 'Choose it to see the whole part in a standard three-quarter view, unlike Front or Top which show only one face.' },
      { label: 'Normal To', icon: 'Target', action: 'view:normal-to', tip: 'Look straight at the flat face picked, or the sketch or plane selected in the Browser (Ctrl+8). Press again to look from the other side.', use: 'Use it to see a face or a sketch plane square on, for example before sketching on it or to check its outline.' },
      { label: 'Front', icon: 'Square', action: 'view:front', tip: 'Look at the model from the front (along +Y, XZ plane facing you).', use: 'Use it to view the model from the front, facing the XZ plane along the +Y direction.' },
      { label: 'Top', icon: 'Square', action: 'view:top', tip: 'Look straight down on the model (XY plane facing you).', use: 'Use it to view the model from directly above, showing the XY plane facing you.' },
      { label: 'Right', icon: 'Square', action: 'view:right', tip: 'Look at the model from the right side (along -X, YZ plane facing you).', use: 'Use it to view the model from the right side, looking along the negative X axis.' },
      { label: 'Back', icon: 'Square', action: 'view:back', tip: 'Look at the model from the back (along -Y).', use: 'Use it to view the model from the back, along the negative Y axis.' },
      { label: 'Left', icon: 'Square', action: 'view:left', tip: 'Look at the model from the left side (along +X).', use: 'Use it to view the model from the left side, looking along the +X axis.' },
      { label: 'Bottom', icon: 'Square', action: 'view:bottom', tip: 'Look straight up at the underside of the model.', use: 'Use it to view the underside of the model directly, for the top surface use Top.' },
      { label: 'Save view', icon: 'Camera', action: 'view:save', tip: 'Save the current camera under a name; it appears in the Browser and the Views menu.', use: 'Save the current camera angle under a name to return to it later, rather than just fitting or rotating the view.' },
      { label: 'Named views', icon: 'List', action: 'app:palette:Go to view', tip: 'Go to a saved view: the list of named views (rename or delete them in the Browser under Named Views).', use: 'Use it to jump to a previously saved camera position, rather than setting a new one with Save view.' },
    ] },
    { label: 'Style', commands: [
      { label: 'Shaded and edges', icon: 'Box', action: 'style:shaded-edges', tip: 'Solid colours with the edges drawn: the default look, good for most work.', use: 'Use it for the default view to see solid colours with visible edges, choosing Hidden edges to see inside.' },
      { label: 'Shaded', icon: 'Cuboid', action: 'style:shaded', tip: 'Solid colours without edges: closest to how the part will look.', use: 'Choose it to see the part\'s final appearance with solid colours and no edge lines, unlike the default Shaded and edges.' },
      { label: 'Wireframe', icon: 'Frame', action: 'style:wireframe', tip: 'Edges only, see-through: find hidden features and check what is behind a face.', use: 'Use it to see through faces and find hidden features, unlike Hidden edges which keeps the solid shape visible.' },
      { label: 'Hidden edges', icon: 'HiddenEdgesIcon', action: 'style:shaded-hidden', tip: 'Solid colours, with the edges behind faces drawn faint: see the inside layout while keeping the shape.', use: 'Use it to see the inside layout of a solid while keeping the outer shape, unlike Wireframe which shows only edges.' },
      { label: 'Hidden line', icon: 'SquareDashed', action: 'style:hidden-line', tip: 'White faces with black visible edges, like a drawing: good for screenshots and checking outlines.', use: 'Choose it for screenshots or checking outlines when you want white faces with black visible edges, like a drawing.' },
      { label: 'Zebra look', icon: 'SeparatorVertical', action: 'style:zebra', tip: 'A look only, not an analysis: zebra stripes drawn on the model itself: they follow every change as you shape it. A kink in the stripes is a kink in the surface. The stripes are as smooth as the display mesh: set Display quality to Fine, or use Analysis > Surface > Zebra for the exact surface.', use: 'Use it while you shape a smooth form, to see each change in the reflections at once.' },
    ] },
    { label: 'Display', commands: [
      { label: 'Grid', icon: 'Grid3x3', action: 'setting:graphics.grid', tip: 'Show or hide the floor grid; its cell size follows the zoom and is shown in the corner.', use: 'Use it to show or hide the floor grid, which helps gauge distances and alignment while viewing the model.' },
      { label: 'Ground shadow', icon: 'Sun', action: 'setting:graphics.groundShadow', tip: 'Show or hide the soft shadow under the model, which helps read how high things sit.', use: 'Use it to see the soft shadow under the model, which helps read how high things sit.' },
      { label: 'Model sizes', icon: 'Ruler', action: 'dimensions', tip: 'Sizes on the model: the selected feature, all, or none. Each click goes to the next.', use: 'Use it to read and change the sizes of a model on the model itself.' },
      { label: 'Projection', icon: 'Box', action: 'projection', tip: 'Switch between perspective and orthographic.', use: 'Use it to switch the view between perspective and orthographic modes.' },
      { label: 'Theme', icon: 'SunMoon', action: 'theme', tip: 'Switch the look of the app between system, light and dark.', use: 'Use it to change the app interface colours to system, light, or dark mode.' },
      { label: 'Render', icon: 'Aperture', action: 'view:studio-render', tip: 'Render the model with the light chosen under Light: photo-real, X-ray, Highlight or Flat, on a transparent background if you like. Save a PNG, JPEG or OpenEXR, or keep it as a shot (Documents > Presentations).', use: 'Use it to make a picture of the model for a slide, a poster or a report.' },
      { label: 'Occlusion', icon: 'Contrast', action: 'setting:graphics.ao', tip: 'Soft contact shadows where parts meet, so the model reads as solid. It costs speed on heavy models.', use: 'Use it to add soft contact shadows where parts meet; for the shadow under the model use Ground shadow.' },
      { label: 'Helper', /* audit REV-016: about the window, not navigation */ icon: 'Sparkles', action: 'setting:assistant.helpBot', tip: 'Show or hide the helper bot in the corner (Oscar, or whoever you chose). Also in Settings > Help and feedback.', use: 'Use it to show or hide the helper bot in the corner, or to access help and feedback settings.' },
      { label: 'Ribbon tabs only', icon: 'ArrowUp', action: 'ribbon:tabs-only', tip: 'Fold the ribbon to its tabs; click a tab to open it again.', use: 'Use it to hide the ribbon panels and keep only the tabs visible to maximise your 3D view space.' },
    ] },
    // Light (2026-12-19): the Lighting workspace's one tab, folded into View. It sets the light of the 3D view and of Render (`light:<action>`,
    // lighting.js); Studio is also the reset. Azimuth grows anticlockwise seen from above, so Turn left (-30) turns the light clockwise from above.
    { label: 'Light', commands: [
      { label: 'Studio', group: 'Look', icon: 'Lightbulb', action: 'light:preset:studio', tip: 'Even, neutral light from the front left and above. The default: it also puts the light back after any change.', use: 'Choose it for the default, even, neutral lighting, or to undo changes to the light.' },
      { label: 'Daylight', group: 'Look', icon: 'Sun', action: 'light:preset:daylight', tip: 'Bright, cool light from high up behind the model, with a lot of sky fill.', use: 'Choose it for a bright, cool look with light from high up, unlike the dim blue of Night.' },
      { label: 'Soft box', group: 'Look', icon: 'CloudSun', action: 'light:preset:soft', tip: 'Gentle light from almost straight above with a lot of fill: few hard shadows.', use: 'Choose this for a scene needing gentle, high fill light with few hard shadows, unlike the low-angle warmth of Dramatic.' },
      { label: 'Dramatic', group: 'Look', icon: 'Flashlight', action: 'light:preset:dramatic', tip: 'Strong warm light from the front right at a low angle, with little fill.', use: 'Choose it to create a moody, high-contrast look with strong warm light from a low angle.' },
      { label: 'Night', group: 'Look', icon: 'Moon', action: 'light:preset:night', tip: 'A dim, blue night scene with low light from the front left.', use: 'Choose it to view the model in a dim, blue night scene with low light.' },
      { label: 'Turn left', group: 'Key light', icon: 'RotateCcw', action: 'light:az:-30', tip: 'Move the key light 30 degrees round the model: clockwise seen from above, so to your left from the Front view.', use: 'Use it to move the key light, and its shadows, round the model.' },
      { label: 'Turn right', group: 'Key light', icon: 'RotateCw', action: 'light:az:30', tip: 'Move the key light 30 degrees round the model: anticlockwise seen from above, so to your right from the Front view.', use: 'Use it to move the key light, and its shadows, round the model the other way.' },
      { label: 'Aim at face', group: 'Key light', icon: 'Crosshair', action: 'light:aim', tip: 'Click a face and the key light moves to give it a highlight, as seen from where you are looking now.', use: 'Use it to light a face you want to show off: click it and the key light goes where a shiny face would reflect it.' },
      { label: 'Raise', group: 'Key light', icon: 'ArrowUp', action: 'light:el:10', tip: 'Lift the key light 10 degrees higher above the horizon.', use: 'Use it to lift the key light higher above the horizon, unlike Lower which brings it closer for longer shadows.' },
      { label: 'Lower', group: 'Key light', icon: 'ArrowDown', action: 'light:el:-10', tip: 'Bring the key light 10 degrees closer to the horizon, for longer shadows and more relief.', use: 'Use it when you need longer shadows and more relief on the model by lowering the key light angle.' },
      { label: 'Brighter', group: 'Key light', icon: 'SunMedium', action: 'light:key:0.3', tip: 'Make the key light (the main light) brighter.', use: 'Use it when the model looks too dark and you need to increase the intensity of the main light.' },
      { label: 'Dimmer', group: 'Key light', icon: 'SunDim', action: 'light:key:-0.3', tip: 'Make the key light (the main light) dimmer.', use: 'Use it when the main light is too bright and you need to reduce its intensity.' },
      { label: 'More fill', group: 'Fill', icon: 'Plus', action: 'light:ambient:0.3', tip: 'More fill light: the shadowed sides get lighter and the contrast drops.', use: 'Use it when the shadowed sides of your model appear too dark and you need to reduce the contrast.' },
      { label: 'Less fill', group: 'Fill', icon: 'Minus', action: 'light:ambient:-0.3', tip: 'Darker shadowed sides for more contrast.', use: 'Use it to darken shadowed sides for more contrast, when the scene looks too flat or washed out.' },
      { label: 'Light settings', caption: 'Settings', icon: 'Settings2', action: 'preferences:lighting', tip: 'Every light setting as a slider (direction, height, brightness, fill, tint), in Preferences > Lighting.', use: 'Use it to set the light to exact values; the buttons beside it move it in steps.' },
    ] },
    { label: 'Navigate', commands: [
      { label: 'Orbit', icon: 'Orbit', action: 'view:nav:orbit', tip: 'The left mouse button turns the view (the usual mapping).', use: 'Select it to rotate the view with the left mouse button; for a fixed pivot use Orbit around a point.' },
      { label: 'Pan', icon: 'Hand', action: 'view:nav:pan', tip: 'The left mouse button slides the view until you choose Orbit again.', use: 'Select it to slide the view sideways with the left mouse button, instead of zooming or rotating.' },
      { label: 'Zoom', icon: 'Expand', action: 'view:nav:zoom', tip: 'The left mouse button zooms until you choose Orbit again.', use: 'Select it to zoom the view with the left mouse button, instead of sliding or turning the model.' },
      { label: 'Continuous orbit', icon: 'RotateCw', action: 'view:nav:spin', tip: 'Turn the model round and round; a click stops it.', use: 'Use it to spin the model continuously for a quick look; for a precise angle about a pivot use Orbit around a point.' },
      { label: 'Orbit around a point', icon: 'Orbit', action: 'view:precise-orbit', tip: 'Rotate by an exact angle about a model axis through a chosen pivot.', use: 'Use it to rotate the view by a specific angle around a chosen pivot point.' },
      { label: 'Navigation bar', icon: 'SlidersHorizontal', action: 'setting:layout.nav.show', tip: 'Show or hide the view tools at the bottom of the 3D view.', use: 'Use it to show or hide the view tools at the bottom of the 3D view.' },
    ] },
    { label: 'Select', commands: [
      { label: 'Faces', icon: 'Square', action: 'setting:select.faces', tip: 'Selection filter: allow or stop picking faces in the 3D view.', use: 'Turn it on to pick faces in the 3D view, or off to stop selecting them.' },
      { label: 'Edges', icon: 'Slash', action: 'setting:select.edges', tip: 'Selection filter: allow or stop picking edges in the 3D view.', use: 'Use it to toggle picking edges in the 3D view, for faces use Faces, for corners use Corners.' },
      { label: 'Corners', icon: 'Dot', action: 'setting:select.vertices', tip: 'Selection filter: do picked points snap to corners.', use: 'Turn it on to make clicks snap to corners instead of faces or edges.' },
      { label: 'Bodies', icon: 'Box', action: 'setting:select.bodies', tip: 'Selection filter: can a click in the 3D view select a body.', use: 'Turn it on to select whole bodies in the 3D view; for faces or edges use their respective filters.' },
      { label: 'Components', icon: 'Layers', action: 'setting:select.components', tip: 'Select the visible bodies of a component together.', use: 'Use it to select all visible bodies of a component at once, instead of picking individual bodies or using a lasso.' },
      // Audit PF-055 (2026-12-08): reference geometry and sketches in the filter too (selectFilters.js)
      { label: 'Planes', icon: 'Layers2', action: 'setting:select.planes', tip: 'Selection filter: can a click pick a plane (the origin planes too). Off: the click goes through to the body behind.' },
      { label: 'Axes', icon: 'Slash', action: 'setting:select.axes', tip: 'Selection filter: can a click pick a construction line or axis.' },
      { label: 'Sketches', icon: 'PencilLine', action: 'setting:select.sketches', tip: 'Selection filter: can a click pick a sketch, profile or curve drawn in the 3D view.' },
      { label: 'Points', icon: 'Dot', action: 'setting:select.points', tip: 'Selection filter: can a click pick a construction point.' },
      { label: 'Dimensions', icon: 'Ruler', action: 'setting:select.dimensions', tip: 'Selection filter: can a click pick a sketch dimension shown in the 3D view (it opens the value to edit).' },   // Round 3 PF-055
      { label: 'Lasso', icon: 'Lasso', action: 'view:lasso', tip: 'Window selection: fully enclose bodies with a loop. Shift adds to the selection.', use: 'Select bodies fully inside a drawn loop; for bodies intersecting the loop use Crossing lasso.' },
      { label: 'Crossing lasso', icon: 'Lasso', action: 'view:lasso-crossing', tip: 'Draw a loop to select every body it intersects. Shift adds to the selection.', use: 'Use it to select bodies that a loop crosses, unlike Lasso which requires fully enclosing them.' },
    ] },
  ] },
  { id: 'threads', label: 'Threads', context: ['Geometry.Hardware.IsoThreadedRod', 'Geometry.Hardware.ThreadOnFace', 'Geometry.Hardware.IsoTappedHole', 'Geometry.Hardware.IsoScrew', 'Geometry.Hardware.IsoHexBolt', 'Geometry.Hardware.IsoNut', 'Geometry.Hardware.IsoWasher', 'Geometry.Hardware.IsoFastenerStack', 'Geometry.Hardware.IsoHoleSeries', 'Geometry.Hardware.IsoTappedHoleSeries', 'Geometry.Hardware.IsoFastenerSeries'], panels: [
    { label: 'Make', commands: [
      { label: 'Threaded rod', icon: 'Cable', class: 'Geometry.Hardware.IsoThreadedRod', tip: 'Click the rim of the hole it goes in (or a round face or an edge), then choose the size and length; you get a threaded rod. Inch, pipe and power-screw threads and more starts wait under Thread form.' },
      { label: 'Thread on face', icon: 'Cable', class: 'Geometry.Hardware.ThreadOnFace', tip: 'Click the round face of a shaft or bore, then type the length (0: the whole face); you get a thread of the size that fits. Other forms and starts wait under Thread form.' },
      { label: 'Tapped hole', icon: 'CircleDot', class: 'Geometry.Hardware.IsoTappedHole', tip: 'Click the face where the hole goes, choose the size (M6, 1/4, G1/4) and the depth (0 goes through). You get a threaded hole: the tap drill bore with the thread noted, or modelled when asked.' },
    ] },
    { label: 'Fasteners', commands: [
      { label: 'Screw', icon: 'Pin', class: 'Geometry.Hardware.IsoScrew', tip: 'Click the rim of the hole it goes in (the head bears on the rim, the shank runs into the hole), then the size and length. You get an ISO socket head cap screw in the bill of materials.' },
      { label: 'In a hole', icon: 'Pin', class: 'Geometry.Hardware.FastenerInHole', tip: 'Click the wall inside the hole, just inside the end the head goes in, and choose the size. The fastener follows the hole when the part changes.' },
      { label: 'Bolt', icon: 'Pin', class: 'Geometry.Hardware.IsoHexBolt', tip: 'Click the rim of the hole it goes in (the head bears on the rim), then the size and length. You get an ISO hex head bolt in the bill of materials; Stack adds the washer and nut.' },
      { label: 'Nut', icon: 'Hexagon', class: 'Geometry.Hardware.IsoNut', tip: 'Click the rim it sits on (a hole or a bolt end: it runs into it), then the size. You get an ISO hex nut with its bore, in the bill of materials.' },
      { label: 'Washer', icon: 'Circle', class: 'Geometry.Hardware.IsoWasher', tip: 'Click the rim of the hole it sits on, then the size. You get an ISO flat washer, in the bill of materials.' },
      { label: 'Turned fastener', icon: 'CircleDot', class: 'Geometry.Hardware.TurnedFastener', tip: 'A rivet, collar, nut, bush or washer from its outline (stations along its axis and the radius at each), at a point along a direction.' },
      { label: 'Turned series', icon: 'Grid3x3', class: 'Geometry.Hardware.TurnedFasteners', tip: 'The same turned fastener at every point you give: define a type once, reuse it at as many points as the product has.' },
      { label: 'Series', icon: 'Grid3x3', class: 'Geometry.Hardware.IsoFastenerSeries', tip: 'Click the face round each hole (the click lands on the middle of the hole), or Bolt circle first. One module, one line in the tree, a line each in the bill of materials.' },
      { label: 'Stack', icon: 'Layers3', class: 'Geometry.Hardware.IsoFastenerStack', tip: 'Screw or bolt with washer and nut through a grip; listed in the bill of materials. Click the top rim of the hole through the stack.' },
    ] },
    { label: 'Check and output', commands: [
      { label: 'Fit check', icon: 'Scan', action: 'export:fastenercheck', tip: 'Check every screw, bolt and nut: clearance holes, thread match, engagement, and the bolt standing a pitch beyond its nut. CSV.', use: 'Use it to verify clearance, thread match, and engagement for every fastener in your design, outputting a CSV report.' },
      { label: 'Thread table', icon: 'TableProperties', action: 'export:threadtable', tip: 'The thread series as CSV: ISO metric, Unified inch (UNC, UNF) and pipe (G, R, NPT), every size and pitch with its diameters, tap drill and stress area.', use: 'Use it to look up standard thread dimensions, tap drill sizes, and stress areas for ISO, Unified, or pipe series.' },
    ] },
  ] },
  { id: 'drilling', label: 'Drilling', context: ['Geometry.Hardware.HoleWizard', 'Geometry.Hardware.IsoHoleSeries', 'Geometry.Hardware.IsoTappedHole', 'Geometry.Hardware.IsoTappedHoleSeries', 'Geometry.Points.BoltCircle', 'Geometry.Points.LinePoints'], panels: [
    { label: 'Make', commands: [
      { label: 'Hole wizard', group: 'Hole', kind: 'Standard sizes', icon: 'CircleDot', class: 'Geometry.Hardware.HoleWizard', tip: 'Simple, counterbore, counterdrill, countersink or tapped holes by standard size (M1.6-M64): click the face, and more points under Positions. Each leaves a hole record for the table, the check and the G-code.' },
      { label: 'Tapped hole', group: 'Hole', kind: 'Tapped', icon: 'CircleDot', class: 'Geometry.Hardware.IsoTappedHole', tip: 'Click the face where the hole goes, choose the size (M6, 1/4, G1/4) and the depth (0 goes through). You get a threaded hole: the tap drill bore with the thread noted, or modelled when asked.' },
      { label: 'Hole by coordinates', group: 'Hole', kind: 'By coordinates', icon: 'CircleDot', class: 'Geometry.Operations.HoleSolid', tip: 'Click the face where the hole goes (inside a round face it takes the centre), then set the diameter and the depth: the hole goes square into that face. Typed x, y, z (under More) drill straight down instead. Hole wizard gives standard sizes.' },
      { label: 'Hole series', group: 'Hole', kind: 'Series at many points', icon: 'Grid3x3', class: 'Geometry.Hardware.IsoHoleSeries', tip: 'Click the face at each spot a hole goes (or use the points of a Bolt circle), then choose the size and kind; you get the same hole at every spot as one module: a bolt circle, a row or a grid.' },
      { label: 'Tapped series', group: 'Hole', kind: 'Tapped series', icon: 'Grid3x3', class: 'Geometry.Hardware.IsoTappedHoleSeries', tip: 'Click the face at each spot a threaded hole goes (or use the points of a Bolt circle), then choose the thread size and depth; you get the same tapped hole at every spot as one module.' },
      { label: 'Bolt circle', icon: 'Disc', class: 'Geometry.Points.BoltCircle', tip: 'Click the centre (a click inside a round face takes its centre), then the radius, how many and the first angle. You get points round a circle; Then makes holes, tapped holes or fasteners at them.' },
      { label: 'Line of points', icon: 'MoveHorizontal', class: 'Geometry.Points.LinePoints', tip: 'Click the first point (a corner, edge or face), then the step in X, Y and Z and how many. You get points in a row; Then makes holes, tapped holes or fasteners at them.' },
      { label: 'Grid', icon: 'Grid3x3', class: 'Geometry.Points.RectangularGrid', tip: 'Type how many rows and columns of points (they count points, not gaps) and the spacing in X and Y. You get a grid of points from the origin; Then makes holes, tapped holes or fasteners at them.' },
    ] },
    { label: 'Check', commands: [
      { label: 'Hole check', icon: 'ShieldCheck', action: 'export:holecheck', tip: 'Edge distance, spacing between holes, depth to diameter, thread engagement and whether a standard drill exists.', use: 'Run it to verify edge distances, spacing, depth, and thread engagement before drilling.' },
      { label: 'Fit check', icon: 'Scan', action: 'export:fastenercheck', tip: 'Check every screw, bolt and nut: clearance holes, thread match, engagement.' },
      { label: 'Thread table', icon: 'TableProperties', action: 'export:threadtable', tip: 'The thread series as CSV: ISO metric, Unified inch and pipe, with tap drills.' },
      { label: 'Drill chart', icon: 'ListOrdered', action: 'export:drillchart', tip: 'Every standard drill: metric, number, letter and fractional, in mm and inches.', use: 'Look up the standard drill size for a specific metric, number, letter, or fractional hole.' },
    ] },
    { label: 'Output', commands: [
      { label: 'Hole table', icon: 'TableProperties', action: 'export:holetable', tip: 'Every hole as CSV: place in mm, way in, kind, size, diameter, depth, thread, the metric drill and the nearest inch drill.', use: 'Export a CSV listing every hole\'s position, size, and thread details for documentation or manual drilling.' },
      { label: 'G-code', icon: 'FileDown', action: 'export:holegcode', tip: 'Drill, ream, counterbore, countersink and tap cycles from the hole records, one setup per face the holes go in from, one tool per operation. Speeds and feeds from the machining pack by material: check them.', use: 'Generate G-code cycles for drilling, tapping, and reaming from hole records, using one setup per face and tool per operation.' },
      { label: 'Excellon', icon: 'FileDown', action: 'export:holeexcellon', tip: 'Excellon drill files (metric) in a zip: one per part and per face the holes go in from, the part turned so that face is on top, one tool per drill diameter.', use: 'Export metric drill files in a zip for CNC machines, with one file per part and face.' },
      { label: 'Tool list', icon: 'ListOrdered', action: 'export:holetools', tip: 'Every tool the drilling needs with its number and length offset from the tool library (Specs/tools.json), or a free number where the library does not list it.', use: 'View the specific tool numbers and length offsets required for your drilling operations, sourced from the tool library or free entries.' },
    ] },
  ] },
  { id: 'sheetmetal', label: 'Sheet', context: ['Geometry.SheetMetal.'], panels: [
    { label: 'Make', columns: 6, commands: [
      { label: 'Base flange', icon: 'Square', class: 'Geometry.SheetMetal.BaseFlange', tip: 'Click a closed sketch or outline (an open sketch: Path flange), then type the thickness, bend radius and K-factor; you get a flat sheet whose rules every later flange, hem and jog uses. A shop rule or bend method waits under Sheet rules.' },
      { label: 'Edge flange', icon: 'FoldVertical', class: 'Geometry.SheetMetal.EdgeFlange', tip: 'Click sheet edges: each gets a true bend and a flange. The face you click decides the direction. Inset flanges get a relief; corner closed mitres flanges that meet.' },
      { label: 'Miter flange', icon: 'FoldVertical', class: 'Geometry.SheetMetal.MiterFlange', tip: 'Click the edges of a chain: each gets a flange, and flanges that meet at a corner are mitred.' },
      { label: 'Contour flange', icon: 'Spline', class: 'Geometry.SheetMetal.ContourFlange', tip: 'Run a sketched profile (lines, drawn square to an edge) off a sheet edge: the whole edge long, a bend at every corner. Pick more edges to run it round a chain, mitred at the corners.' },
      { label: 'Lofted bend', icon: 'Layers', class: 'Geometry.SheetMetal.LoftedBend', tip: 'Sheet lofted from one closed polygon profile to another.' },
      { label: 'From DXF', icon: 'FileInput', class: 'Geometry.SheetMetal.SheetFromDxf', tip: 'A base flange from a DXF drawing in the library: the largest loop is the outline, the rest are holes.' },
      { label: 'Path flange', icon: 'Spline', class: 'Geometry.SheetMetal.PathFlange', tip: 'A sheet made along a path: choose an open sketch of lines (or give the corner points of its centre line); every corner gets a bend. Give a sheet and an edge point to run it off that edge.' },
      { label: 'Swept flange', icon: 'Spline', class: 'Geometry.SheetMetal.SweptFlange', tip: 'Run a sketched profile (lines, drawn square to the edge where you picked it) along a chain of sheet edges, curved or straight: a bend at every corner, mitred where edges meet.' },
      { label: 'Rolled wall', icon: 'Cylinder', class: 'Geometry.SheetMetal.RolledWall', tip: 'A cylinder of sheet with a slit down one side.' },
      { label: 'Conical bend', icon: 'Cone', class: 'Geometry.SheetMetal.ConicalBend', tip: 'A cone of sheet with a slit down one side.' },
      { label: 'Hopper', icon: 'Filter', class: 'Geometry.SheetMetal.Hopper', tip: 'Sheet from one rectangle to another above it, open at both ends, mitred corners.' },
      { label: 'Convert to sheet metal', icon: 'Box', class: 'Geometry.SheetMetal.ConvertToSheet', tip: 'Turn a solid that is sheet metal in shape into a sheet-metal part: a flat plate, a bent part (panels and round bends, as from STEP) or a shelled box (sharp corners become bends, wall corners are ripped). An imported bent part gets its thickness, bends and flanges found, so it unfolds like one made here.' },
      { label: 'Bent bracket', icon: 'FoldVertical', class: 'Geometry.SheetMetal.SheetMetalFlange', tip: 'Click where its corner goes, or click a face to stand it on (it rises along the face normal), then type the thickness, bend radius, leg lengths and width, or choose a sheet rule. You get an L bracket that is a sheet-metal part: Edge flange, Hem and Flat pattern work on it. Base flange starts one from your own sketch.' },
    ] },
    { label: 'Features', commands: [
      // Audit SM-023 (2026-12-08): the typed-xyz Hole left this tab (Hole wizard places holes by a click), and the paired Tab and slot came
      // here from the Solid tab (as did Convert to sheet metal, SM-016: one button per job).
      { label: 'Hole wizard', icon: 'CircleDot', class: 'Geometry.Hardware.HoleWizard', tip: 'Standard sized holes placed by a click; through holes in a sheet are cut in the flat pattern too.' },
      { label: 'Flanged hole', icon: 'CircleDot', class: 'Geometry.SheetMetal.FlangedHole', tip: 'A hole with a collar standing up round it.' },
      { label: 'Vent', icon: 'Grid2x2', class: 'Geometry.SheetMetal.Vent', tip: 'A grid of slots, rectangles or round holes through the base flange.' },
      { label: 'Slot', icon: 'Minus', class: 'Geometry.SheetMetal.Slot', tip: 'Click the face of the sheet where the middle of the opening goes, then choose slot, rectangle or round and its size; you get an opening cut through the sheet.' },
      { label: 'Flanged cutout', icon: 'CircleDot', class: 'Geometry.SheetMetal.FlangedCutout', tip: 'Cut a profile of any shape through the sheet with a flange standing round its whole rim.' },
      { label: 'Tab', icon: 'Plug', class: 'Geometry.SheetMetal.Tab', tip: 'A tab standing out of a sheet edge, in the sheet plane. Pair it with a Slot in the mating sheet.' },
      { label: 'Tab and slot', icon: 'Box', class: 'Geometry.SheetMetal.TabAndSlot', tip: 'Tabs on one part through matching slots in the part it stands on, both made at once: pick the tab part and the slot part, the count and width. In an assembly, right-click the step to write it into the part files.' },
      { label: 'Clinch fasteners', icon: 'CircleDot', class: 'Geometry.SheetMetal.ClinchFasteners', tip: 'Press-in nuts, studs and standoffs: click the sheet, or a hole that is there, and choose the part. The hole it needs is drilled, and a sheet too thin or a hole too near the edge is reported.' },
      { label: 'Rivets', icon: 'CircleDot', class: 'Geometry.Hardware.Rivets', tip: 'Blind or solid rivets through two or more sheets: click the sheet where one goes, or a hole that is there. The length comes from the sheets.' },
      { label: 'Dimple', icon: 'Mountain', class: 'Geometry.SheetMetal.Dimple', tip: 'A conical cup pressed out of the sheet. The blank has no hole where it was.' },
      { label: 'Bead', icon: 'Waves', class: 'Geometry.SheetMetal.Bead', tip: 'Click the sheet, then Sketch it now to draw the line on it (or choose a line). You get a half-round stiffening ridge along it; the blank stays flat.' },
      { label: 'Louver', icon: 'Grid2x2', class: 'Geometry.SheetMetal.Louver', tip: 'An opening with a tab hinged along one side and lifted. The blank has a U-shaped slit.' },
      { label: 'Bridge', icon: 'Waypoints', class: 'Geometry.SheetMetal.Bridge', tip: 'Slit a strip of the sheet along both sides and raise it in the middle.' },
      { label: 'Stiffening rib', icon: 'Minus', class: 'Geometry.SheetMetal.StiffeningRib', tip: 'A raised strip with sloping sides and ends pressed along a line.' },
      { label: 'Stamp', icon: 'Stamp', class: 'Geometry.SheetMetal.Stamp', tip: 'Press a punch solid of your own into the sheet: where it is drawn, or at points you click (its insertion point on each), turned as you set.' },
      { label: 'Dished hole', icon: 'CircleDot', class: 'Geometry.SheetMetal.DishedHole', tip: 'A conical dish pressed up from the sheet with a hole through its top: a lightening hole.' },
      { label: 'Lance', icon: 'Slash', class: 'Geometry.SheetMetal.Lance', tip: 'A tab slit on three sides and raised at its free end.' },
      { label: 'Standard die', icon: 'Stamp', class: 'Geometry.SheetMetal.FormingDie', tip: 'A standard die by name pressed into the sheet: louvre, lance, dimple, bead, or a round, square or slot emboss.' },
      { label: 'Forming tool', icon: 'Hammer', class: 'Geometry.SheetMetal.FormingTool', tip: 'Press a ready-made punch (round, square or slot) into the sheet at a point.' },
      { label: 'Tool catalogue', icon: 'Library', action: 'sheet-tools:open', tip: 'Open the forming tools drawer: embosses, counter-sink embosses, extruded holes M3 to M6, lances, card guides, louvres, ribs and your own. Pick one, then click a point on the sheet.' },
    ] },
    { label: 'Change', commands: [
      { label: 'Hem', section: 'Bends', icon: 'Undo2', class: 'Geometry.SheetMetal.Hem', tip: 'Click the sheet edges to hem, then type the return length and the gap; you get each edge folded right back over the sheet: stiffer, with no sharp edge.' },
      { label: 'Sketched bend', section: 'Bends', icon: 'Slash', class: 'Geometry.SheetMetal.SketchedBend', tip: 'Click the sheet, then the sketch with the bend line, then the side that stays flat; type the angle. The other side bends up or down and the flat length is kept.' },
      { label: 'Corner relief', section: 'Corners', group: 'Corner', icon: 'Square', class: 'Geometry.SheetMetal.CornerRelief', tip: 'Click corners where two flanges meet: a relief (rectangular, round or a tear) is cut so the corner bends without tearing.' },
      { label: 'Rip', section: 'Corners', icon: 'Scissors', class: 'Geometry.SheetMetal.Rip', tip: 'A slit through the base flange along a line, so the part can unfold. (Reliefs are options of Edge flange; Closed corner closes a corner between flanges.)' },
      { label: 'Closed corner', section: 'Corners', group: 'Corner', icon: 'SquareDashed', class: 'Geometry.SheetMetal.ClosedCorner', tip: 'Click two flanges made separately that meet at a corner: both run into it, butt (mitred), overlap or underlap, a gap apart. The flat pattern follows.', use: 'Use it to close a box corner between flanges added one feature at a time; flanges of one Edge flange close with its own corner option.' },   // audit SM-009
      { label: 'Corner of two sheets', section: 'Corners', group: 'Corner', icon: 'SquareDashed', class: 'Geometry.SheetMetal.SheetCorner', tip: 'The corner between two separate sheets, such as two panels of a box: click the broad face of each wall. One runs over the other, or both stop for a weld.' },
      { label: 'Corner trim', section: 'Corners', group: 'Corner', icon: 'Scissors', class: 'Geometry.SheetMetal.CornerTrim', tip: 'Reliefs at the bend-line ends, or broken corners, cut on the flat pattern only.' },
      { label: 'Break corner', section: 'Corners', group: 'Corner', icon: 'Square', class: 'Geometry.SheetMetal.BreakCorner', tip: 'Round or chamfer corners of the base flange in the sheet plane. Put a point at each corner; the flat pattern and DXF keep a true arc.' },
      { label: 'Jog', section: 'Bends', icon: 'Waypoints', class: 'Geometry.SheetMetal.Jog', tip: 'Click an edge: the sheet steps up and runs on flat, two bends turning opposite ways.' },
      { label: 'Wall bend', section: 'Bends', icon: 'FoldVertical', class: 'Geometry.SheetMetal.WallBend', tip: 'Join a separate plate standing on a sheet edge to the sheet with a true bend.' },
      { label: 'Sheet gusset', section: 'Bends', icon: 'Triangle', class: 'Geometry.SheetMetal.SheetGusset', tip: 'Click a bend: a stiffening dent is pressed across it, a flat ramp inside joining the two panels.' },
      { label: 'Normal cut', icon: 'Scissors', class: 'Geometry.SheetMetal.NormalCut', tip: 'Cut a profile all the way through the sheet along its plane normal, through bends and flanges too.' },
      { label: 'Cross break', icon: 'X', class: 'Geometry.SheetMetal.CrossBreak', tip: 'Push a rectangle of a flat panel up to a shallow pyramid so its diagonals stiffen it.' },
    ] },
    { label: 'Flat', commands: [
      { label: 'Flat view', icon: 'Layers2', action: 'sheet:flat-view', tip: 'The parts drawn flat beside the 3D view, with the bend list: number, direction, angle, radius and length. Pick a bend in the list, the drawing or the 3D view and it is shown in all three.', use: 'Use it to check the blank and each bend while the 3D view stays folded; Flatten shows the part itself flat instead.' },   // audit SM-012
      { label: 'Flat pattern', icon: 'Layers2', class: 'Geometry.SheetMetal.FlatPattern', tip: 'The part laid flat as it is cut, each bend taking its allowance.' },
      { label: 'Unfold', icon: 'Layers3', class: 'Geometry.SheetMetal.Unfold', tip: 'Lay the part flat in place to add holes and cuts that run across the bends; then Refold it.' },
      { label: 'Refold', icon: 'FoldVertical', class: 'Geometry.SheetMetal.Refold', tip: 'Fold an unfolded part back: cuts made on the flat go onto the base, the flanges and around the bends.' },
      { label: 'Flatten', icon: 'Layers2', action: 'sheet:flatten', tip: 'Show the sheet-metal parts flat, or folded again. Display only: no Flat pattern is added to the model.', use: 'Use it to look at the flat blank while you design the folded part; add Flat pattern when the model itself needs the flat solid.' },
      { label: 'Map point', icon: 'Crosshair', class: 'Geometry.SheetMetal.SheetMapPoint', tip: 'A point on the flat pattern placed on the folded part, or the other way.' },
      { label: 'Map curve', icon: 'Spline', class: 'Geometry.SheetMetal.SheetMapCurve', tip: 'A curve on the flat pattern wrapped onto the folded part round its bends, or the other way.' },
    ] },
    { label: 'Check', commands: [
      { label: 'Sheet check', icon: 'ShieldCheck', action: 'export:sheetcheck', tip: 'Design-for-manufacture check as CSV: bend radius against the thickness, flange length, hole near a bend, hole size.', use: 'Run it to verify bend radii, flange lengths, and hole placements against thickness before manufacturing.' },
      { label: 'Sheet check in 3D', icon: 'ShieldCheck', action: 'inspect:sheet-check', tip: 'The sheet check drawn on the part: failing bends as red lines, holes too near a bend or too small as markers. Its limits come from the sheet rule.' },   // audit SM-015
      { label: 'Radius check', icon: 'Radius', action: 'export:radiuscheck', tip: 'Each bend\'s inside radius against the thickness (also for bent parts read from STEP) and the smallest radius of every part, as CSV.', use: 'Use it to verify if bend radii meet thickness requirements and find the smallest radius in a part.' },
    ] },
    { label: 'Output', commands: [
      { label: 'Export flat pattern…', icon: 'FileDown', action: 'sheet:flat-export', tip: 'The flat-pattern DXF with every option in one dialog: layers, curves as arcs, part names, bend notes, form marks, one file per part.' },   // audit SM-014: the one flat DXF entry (round 3 removed the five option buttons)
      { label: 'Bend table', icon: 'TableProperties', action: 'export:bends', tip: 'Download each bend as CSV: direction, angle, radius, allowance, deduction and length.', use: 'Download a CSV list of each bend\'s direction, angle, radius, allowance, deduction, and length for external processing.' },
      { label: 'Sheet cut list', icon: 'TableProperties', action: 'export:sheetlist', tip: 'Download each sheet-metal part as CSV: blank size, cut length, pierces, bends, flat area and mass.', use: 'Use it to quote or order sheet parts: blank size and cutting length per part.' },
      { label: 'Nest', icon: 'LayoutGrid', action: 'export:nest', tip: 'Flat patterns packed onto stock sheets as an SVG layout, with the share of each sheet used.', use: 'Use it to pack flat patterns onto stock sheets as an SVG layout, showing the share of each sheet used.' },
      { label: 'Nest table', icon: 'TableProperties', action: 'export:nestcsv', tip: 'Where each flat part sits on which sheet, as CSV.', use: 'Use it to get a CSV listing where each flat part sits on which sheet, for tracking or external processing.' },
    ] },
    { label: 'Set up', commands: [
      { label: 'Sheet metal rules', icon: 'Settings2', action: 'rules:sheet', tip: 'See, change and add the named sheet rules (material, thickness, bend radius, K-factor) that Base flange offers.' },
      { label: 'Parameters', icon: 'FunctionSquare', action: 'parameters', tip: 'The values that drive the model (lengths, angles, counts): change one and every feature that uses it follows. Also sweeps, configurations and the parameter graph.' },
      { label: 'Configuration table', caption: 'Config table', icon: 'TableProperties', action: 'parameters:table', tip: 'Every configuration as a row and every parameter as a column: type the values, preview a row, apply it.' },
      { label: 'Configure', icon: 'SlidersHorizontal', action: 'parameters:configurations', tip: 'Save the current values as a named configuration, preview or apply one.' },
    ] },
  ] },
  { id: 'weldments', label: 'Weldments', context: ['Geometry.Solids.RectBeam', 'Geometry.Solids.HollowTube', 'Geometry.Weldments.'], panels: [
    { label: 'Make', commands: [
      { label: 'Structural member', icon: 'Frame', class: 'Geometry.Weldments.StructuralMember', tip: 'Click a sketch of the frame (or Sketch it now): one member along each line. Pick a standard size (SHS, RHS, CHS, L, UPN, IPE, HEA, flat, round bar) or give your own; mitred or butted where they meet.' },
      { label: 'Custom member', icon: 'Frame', class: 'Geometry.Weldments.CustomStructuralMember', tip: 'Click the closed sketch of your section, then the sketch of the frame lines (Sketch it now draws either). Your section runs along each line; cut list and weld table follow.' },
      { label: 'Beam', icon: 'Frame', class: 'Geometry.Solids.RectBeam', tip: 'Click the edge it runs along (or a round face for its axis), type the width, height and wall (0 gives a solid bar). You get a rectangular beam or tube: frames and weldments.' },
      { label: 'Bent tube', icon: 'Cable', class: 'Geometry.Weldments.BentTube', tip: 'Click a sketch or 3D sketch of straight lines (or Sketch it now): each corner is a bend. Carries the bender data and the developed length.' },
    ] },
    { label: 'Fasteners', commands: [
      { label: 'End plate joint', icon: 'Square', class: 'Geometry.Weldments.EndPlateJoint', tip: 'Bolt a beam to a column: click the end of the beam, then the part it meets. The plate, the holes in both and the bolts are made at once.' },
      { label: 'Splice', icon: 'Layers2', class: 'Geometry.Weldments.SpliceJoint', tip: 'Join two I beams end to end with bolted plates: click one beam, then the other.' },
      { label: 'Clip angles', icon: 'CornerDownRight', class: 'Geometry.Weldments.ClipAngleJoint', tip: 'Bolt the web of a beam to a column with two angles: click the end of the beam, then the part it meets.' },
    ] },
    { label: 'Welds', commands: [
      { label: 'Weld parts', icon: 'Flame', class: 'Geometry.Joints.WeldJoint', tip: 'Weld two parts of an assembly: click one part, then the other, and set the leg size. The beads follow every edge where they touch and move with the parts. The parts keep their own files; an assembly welded into one piece is one item in the parts list above it.', use: 'Use it when the parts keep files of their own. For a bead inside one part, use Weld bead.' },
      { label: 'Weld bead', icon: 'Spline', class: 'Geometry.Weldments.WeldBeadAtFaces', tip: 'A fillet weld in the corner where two parts meet: click the side of the column (or member), then the plate it stands on, and set the leg size. It runs the length the two faces share and is listed in the weld table. (Along a line you give: Weld bead in All modules.)' },
      { label: 'Groove weld', icon: 'Triangle', class: 'Geometry.Weldments.GrooveWeld', tip: "A V or square groove weld between two plates butted edge to edge: pick the seam line, click the plates' top face beside it, set the angle and root gap. Listed in the Weld table by type." },   // audit WD-002
      { label: 'Intermittent weld', icon: 'Waypoints', class: 'Geometry.Weldments.IntermittentWeldAtFaces', tip: 'Short welds at a pitch along the corner where two parts meet (a 50-100 weld): click the two faces, then set the bead length and pitch. As many as fit, centred on the seam; listed in the weld table. (Along a line you give: Intermittent weld in All modules.)' },
      { label: 'Plug weld', icon: 'CircleDot', class: 'Geometry.Weldments.PlugWeld', tip: "A round plug of weld through the top plate of a lap joint: click the hole's centre on the plate, set the diameter. Listed in the Weld table by type." },   // audit WD-002
      { label: 'Spot welds', icon: 'CircleDot', class: 'Geometry.Weldments.SpotWelds', tip: 'A row of spot welds or clinch points: click the edge of a flange, then the sheet it lies on, and type the pitch and the distance from the edge.' },
      { label: 'Weld line', icon: 'Spline', class: 'Geometry.Curves.IntersectionCurve', tip: 'The exact seam where two parts meet, and its length: the run a weld all round would take.' },
      { label: 'Bond layer', icon: 'Layers', class: 'Geometry.Weldments.BondLayer', tip: 'Glue, braze, solder or sealant between two faces that stand a little apart: click one face, then the other.' },
    ] },
    { label: 'Parts', commands: [
      { label: 'Ladder', icon: 'Rows4', class: 'Geometry.Weldments.Ladder', tip: 'A fixed ladder with rungs, side rails and wall brackets: click where it stands and give the height. Its rungs and side rails are checked by hand formulas.' },
      { label: 'Handrail', icon: 'Fence', class: 'Geometry.Weldments.Handrail', tip: 'Posts, a top rail and a middle rail of round tube: click the points on the floor it runs along. Checked for 300 N per metre sideways.' },
      { label: 'Stair', icon: 'ArrowUpRight', class: 'Geometry.Weldments.StairFlight', tip: 'A straight steel stair with plate stringers and treads: click its foot and give the height it climbs. Its treads and stringers are checked by hand formulas.' },
    ] },
    { label: 'Change', commands: [
      { label: 'Trim/extend', icon: 'Scissors', class: 'Geometry.Weldments.TrimExtendMember', tip: 'Click the member, then a flat face to take its end to (or choose a plane, or click a member to butt against): it is run on or cut back. Updates the cut list.' },
      { label: 'Gusset', icon: 'Triangle', class: 'Geometry.Weldments.GussetAtFaces', tip: 'A triangular plate that braces a corner: click the side of the column (or member), then the plate it stands on, and set how far each leg runs. You get a separate plate in the cut list. (By three points: Gusset in All modules.)' },
      { label: 'End cap', icon: 'Square', class: 'Geometry.Weldments.EndCap', tip: 'Click the end of a member: a plate of its outline closes it, outside, inside or set in, optionally pulled in from the edge.' },
      { label: 'Base plate', icon: 'Layers2', class: 'Geometry.Weldments.BasePlate', tip: 'A plate wider than a column end, with a bolt hole in each corner. Click the end face.' },
      { label: 'Join', icon: 'Combine', class: 'Geometry.Boolean.BooleanUnion', tip: 'Click the first body, then the bodies to add to it. You get one solid of them all; they must touch or overlap.' },
      { label: 'Tube centre line', icon: 'Cable', class: 'Geometry.Weldments.TubeCentreLine', tip: 'The centre line of an imported tube or bar: its corner points, bend radius, diameter and wall, ready to rebuild it as a Bent tube.' },
    ] },
    { label: 'Strength', commands: [
      { label: 'Weld strength', icon: 'Spline', class: 'Geometry.Weldments.WeldStrength', tip: 'Click the weld beads, type the load in kN and the strength of the steel: the stress on the throat of the fillet welds against EN 1993-1-8. A hand calculation.' },
      { label: 'Bolt strength', icon: 'Pin', class: 'Geometry.Weldments.BoltStrength', tip: 'Click the bolts and type the load in kN: shear, tension, both together, bearing and tear-out at the edge, by EN 1993-1-8. A hand calculation.' },
      { label: 'Rivet strength', icon: 'CircleDot', class: 'Geometry.Weldments.RivetStrength', tip: 'Click the rivets and type the load in kN: shear, tension, bearing and tear-out at the edge. Blind rivets need the force their maker gives. A hand calculation.' },
      { label: 'Glue strength', icon: 'Layers', class: 'Geometry.Weldments.BondStrength', tip: 'Click a bond layer (glue, solder or braze), type the load in kN and the strength from the data sheet. A hand calculation.' },
      { label: 'Point strength', icon: 'Grid3x3', class: 'Geometry.Weldments.PointStrength', tip: 'Clinch points and spot welds: click them, type the load in kN and the force one point held in a test. There is no reliable formula for a clinch point.' },
      { label: 'Strength check', icon: 'ShieldCheck', action: 'export:strengthcheck', tip: 'Every strength check of the model as CSV: the joints you gave a load, and ladders, stairs and handrails, which check themselves. Formula, assumption, load, stress, limit and how much of it is used. Hand calculations: they do not replace a design check by a responsible engineer.', use: 'Use it to see every strength check with its formula, assumption and source in one table.' },
    ] },
    { label: 'Check and output', commands: [
      { label: 'Cut list', icon: 'TableProperties', action: 'export:cutlist', tip: 'Download the members as CSV: stock, cut length, end cuts, quantity and mass, with the total length and mass of each stock.', use: 'Use it to download member data like stock, cut length, and mass as a CSV for ordering.' },
      { label: 'Cut list by component', caption: 'Cut list, split', icon: 'TableProperties', action: 'export:cutlistparts', tip: 'The cut list with a list of its own for each component of the assembly, instead of one for all of them.', use: 'Use it when each welded unit is sawn and built on its own.' },
      { label: 'Cut plan', icon: 'Scissors', action: 'export:cutplan', tip: 'Download the bars to buy as CSV: the cuts on each stock bar, what is left, and the waste, from the stock length and saw kerf set on the members.', use: 'Use it to get a CSV of stock bar cuts, leftovers, and waste, rather than the member list or weld details.' },
      { label: 'Weld check', icon: 'ShieldCheck', action: 'export:weldcheck', tip: 'Every weld bead against the parts it touches: leg size between the smallest the thicker part asks for and the thickness of the thinner, shortest bead, and members that touch with no weld. Proportions only, not strength.', use: 'Run it to check if weld leg sizes and bead lengths meet minimum proportions, rather than exporting data.' },
      { label: 'Weld table', icon: 'ClipboardList', action: 'export:weldtable', tip: 'Download every weld bead as CSV: size, length, process, quantity, total run and mass.', use: 'Download weld bead data like size, length, and mass as CSV; for member stock details use Cut list.' },
      { label: 'Weld points', icon: 'ClipboardList', action: 'export:weldpoints', tip: 'The place of every spot weld and clinch point as CSV, with the way into the sheets and the parts it joins.', use: 'Use it to give the points to a robot or a press.' },
    ] },
    { label: 'Set up', commands: [
      { label: 'Profile sizes', icon: 'Settings2', action: 'rules:profiles', tip: 'See, change and add the sizes Structural member offers: your own sections stand in the list with the standard ones.', use: 'Use it to add the sections your shop buys to the size list of Structural member.' },
      { label: 'Parameters', icon: 'FunctionSquare', action: 'parameters', tip: 'The values that drive the model (lengths, angles, counts): change one and every feature that uses it follows. Also sweeps, configurations and the parameter graph.' },
      { label: 'Configuration table', caption: 'Config table', icon: 'TableProperties', action: 'parameters:table', tip: 'Every configuration as a row and every parameter as a column: type the values, preview a row, apply it.' },
      { label: 'Configure', icon: 'SlidersHorizontal', action: 'parameters:configurations', tip: 'Save the current values as a named configuration, preview or apply one.' },
    ] },
  ] },
  { id: 'pipes', label: 'Pipes', context: ['Geometry.Pipes.PipeRun', 'Geometry.Pipes.PipeRoute', 'Geometry.Pipes.PipeClose', 'Geometry.Pipes.CursorAt', 'Geometry.Pipes.CursorGo', 'Geometry.Pipes.CursorTurn', 'Geometry.Pipes.CursorRoute', 'Geometry.Pipes.Port', 'Geometry.Pipes.PortAt', 'Geometry.Pipes.PortIn', 'Geometry.Pipes.PipeFittings', 'Geometry.Pipes.PipeTee', 'Geometry.Pipes.PipeBranch', 'Geometry.Pipes.PipeFlange', 'Geometry.Pipes.PipeCap', 'Geometry.Pipes.PipeReducer', 'Geometry.Pipes.RouteStation', 'Geometry.Pipes.PipeSpec', 'Geometry.Pipes.PipeSlope', 'Geometry.Pipes.PipeLengths', 'Geometry.Pipes.FlangeJoint', 'Geometry.Pipes.PipeValve', 'Geometry.Pipes.PipeInline', 'Geometry.Pipes.PipeSupports', 'Geometry.Pipes.HoseAssembly'], panels: [
    { label: 'Ports', commands: [
      { label: 'Port', icon: 'CircleDot', class: 'Geometry.Pipes.Port', tip: 'Click the pipe end or connector face: you get a loose connection point on its middle, square to the face, with a size and kind, for a route to start or end on. It stays where it was clicked; Port on part gives the part a named port that moves with it, and Port in reads that port back.' },
      { label: 'Port on part', icon: 'Plug', class: 'Geometry.Pipes.PortAt', tip: 'Click the face of the part where the pipe or cable joins, then name the port and give its size; you get a connection point that leaves square to the face and moves with the part.' },
      { label: 'Port in', icon: 'LocateFixed', class: 'Geometry.Pipes.PortIn', tip: 'Read a port of a part as it is placed now, to start or end a route: click its marker in the 3D view, or click the part and choose the port from the list. (Pipe route and Close take the marker click themselves.)' },
    ] },
    { label: 'Make', commands: [
      { label: 'Pipe route', icon: 'Spline', class: 'Geometry.Pipes.PipeRoute', bindings: { standard: '"EN 10255 medium"', size: '"DN25"' }, tip: 'Click the port marker the pipe starts at and the one it ends at, then the points it passes on the way; you get the route, leaving and arriving along the ports, with its length, bends and end gap; feed it to Pipe run or Fittings. (Walking a route step by step: Cursor, Go, Turn and Cursor route in All modules.)' },
      { label: 'Line class', icon: 'SlidersHorizontal', class: 'Geometry.Pipes.PipeSpec', tip: 'Click a route, choose the class of the line and its size. Every piece you then put on its route takes size, wall, material, elbow, flange and gasket from it: change the size here and the whole line follows.' },
      { label: 'Slope', icon: 'ArrowDown', class: 'Geometry.Pipes.PipeSlope', tip: 'Click a route and type the fall in millimetres per metre. You get the route with every level leg falling, and the route check checks it.' },
      { label: 'Pipe run', icon: 'Cable', class: 'Geometry.Pipes.PipeRun', tip: 'A tube or pipe on a route: click the route (a Pipe route or a 3D sketch), then pick a standard and size to fill the diameter, wall and bend radius. Hollow wall, true bends, bender data. No route yet: the panel offers to make one first.' },
      { label: 'Tube', icon: 'Cable', class: 'Geometry.Weldments.BentTube', tip: 'Click a sketch or 3D sketch of straight lines (or Sketch it now): each corner is a bend. Carries the tube bender data.' },
      // Tool guide batch D (2026-12-09): the cursor walk (Cursor, Go, Turn, Cursor route) is in All modules only. It is a route written as steps,
      // each a module naming the one before, for typed MT and agents; Pipe route does the same job by clicks (port markers, then the corners).
      { label: 'Close', icon: 'CornerDownRight', class: 'Geometry.Pipes.PipeClose', tip: 'Click the port marker the gap starts at, then the one it ends at. You get the route that closes it: straight out of each port, one cross leg between, and a bend at each corner.' },
    ] },
    { label: 'Fittings', commands: [
      { label: 'Fittings', icon: 'Combine', class: 'Geometry.Pipes.PipeFittings', tip: 'Click a route: you get every straight and every elbow of it as a fitted pipeline in one module, each a line of the bill of materials. No route yet: the panel offers to make one first.' },
      { label: 'Piece', icon: 'Cable', class: 'Geometry.Pipes.PipePiece', tip: 'Click the route, then click the straight or the bend you want; you get that one piece of pipe on its own. (Every piece at once: Fittings.)' },
      { label: 'Tee', icon: 'Network', class: 'Geometry.Pipes.PipeTee', tip: 'Click the point on the header where the branch leaves, then set Header along and Branch toward from the list or by a click on a pipe edge or face; you get a tee with a port at each of its three ends. A branch bigger than the header is refused.' },
      { label: 'Pipe flange', icon: 'Disc', class: 'Geometry.Pipes.PipeFlange', tip: 'Click the end face of the pipe, choose its standard and size and the flange size. You get a weld-neck or slip-on flange with bolt holes on that end, with a face port to mate with.' },
      { label: 'Flange joint', icon: 'Layers2', class: 'Geometry.Pipes.FlangeJoint', tip: 'Click the route, then click on it where the joint goes: two flanges, a gasket and the bolts, and the pipe is cut for them. Or one flange to a pump, or a blind end.' },
      { label: 'Cap', icon: 'CircleDot', class: 'Geometry.Pipes.PipeCap', tip: 'Click the end face of the pipe, then choose its standard and size (or type the diameter and wall). You get an end cap that closes the pipe, with a port where the run is welded on.' },
      { label: 'Reducer', icon: 'Cone', class: 'Geometry.Pipes.PipeReducer', tip: 'Click the end face of the pipe, type the small diameter. You get a reducer stepping the pipe down to that size, with a port at each end. Going up is refused.' },
    ] },
    { label: 'Branch', commands: [
      { label: 'Station', icon: 'LocateFixed', class: 'Geometry.Pipes.RouteStation', tip: 'Click a route, then click on it where the point goes: you get a point there, with the direction a branch or a clip leaves in. The distance along the route can be typed too.' },
      { label: 'Stations', icon: 'Stamp', class: 'Geometry.Pipes.RouteStations', bindings: { pitch: '300 mm' }, tip: 'Points at a pitch along a route, 300 mm apart to start: click the route, then click on it where the first goes. Then feed the points to Series (Threads tab) to put a clip or a hanger at each one.' },
      { label: 'Branch', icon: 'Network', class: 'Geometry.Pipes.PipeBranch', tip: 'Click the header route, then click on it where the branch goes, and choose the branch size: a tee, a reducing tee or an olet by the size table. The pipe on that route is cut for a tee and drilled for an olet.' },
    ] },
    { label: 'Parts', commands: [
      { label: 'Valve', icon: 'Diamond', class: 'Geometry.Pipes.PipeValve', tip: 'Click the route, then click on it where the valve goes, and choose its kind: a valve of standard length with flanges, gaskets and bolts, and the pipe is cut for it. Its body is a stand-in.' },
      { label: 'Part in line', icon: 'Gauge', class: 'Geometry.Pipes.PipeInline', tip: 'Click the route, then click on it where the part goes, then click the part. It needs a port at each end (Port on part). The pipe is cut for it and joined to it.' },
      { label: 'Supports', icon: 'Anchor', class: 'Geometry.Pipes.PipeSupports', tip: 'Click the route: clamps or hangers for the pipe along it, at the pitch you type or the one suggested for steel pipe full of water.' },
      { label: 'Hose', icon: 'Waves', class: 'Geometry.Pipes.HoseAssembly', tip: 'Click a route between two ports, choose the hose and its size: a flexible hose with an end fitting at each end, cut to a round length.' },
      { label: 'Pipe lengths', icon: 'Scissors', class: 'Geometry.Pipes.PipeLengths', tip: 'Click the route and choose its pieces of pipe: straights longer than the pipe you buy are cut, with a weld or a coupling between. (Fittings does this by itself when Longest is typed.)' },
    ] },
    { label: 'Check and output', commands: [
      { label: 'Route check', icon: 'ShieldCheck', action: 'export:routecheck', tip: 'Do the pipes and cables connect? Ends on ports, bends above the minimum radius, straights, dies and clearance, as CSV with the place and the number.', use: 'Run it to verify pipe and cable connections, minimum bend radii, and clearances, outputting a CSV report of any issues.' },
      { label: 'Bend table', icon: 'TableProperties', action: 'export:tubebends', tip: 'Each bend of every run as CSV: straight length, rotation, angle and radius.', use: 'Export a CSV of every bend\'s straight length, rotation, angle, and radius for each pipe run.' },
      { label: 'Line list', icon: 'ClipboardList', action: 'export:linelist', tip: 'Pipes by line tag as CSV: size, length, bends, mass and the fittings by part number.', use: 'Use it to export a CSV summary of pipe sizes, lengths, bends, mass, and fittings by part number.' },
      { label: 'PCF', icon: 'FileDown', action: 'export:pcf', tip: 'Every pipe, fitting, flange, gasket, bolt set, valve, weld and support as an ISOGEN piping component file, with a list of materials. For an isometric tool.', use: 'Export the pipe lines as an ISOGEN file for isometric tools.' },
      { label: 'Isometric', icon: 'DraftingCompass', action: 'export:isometric', tip: 'An isometric drawing of every line as SVG: lengths, welds, spool numbers, parts and cut lengths.', use: 'Use it to get a shop drawing of each pipe line.' },
      { label: 'Spool list', icon: 'ClipboardList', action: 'export:spoollist', tip: 'The pieces that are welded together in the workshop, numbered per line, and what is fitted on site, as CSV.', use: 'Use it to order and weld the spools of a line.' },
      { label: 'Support list', icon: 'ClipboardList', action: 'export:supportlist', tip: 'The clamps and hangers of every line as CSV: where they stand and how far apart.', use: 'Use it to order and set out pipe supports.' },
      { label: 'Line list check', icon: 'Scale', action: 'pipes:lines', tip: 'Read the line list of a P&ID from a CSV or Excel file and see what differs in the model: size, ends, tags and fittings. The P&ID drawing itself is not read.', use: 'Use it to check the model against the line list of a P&ID.' },
      { label: 'Line list check as CSV', icon: 'FileDown', action: 'export:linecompare', tip: 'The differences between the kept line list and the model as a CSV file.', use: 'Use it to send the differences to somebody.' },
    ] },
  ] },
  { id: 'cables', label: 'Cables', context: ['Geometry.Cables.CableRun', 'Geometry.Cables.Harness', 'Geometry.Cables.HarnessSegment', 'Geometry.Cables.SplineCable', 'Geometry.Cables.CableTravel', 'Geometry.Cables.Connector', 'Geometry.Cables.CableClip', 'Geometry.Cables.CableTray', 'Geometry.Cables.RibbonCable'], panels: [
    { label: 'Make', columns: 6, commands: [
      { label: 'Port', icon: 'CircleDot', class: 'Geometry.Pipes.Port', tip: 'Click the connector face: you get a loose connection point on its middle, square to the face, for a cable route to start or end on. It stays where it was clicked; Port on part gives the part a named port that moves with it when the part moves.' },
      { label: 'Route', icon: 'Spline', class: 'Geometry.Pipes.PipeRoute', bindings: { radius: '30 mm' }, tip: 'Click the port marker the cable starts at and the one it ends at, then the points it passes; you get the path of the cable between the two connectors. Feed it to Cable run or Cable travel.' },
      { label: 'Cable run', icon: 'Cable', class: 'Geometry.Cables.CableRun', tip: 'Click a route (a Route or a sketch line) and choose the cable type: it sets the diameter, colour and least bend radius (static, or dynamic for a cable that moves with a joint). No route yet: the panel offers to make one first.' },
      { label: 'Connector', icon: 'Plug', class: 'Geometry.Cables.Connector', tip: 'Click the face where the connector sits, name it and type its pins. The harness ends on its pins and follows it.', use: 'Add a connector with named pins for a harness, or give pins to a connector model you already have.' },   // TR-122
      { label: 'Cable clip', icon: 'Link', class: 'Geometry.Cables.CableClip', tip: 'Click the face where the clip sits and name it. A harness runs through it, and follows it when it moves.', use: 'Hold a harness on a wall, so its way between two connectors is set.' },   // TR-123
      { label: 'Harness', icon: 'Network', class: 'Geometry.Cables.Harness', tip: 'Click the connectors and clips, join them with segments and fill the wire table (or read it from a file). You get a bundle for each segment, with smooth bends, that follows the parts. Points work as nodes too.' },
      { label: 'Spline cable', icon: 'Spline', class: 'Geometry.Cables.SplineCable', tip: 'Click the connector the cable starts at and the one it ends at (their port markers), then the points it passes: one smooth curve, never tighter than its least bend radius.' },
      { label: 'Segment', icon: 'Cable', class: 'Geometry.Cables.HarnessSegment', tip: 'One segment of a harness on its own: click the node points and name them, click two nodes to join them, then choose which segment (from 0) to show. You get a round bundle that carries the whole harness.' },
      { label: 'Cable travel', icon: 'MoveHorizontal', class: 'Geometry.Cables.CableTravel', tip: 'A cable across a joint: click the route made with the joint at one pose, then the route at the other pose (or use Cable travel from cable, which makes both from one cable and the joint values). It is cut to the longer of the two plus an allowance, with the bend radius checked at both.' },
      { label: 'Cable travel from cable', icon: 'MoveHorizontal', action: 'module:cableTravel', tip: 'Select a Cable run (or its route) in the Browser, then type the joint it crosses and the joint value at each pose (hinge, 0, 90): the route is copied at both poses and a Cable travel sizes the cable over the motion.' },   // TG-014 (2026-12-09)
      { label: 'Port on part', icon: 'Plug', class: 'Geometry.Pipes.PortAt', tip: 'Click the face of the part where the cable joins, then name the port; you get a connection point that moves with the part, for a route to start or end on.' },
      { label: 'Cable tray', icon: 'Box', class: 'Geometry.Cables.CableTray', tip: 'Click a route and type the width and height. You get an open tray or a closed duct, and how full the cables make it.', use: 'Hold cables along a wall or under a ceiling, and check that they fit.' },   // TR-130
      { label: 'Ribbon cable', icon: 'Waves', class: 'Geometry.Cables.RibbonCable', tip: 'Click a route and type how many wires. You get a flat cable; it tells where the route turns it sideways.', use: 'Join two boards with a flat cable.' },   // TR-129
    ] },
    { label: 'Check and output', commands: [
      { label: 'Route check', icon: 'ShieldCheck', action: 'export:routecheck', tip: 'Ends on ports, bends above the minimum radius and clearance, as CSV.' },
      { label: 'Wire list', icon: 'ListOrdered', action: 'export:wirelist', tip: 'Every wire as CSV: from, to, cable, colour, length with slack and the segments it runs over.', use: 'Export a CSV listing every wire\'s endpoints, cable, colour, length, and segments, rather than a bill of materials or VEC file.' },
      { label: 'Harness bill', icon: 'ClipboardList', action: 'export:harnessbill', tip: 'The cable by type, the bundle segments and the coverings as CSV.', use: 'Export a summary of cable types, bundle segments, and coverings as CSV, rather than individual wire details or KBL files.' },
      { label: 'Nailboard', icon: 'FileImage', action: 'export:nailboard', tip: 'The harness laid flat at true segment lengths, with the wire list beside it (SVG).', use: 'Use it to see the harness laid flat at true segment lengths with the wire list, for a visual check before exporting.' },
      { label: 'Harness sheet', icon: 'FileText', action: 'export:harnesspdf', tip: 'A drawing sheet with a title block: the harness laid flat to scale, the wire list and a pin table for each connector (PDF).', use: 'Print the board, the wires and the pins on one sheet for the person who builds the harness.' },   // TR-125
      { label: 'VEC', icon: 'FileDown', action: 'export:vec', tip: 'The harness as a VEC 1.1.3 file (a subset): wire part masters, the harness description with its wires, topology, 3D geometry and routing. Lengths in millimetres; with the connectors and their pins.', use: 'Export the harness to a VEC 1.1.3 file with the wires, connectors, topology and 3D geometry.' },
      { label: 'KBL', icon: 'FileDown', action: 'export:kbl', tip: 'The harness as a KBL 2.4 file (VDA 4964) for harness tools: nodes, segments, wires and the routing of each wire. Lengths in millimetres; with the connectors and their pins.', use: 'Export the harness as a KBL 2.4 file for external harness tools, containing nodes, segments, and wire routing.' },
    ] },
  ] },
  { id: 'plastic', label: 'Plastic', context: ['Geometry.Operations.Boss', 'Geometry.Operations.Lip', 'Geometry.Operations.Groove', 'Geometry.Operations.SnapHook', 'Geometry.Operations.Web', 'Geometry.Operations.Rest', 'Geometry.Operations.LipGroovePair', 'Geometry.Operations.BossPair', 'Geometry.Operations.WallVent', 'Geometry.Operations.LivingHinge', 'Geometry.Operations.ShutOffMould', 'Geometry.Operations.SideCore'], panels: [
    { label: 'Make', columns: 6, commands: [
      { label: 'Boss', icon: 'CircleDot', class: 'Geometry.Operations.Boss', tip: 'Click the face where the boss stands, at its middle, then the diameter, height and hole. You get a round post square to that face with a blind hole for a screw or insert.' },
      { label: 'Boss pair', icon: 'Pin', class: 'Geometry.Operations.BossPair', tip: 'Click the two halves as they stand closed, then a point inside and the screw size. You get a post in each half, the holes and the screw.', use: 'Screw the two halves of a case together.' },   // TR-136
      { label: 'Rib', icon: 'Cuboid', class: 'Geometry.Solids.Rib', tip: 'Click an open sketch line between walls, type the thickness and depth, then choose whether it stands out of the sketch plane or grows in it; you get a thin wall: a stiffener or web. Join it with Union.' },
      { label: 'Web', icon: 'Triangle', class: 'Geometry.Operations.Web', tip: 'Click a sketch of the free edge (or Sketch it now); its plane comes with it. You get a thin wall from that edge out to the walls it meets: a gusset in a corner, one rib of a rib network.' },
      { label: 'Rest', icon: 'Layers2', class: 'Geometry.Operations.Rest', tip: 'Click the case, then the plane at the top of the ledge (an offset plane at the height the lid or board sits), type the width and depth. You get a ledge round the inside of the case.' },
      { label: 'Text', icon: 'FileText', class: 'Geometry.Sketches.TextProfile', tip: 'Click the plane or flat face, type the words and the letter height. You get the letters as outlines; Emboss then raises them, Engrave cuts them in.' },
      { label: 'Emboss', icon: 'ArrowUpToLine', class: 'Geometry.Operations.Emboss', tip: 'Raise a closed profile out of a face: logos, labels, pads. Engrave cuts it in instead.' },
      { label: 'Revolved rib', icon: 'RotateCw', class: 'Geometry.Operations.RevolvedRib', tip: 'Click the hub for the axis, then a sketch of the rib edge on a plane through the axis (or Sketch it now). You get a rib from the hub out to the flange.' },
      { label: 'Engrave', icon: 'SquareDashed', class: 'Geometry.Operations.Engrave', tip: 'Cut a closed profile into a face: shallow pockets and recessed labels.' },
      { label: 'Vent', icon: 'Grid2x2', class: 'Geometry.Operations.WallVent', tip: 'Click the wall where the middle goes, then the size, ribs and rings. You get an air grille; the part tells how much stays open.', use: 'Let air or sound through a plastic wall. For sheet metal use Vent on the Sheet metal tab.' },   // TR-137
      { label: 'Living hinge', icon: 'FoldVertical', class: 'Geometry.Operations.LivingHinge', tip: 'Draw the two parts flat, side by side, and click the face they fold toward. A thin strip joins them; the angle folds them.', use: 'Mould a lid and a box in one piece.' },   // TR-138
    ] },
    { label: 'Fit', commands: [
      { label: 'Lip', icon: 'Frame', class: 'Geometry.Operations.Lip', tip: 'Click the face, where the middle of the rectangle goes, then its size, wall and height. You get a thin wall round the rectangle: the tongue of a lid-and-case joint. Groove is the mating slot.' },
      { label: 'Groove', icon: 'Minus', class: 'Geometry.Operations.Groove', tip: 'Click the face, where the middle of the rectangle goes, then its size, wall and depth (match the Lip). You get a thin channel cut round the rectangle: the slot a Lip fits into.' },
      { label: 'Lip and groove', icon: 'Frame', class: 'Geometry.Operations.LipGroovePair', tip: 'Click the two halves as they stand closed. The lip follows the wall where they touch, and the groove takes its size from the lip.', use: 'Line up a lid and a case with one set of sizes.' },   // TR-132
      { label: 'Case halves', icon: 'SquareSplitVertical', class: 'Geometry.Operations.CaseHalves', tip: 'Click a closed form, then the plane the halves come apart along, and a parting surface if the seam is curved. You get both halves hollow, with a lip, its groove and the gap along the seam.', use: 'Make a curved product in two shells that fit.' },
      { label: 'Snap hook', icon: 'CornerUpRight', class: 'Geometry.Operations.SnapHook', tip: 'Click the face where the hook stands, at the middle of its base, then its size and catch. You get a cantilever snap-fit arm with a ramped catch, square to that face.' },
      { label: 'Snap groove', icon: 'Minus', class: 'Geometry.Operations.SnapPocket', tip: 'Put the hook in its latched place, then click the wall and the part with the hook. The wall gets a pocket round the catch, with room on every side.' },
    ] },
    { label: 'Change', commands: [
      { label: 'Shell', icon: 'SquareDashed', class: 'Geometry.Operations.ShellSolid', tip: 'Click the part, then the faces to remove as openings, or choose Open (top, bottom or both); type the wall. You get the part hollowed to a uniform wall.' },
      { label: 'Draft', icon: 'Triangle', class: 'Geometry.Operations.DraftFaces', tip: 'Click the part, the faces to tilt, then the neutral plane they tilt about (often the parting plane); type the angle. The part then leaves the mould square to that plane.' },
      { label: 'Draft wall', icon: 'Triangle', class: 'Geometry.Operations.DraftWall', tip: 'Click a curved part standing on its parting plane, then the plane; type the angle. Where the skin leans too little you get a straight drafted wall down to the plane.' },
      { label: 'Fillet', icon: 'CornerUpRight', class: 'Geometry.Operations.FilletEdges', tip: 'Round edges: the outside radius is the inside radius plus the wall.' },
    ] },
    { label: 'Mould', commands: [
      { label: 'Parting surface', icon: 'Layers', class: 'Geometry.Surfaces.PartingSurface', tip: 'Click the part, then the parting plane (through its widest outline). You get the surface the mould parts along: a flat skirt out from the part, or a shut-off wall along the pull.' },
      { label: 'Core and cavity', icon: 'SquareSplitVertical', class: 'Geometry.Operations.CoreCavity', tip: 'Click the part, then the parting plane (through its widest outline), type the margin. You get a mould block round the part split there into its core and cavity halves.' },
      { label: 'Shut-offs', icon: 'SquareSplitVertical', class: 'Geometry.Operations.ShutOffMould', tip: 'Click a part with holes, then the parting plane. Each hole is closed with a patch, and you get the core and the cavity.', use: 'Split the mould of a part with holes through its walls.' },   // TR-142
      { label: 'Side core', icon: 'MoveHorizontal', class: 'Geometry.Operations.SideCore', tip: 'Click the mould half, the part, then the outside face close to a side hole. The steel in the hole comes out as a slider.', use: 'Mould a hole in the side of a part.' },   // TR-142
      { label: 'Angle pin', icon: 'Slash', class: 'Geometry.Operations.AnglePin', tip: 'Click the side core, the half that moves away, the other half and the parting plane. The slanted pin draws the side core out as the mould opens.', use: 'Let the mould itself move a side core.' },
      { label: 'Lifter', icon: 'ArrowUpRight', class: 'Geometry.Operations.MouldLifter', tip: 'Click the half inside the part, the part, the parting plane, then a catch that holds it. The steel there comes out as a slanted bar.', use: 'Free a catch on the inside of a part.' },
      // TG-039 (2026-12-09): Boundary fill is a Solid tab tool (cells of space between bodies), not a plastic-part step: Plastic no longer repeats it
      { label: 'Plastic rules', icon: 'Settings2', action: 'rules:plastic', tip: 'See, change and add the plastic rules: wall band, least draft, pull direction, sink and rib ratios.' },
      { label: 'Assign rule', icon: 'Settings2', class: 'Geometry.Operations.AssignPlasticRule', tip: 'Click the moulded part, then choose its plastic rule from the list (wall band, least draft, rib limits). Mould check then judges the part by that rule; the shape does not change.' },
      { label: 'Mould check', icon: 'Scan', action: 'export:moldcheck', tip: 'The smallest and largest wall of every part against a 1 to 4 mm band, and the side faces with no draft or under 1 degree along the pull direction (+Z). The rules are the plastic_rules spec pack.', use: 'Run it to flag parts with walls outside the 1 to 4 mm band or side faces lacking draft along the pull direction.' },
    ] },
  ] },
  { id: 'make', label: 'Make', panels: [
    { label: 'Sheet', commands: [
      { label: 'Flat pattern DXF', icon: 'FileDown', action: 'export:dxf', tip: 'Every sheet-metal part laid flat as a DXF in millimetres: cut outline and holes, bend lines on their own layers.', use: 'Export a flat DXF with cut outlines and bend lines on separate layers for laser cutting or CNC.' },
      { label: 'Bend table', icon: 'TableProperties', action: 'export:bends', tip: 'Each bend as CSV: direction, angle, radius, allowance, deduction and length.' },
      { label: 'Sheet cut list', icon: 'TableProperties', action: 'export:sheetlist', tip: 'Each sheet-metal part as CSV: blank size, cut length, pierces, bends, flat area and mass.' },
      { label: 'Nest flats', icon: 'Grid2x2', action: 'export:nest', tip: 'Flat patterns, and plates that carry a Stock size, packed onto stock sheets as an SVG layout.', use: 'Use it to pack flat patterns or plates with stock sizes onto sheets as an SVG layout.' },
      { label: 'Nest table', icon: 'TableProperties', action: 'export:nestcsv', tip: 'Where each part sits on which sheet, as CSV.' },
    ] },
    { label: 'Frame', commands: [
      { label: 'Cut list', icon: 'TableProperties', action: 'export:cutlist', tip: 'Frame members as CSV: stock, cut length, end cuts, quantity and mass, totalled per stock.' },
      { label: 'Cut plan', icon: 'Scissors', action: 'export:cutplan', tip: 'The bars to buy as CSV: the cuts on each stock bar, what is left, and the waste.' },
      { label: 'Weld table', icon: 'ClipboardList', action: 'export:weldtable', tip: 'Every weld bead as CSV: size, length, process, quantity, total run and mass.' },
      { label: 'Tube bends', icon: 'Cable', action: 'export:tubebends', tip: 'Each bend of every bent tube as CSV: straight length, rotation, angle and radius.', use: 'Export a CSV listing straight length, rotation, angle, and radius for every bend in bent tubes.' },
      { label: 'Ply table', icon: 'ListOrdered', action: 'export:plytable', tip: 'Every ply as CSV: material, thickness, angle, area and mass.', use: 'Hand the lay-up to the person who cuts the plies.' },
      { label: 'Ply shear', icon: 'Grid3x3', action: 'export:plyshear', tip: 'The shear of every cell of each draped ply as CSV, with its place on the face.', use: 'Check where a draped ply shears too much.' },
    ] },
    { label: 'Parts', commands: [
      { label: 'Bill of materials', group: 'Bill of materials', icon: 'ClipboardList', action: 'inspect:bom', tip: 'Every part of the model with its size, volume, material and mass, grouped by what is the same: the list to order or make from.' },
      { label: 'Bill (CSV)', group: 'Bill of materials', icon: 'FileSpreadsheet', action: 'export:bom', tip: 'Download the bill of materials as a CSV file for a spreadsheet: part, size, volume, material, mass.', use: 'Choose it to export the parts list as a CSV file for use in a spreadsheet.' },
      { label: 'Shop and batch', icon: 'Factory', action: 'make:shop', tip: 'The shop (rates, kerf, sheet and bar sizes) and how many products are made: the cost, nest, cut plan, route and G-code are for them.' },
      { label: 'Preview', icon: 'ScanSearch', action: 'make:preview', tip: 'See an output in the app before you save it: a cost, route, check or list as a table, a nest or decal sheet as a picture, G-code as its toolpath.' },
      { label: 'Route', icon: 'ListOrdered', action: 'export:route', tip: 'The bill of process as CSV: for each part the operations that make it (laser, bend, saw, mill, print, mould, weld, inspect, pack), the work centre and a time.' },
      { label: 'Cost estimate', icon: 'Calculator', action: 'export:cost', tip: 'Each part priced by its process (sheet, frame, machined, printed, moulded): material bought, cutting, bends, saw cuts, machining, printing, moulding, welds, set-up and overhead, for the shop and batch chosen.', use: 'Use it to see material, laser cut, bend, and weld costs per line and total, based on default shop rates.' },
      { label: 'Stock size', icon: 'Ruler', class: 'Geometry.Operations.StockSize', tip: 'Click the part, then choose the box (turned with the part, or along X, Y and Z) and any extra on every side; you get its raw stock size, length x width x thickness, recorded for the bill of materials, cost and nesting.' },
      { label: 'Bounding box', icon: 'BoxSelect', class: 'Geometry.Solids.BoundingSolid', tip: 'The smallest box round a part as a solid, turned with it or along the axes.' },
      { label: 'Fabrication sheet', icon: 'FileImage', action: 'make:fabdrawing', tip: 'A fabrication drawing of the model, opened in Documents: views, balloons, bill of materials, cut list, welds and flat patterns. Edit, revise and release it like any drawing.', use: 'Make a fabrication drawing (views, balloons, bill of materials, cut list, welds, flat patterns) that can be edited, revised and released.' },
    ] },
    { label: 'Check', commands: [
      { label: 'Shop check', icon: 'ShieldCheck', action: 'export:shopcheck', tip: 'Every check that applies to the model in one table: sheet, weld, mould (plastic parts), hole, route, fit and strength checks, each with its counts of ok, warnings and failures and the first problem. The detail is in each export of its own.', use: 'Use it to see a summary of all sheet, weld, mould, hole, route, and fit check results in one table.' },
      { label: 'Radius check', icon: 'Radius', action: 'export:radiuscheck', tip: 'The smallest radius of every part, and each bend\'s inside radius against its thickness (bent parts from STEP too), as CSV.' },
      { label: 'Sheet check', icon: 'Scan', action: 'export:sheetcheck', tip: 'Design-for-manufacture check as CSV: bend radius, flange length, hole near bend.' },
    ] },
    { label: 'Output', commands: [
      { label: 'Export', group: 'Export', icon: 'Download', action: 'app:export', tip: 'Download the model, or only the selected parts, as STEP, STL, IGES, glTF, VRML, BREP or XBF; STL in the unit you choose. The arrow beside it has the one-click STEP, STL and 3MF downloads.' },
      { label: 'STEP', group: 'Export', icon: 'FileDown', action: 'export:step', tip: 'Download the model as a STEP file (exact geometry, with the assembly structure).', use: 'Choose it to export exact geometry with assembly structure; for 3D printing use STL or 3MF, for drawings use Drawing.' },
      { label: 'STL', group: 'Export', icon: 'Download', action: 'export:stl', tip: 'Download the model as an STL triangle mesh, for 3D printing or another program. Curves become small flat facets.', use: 'Choose it to export a triangle mesh for 3D printing or other programs, unlike STEP which keeps exact geometry.' },
      { label: '3MF', group: 'Export', icon: 'Download', action: 'export:3mf', tip: 'Download the model as 3MF for 3D printing: millimetres, a part per object, colours per face.', use: 'Choose it to export a 3D print file with colours per face, unlike STL which loses colour.' },
      { label: 'Send to slicer', icon: 'Send', action: 'make:slicer', tip: 'Open the model as 3MF in the slicer on this machine (PrusaSlicer, OrcaSlicer, Bambu Studio or Cura); downloads the 3MF when none is found.' },
      { label: 'Drawing', icon: 'Printer', action: 'export:pdf', tip: 'Download an ISO drawing sheet as PDF: standard views, border and zones, title block and scale. For a full drawing with dimensions, use Documents > Drawing.' },
      { label: 'Laser kerf DXF', icon: 'FileDown', action: 'export:kerfdxf', tip: 'Flat patterns as cut paths with the shop\'s kerf (0.2 mm by default) taken off: outlines offset out, holes in, on the shop\'s layer names.', use: 'Use it to generate flat pattern cut paths for laser cutting, offsetting outlines out and holes in by the kerf.' },
      { label: 'Milling options', icon: 'Settings2', action: 'make:cam', tip: 'Machine (post), tool, spindle, steps, feeds and holding tabs for the milling G-code, with the toolpath drawn before you save it.' },
      { label: 'Milling G-code', icon: 'Cog', action: 'export:camgcode', tip: '2.5D milling of the solid parts with the Milling options: tool call and spindle, pockets, holes and outline with ramps, holding tabs and arcs; sheet parts are left to the laser.', use: 'Generate toolpaths for 2.5D milling with a 6 mm tool, including pockets, holes, and outlines.' },
    ] },
  ] },
  // Documents: reading and writing engineering documents, all held as MT (`docs:<page>[:<command>]`); see docs/architecture/MT_DOCUMENTS.md.
  // A tab for each family of document types (step 9, proposal D, 2026-12-18): choosing one filters the list on the left, and opening a document goes to its tab.
  // The Add buttons write ordinary MT text after the chosen line (documents/addUnit.js), so undo, Split and Save work as for typed text.
  { id: 'doc_all', label: 'All', panels: [
    { label: 'New', commands: [
      { label: 'New document', icon: 'FilePlus', action: 'docs:new', tip: 'Start any type of document in any project, or start from a template.' },
    ] },
    { label: 'Bring in', commands: [
      { label: 'Import file', icon: 'FileInput', action: 'docs:library:import', tip: 'Bring in a file: Markdown, text, email, CSV/TSV, XLSX, DOCX, HTML or ReqIF is translated into MT; any other file (a PDF, say) is stored as a record. The raw file is kept as it came, with the MT beside it for people and agents to read.' },
    ] },
    { label: 'Requirements', commands: [
      { label: 'All requirements', caption: 'Requirements', icon: 'ListChecks', action: 'docs:requirements', tip: 'The requirements of the open document, judged against its model. Import to Brief puts them in the Brief of the project.' },
      { label: 'Check against model', caption: 'Check', icon: 'ShieldCheck', action: 'docs:requirements:check', tip: 'Judge the requirements of the document against its model with the harness evaluators. The Brief is not changed.', use: 'Run it to verify if your current model meets the requirements defined in the document without altering the brief.' },
      { label: 'Import to Brief', icon: 'Upload', action: 'docs:requirements:to-brief', tip: 'Put the requirements of the document into the Brief of the project, each citing the document. An agreed one whose limit changed goes back to proposed.', use: 'Use it to move requirements from a document into the project Brief, citing the source.' },
      { label: 'Open Brief', icon: 'ClipboardList', action: 'agentic:brief', tip: 'Go to the Brief in the Agentic workspace.', use: 'Select it to view the project requirements in the Agentic workspace, rather than importing them from a document.' },
    ] },
    { label: 'This document', commands: [
      { label: 'Next to review', icon: 'CheckCheck', action: 'docs:read:next', tip: 'Go to the next unit that was extracted and nobody has reviewed yet.', use: 'Use it to move to the next unreviewed unit of the open document.' },
      { label: 'Search all', icon: 'Search', action: 'docs:library:search', tip: 'Search every document of the project and the shared Standards; each hit names its document, anchor and line.' },
      { label: 'Print', icon: 'Printer', action: 'docs:read:print', tip: 'Print the page, or keep it as a PDF. A drawing makes its PDF, which keeps its true size.' },
      { label: 'Export', icon: 'FileDown', action: 'docs:read:export', tip: 'Download the saved document as PDF, Word, Markdown or HTML, with its values, tables and pictures.' },
      { label: 'Next revision', icon: 'FilePlus', action: 'docs:read:revise', tip: 'Make the next revision of the open document as a new draft beside it. The one it replaces is marked superseded when the new one is released.' },
    ] },
  ] },
  { id: 'doc_standards', label: 'Standards', panels: [
    { label: 'New', commands: [
      { label: 'Standard', icon: 'Landmark', action: 'docs:new:standard', tip: 'Start a standard: rules that hold for more than one product.' },
      { label: 'Specification', icon: 'ClipboardList', action: 'docs:new:specification', tip: 'Start a specification: what the product must achieve, checked against its model.' },
    ] },
    { label: 'Add', commands: [
      { label: 'Clause', icon: 'Heading', action: 'docs:add:clause', tip: 'A numbered clause with a paragraph, after the section of the line you chose.' },
      { label: 'Requirement', icon: 'ListChecks', action: 'docs:add:requirement', tip: 'A requirement with the next free anchor, after the line you chose. Write its limit in the code to have it checked.' },
      { label: 'Applies when', icon: 'Filter', action: 'docs:add:when', tip: 'Say when the chosen line holds: a sentence a person answers, or a comparison with the model.' },
      { label: 'Table', icon: 'Table2', action: 'docs:add:table', tip: 'A table with two columns and one row, after the line you chose.' },
    ] },
    { label: 'Requirements', commands: [
      { label: 'Check against model', caption: 'Check', icon: 'ShieldCheck', action: 'docs:requirements:check', tip: 'Judge the requirements of the document against its model with the harness evaluators. The Brief is not changed.' },
      { label: 'Import to Brief', icon: 'Upload', action: 'docs:requirements:to-brief', tip: 'Put the requirements of the document into the Brief of the project, each citing the document.' },
      { label: 'New revision', icon: 'Send', action: 'docs:requirements:publish', tip: 'Write the agreed Brief requirements that come from no document into the next revision of this specification.' },
    ] },
    { label: 'This document', commands: [
      { label: 'Next to review', icon: 'CheckCheck', action: 'docs:read:next', tip: 'Go to the next unit that was extracted and nobody has reviewed yet.', use: 'Use it to move to the next unreviewed unit of the open document.' },
      { label: 'Search all', icon: 'Search', action: 'docs:library:search', tip: 'Search every document of the project and the shared Standards; each hit names its document, anchor and line.' },
      { label: 'Print', icon: 'Printer', action: 'docs:read:print', tip: 'Print the page, or keep it as a PDF. A drawing makes its PDF, which keeps its true size.' },
      { label: 'Export', icon: 'FileDown', action: 'docs:read:export', tip: 'Download the saved document as PDF, Word, Markdown or HTML, with its values, tables and pictures.' },
      { label: 'Next revision', icon: 'FilePlus', action: 'docs:read:revise', tip: 'Make the next revision of the open document as a new draft beside it. The one it replaces is marked superseded when the new one is released.' },
    ] },
  ] },
  { id: 'drawing', label: 'Drawings', panels: [
    { label: 'Drawing', commands: [
      { label: 'New drawing', icon: 'DraftingCompass', action: 'drawing:new', tip: "A drawing of the open model: an MT file in the project's Documents/Drawings folder with the standard views, a title block and notes. Its sheet, scale and views are set in Inspect." },
      { label: 'Pipe isometrics', icon: 'Network', action: 'drawing:piping', tip: 'A piping isometric of every pipe line of the open model: lengths, welds, spool numbers, parts list and cut lengths, one drawing for each line.', use: 'Use it to make the shop drawings of pipe lines.' },
      { label: 'Save', icon: 'Save', action: 'drawing:save', tip: "Save the drawing's source (Ctrl S while the drawing is open)." },
      { label: 'Draw again', icon: 'RefreshCw', action: 'drawing:render', tip: 'Render the sheet again from the source, for example after the model changed.', use: 'Use it to refresh the drawing sheet after the source model changes.' },
      { label: 'Fit sheet', icon: 'Maximize', action: 'drawing:fit', tip: 'Zoom so the whole drawing sheet fits the view.' },
    ] },
    { label: 'Views', commands: [
      { label: 'Sheet and scale', icon: 'Settings2', action: 'drawing:sheet', tip: "The drawing's sheet size, scale, projection and tolerance, in the Inspect tab." },
      { label: 'Standard views', icon: 'LayoutGrid', action: 'drawing:standard', tip: 'Put the four usual views back: front, top, left and isometric. Sections and details stay.' },
      { label: 'Section', icon: 'Scissors', action: 'drawing:section', tip: 'Cut one of the views at a place you give, in the Inspect tab.' },
      { label: 'Detail', icon: 'CircleDot', action: 'drawing:detail', tip: 'Enlarge a small part of one of the views, in the Inspect tab.' },
    ] },
    { label: 'Annotate', commands: [
      { label: 'Size', icon: 'Ruler', action: 'drawing:add:dim', tip: 'Put a size on the sheet: click two corners or centres in one view.' },
      { label: 'Radius', icon: 'Radius', action: 'drawing:add:radius', tip: 'Put the radius of an arc on the sheet: click the arc.' },
      { label: 'Diameter', icon: 'Circle', action: 'drawing:add:diameter', tip: 'Put the diameter of a circle on the sheet: click the circle.' },
      { label: 'Chamfer', icon: 'Scaling', action: 'drawing:add:chamfer', tip: 'Put the size of a chamfer on the sheet, such as 1 x 45°: click the edge of the chamfer.' },
      { label: 'Datum letter', icon: 'Crosshair', action: 'drawing:add:datum', tip: 'Name a face A, B or C on this sheet.' },
      { label: 'Finish symbol', icon: 'Check', action: 'drawing:add:finish', tip: 'Say how smooth a face must be, on this sheet.' },
      { label: 'Tolerance frame', icon: 'Frame', action: 'drawing:add:gdt', tip: 'Say how flat, round or well placed a face must be, on this sheet.' },
      { label: 'Leader note', icon: 'Info', action: 'drawing:add:leader', tip: 'Write a note with an arrow to a place on the part.' },
      { label: 'Hole size', icon: 'CircleDot', action: 'drawing:add:hole', tip: 'Write the size and depth of a hole, read from the part: click the hole.' },
      { label: 'Edge symbol', icon: 'SquareDashed', action: 'drawing:add:edge', tip: 'Say how an edge is finished: a minus is material off, a plus is burr allowed.' },
      { label: 'Balloon', icon: 'Circle', action: 'drawing:add:balloon', tip: 'Put the parts list number of a part on the sheet: click the part.' },
    ] },
    { label: 'Export', commands: [
      { label: 'PDF', icon: 'Printer', action: 'drawing:pdf', tip: 'Download the saved drawing as a PDF, at true paper size.', use: 'Choose this to save a drawing as a PDF at true paper size, for a vector file in millimetres use SVG.' },
      { label: 'Size list', icon: 'ListOrdered', action: 'drawing:inspection', tip: 'Every size on the sheet with its number and limits, as CSV, for measuring the part.' },
      { label: 'Number sizes', icon: 'CircleDot', action: 'drawing:numbers', tip: 'Put the number of each size on the sheet, the same as in the size list. Click again to take them off.' },
      { label: 'SVG', icon: 'FileImage', action: 'drawing:svg', tip: 'Download the saved drawing as SVG, sized in millimetres.', use: 'Choose it to save the drawing as an SVG file sized in millimetres, instead of a PDF at true paper size.' },
      { label: 'DXF', icon: 'FileDown', action: 'drawing:dxf', tip: 'Download the saved drawing as DXF, for other CAD, laser and CNC software.' },
    ] },
    { label: 'Quick sheet', commands: [
      { label: 'Drawing sheet (PDF)', icon: 'FileDown', action: 'export:pdf', tip: 'An ISO drawing sheet for printing: first- or third-angle views with hidden lines and an isometric view, ISO 5457 border and zones, ISO 7200 title block, the largest standard scale that fits A4 or A3. Options in Preferences > Design > Drawing sheets.', use: 'Use it to generate a printable PDF of an ISO drawing sheet with standard views and title block.' },
      { label: 'Drawing sheet (SVG)', icon: 'FileImage', action: 'export:svg', tip: 'The same ISO drawing sheet as SVG, sized in millimetres.', use: 'Choose it when you need the ISO drawing sheet as an SVG file sized in millimetres, rather than a PDF for printing.' },
    ] },
    { label: 'Reports', commands: [
      { label: 'Bill of materials', icon: 'ClipboardList', action: 'inspect:bom', tip: 'Every part of the model with its size, volume, material and mass, grouped by what is the same: the list to order or make from.' },
      { label: 'Export bill (CSV)', icon: 'FileSpreadsheet', action: 'export:bom', tip: 'Download the bill of materials as a CSV file for a spreadsheet: part, size, volume, material, mass.', use: 'Use it to download the bill of materials as a CSV file for a spreadsheet, containing part, size, volume, material, and mass.' },
    ] },
  ] },
  { id: 'doc_reports', label: 'Reports', panels: [
    { label: 'New', commands: [
      { label: 'Report', icon: 'ScrollText', action: 'docs:new:report', tip: 'Start a report: what was tested, how, and the results. About a model, it names the part with its mass, material and newest shot.' },
      { label: 'Test plan', icon: 'ListChecks', action: 'docs:new:testplan', tip: 'Start a test plan: the setup, the steps and what makes the test pass.' },
      { label: 'Inspection report', caption: 'Inspection', icon: 'Ruler', action: 'docs:new:inspection', tip: 'Start an inspection report: each size of the first part made, measured against the drawing.' },
      { label: 'Design review', icon: 'MessageSquare', action: 'docs:new:review', tip: 'Start a design review: what was reviewed, what was found, and the decision.' },
    ] },
    { label: 'Add', commands: [
      { label: 'Numbered section', icon: 'Heading', action: 'docs:add:section', tip: 'A numbered section with a paragraph, after the section of the line you chose.' },
      { label: 'Measured value', icon: 'Gauge', action: 'docs:add:value', tip: 'A measured value with the next free anchor. Say in the code which limit it verifies.' },
      { label: 'Table', icon: 'Table2', action: 'docs:add:table', tip: 'A table with two columns and one row, after the line you chose.' },
      { label: 'Figure', icon: 'Image', action: 'docs:add:figure', tip: 'A figure with its caption and the picture it shows, from the Figures folder beside the document.' },
    ] },
    { label: 'This document', commands: [
      { label: 'Next to review', icon: 'CheckCheck', action: 'docs:read:next', tip: 'Go to the next unit that was extracted and nobody has reviewed yet.', use: 'Use it to move to the next unreviewed unit of the open document.' },
      { label: 'Search all', icon: 'Search', action: 'docs:library:search', tip: 'Search every document of the project and the shared Standards; each hit names its document, anchor and line.' },
      { label: 'Print', icon: 'Printer', action: 'docs:read:print', tip: 'Print the page, or keep it as a PDF. A drawing makes its PDF, which keeps its true size.' },
      { label: 'Export', icon: 'FileDown', action: 'docs:read:export', tip: 'Download the saved document as PDF, Word, Markdown or HTML, with its values, tables and pictures.' },
      { label: 'Next revision', icon: 'FilePlus', action: 'docs:read:revise', tip: 'Make the next revision of the open document as a new draft beside it. The one it replaces is marked superseded when the new one is released.' },
    ] },
  ] },
  { id: 'doc_changes', label: 'Changes', panels: [
    { label: 'New', commands: [
      { label: 'Change order', icon: 'FilePen', action: 'docs:new:change', tip: 'Start a change order: what changes, who decided it and from when.' },
    ] },
    { label: 'Add', commands: [
      { label: 'Decision', icon: 'Gavel', action: 'docs:add:decision', tip: 'A decision of the change board: where it applies, who decided, when it was signed and when it takes effect.' },
      { label: 'New limit', icon: 'Ruler', action: 'docs:add:limit', tip: 'A decision that sets a new limit, with where it applies and from when.' },
      { label: 'From serial or date', icon: 'CalendarClock', action: 'docs:add:from', tip: 'Say from which serial the chosen line holds, or, on a decision, the day it takes effect.' },
    ] },
    { label: 'This document', commands: [
      { label: 'Next to review', icon: 'CheckCheck', action: 'docs:read:next', tip: 'Go to the next unit that was extracted and nobody has reviewed yet.', use: 'Use it to move to the next unreviewed unit of the open document.' },
      { label: 'Search all', icon: 'Search', action: 'docs:library:search', tip: 'Search every document of the project and the shared Standards; each hit names its document, anchor and line.' },
      { label: 'Print', icon: 'Printer', action: 'docs:read:print', tip: 'Print the page, or keep it as a PDF. A drawing makes its PDF, which keeps its true size.' },
      { label: 'Export', icon: 'FileDown', action: 'docs:read:export', tip: 'Download the saved document as PDF, Word, Markdown or HTML, with its values, tables and pictures.' },
      { label: 'Next revision', icon: 'FilePlus', action: 'docs:read:revise', tip: 'Make the next revision of the open document as a new draft beside it. The one it replaces is marked superseded when the new one is released.' },
    ] },
  ] },
  { id: 'doc_messages', label: 'Messages', panels: [
    { label: 'New', commands: [
      { label: 'Email', icon: 'Mail', action: 'docs:new:email', tip: 'Start an email thread by hand. An email file comes in through Import file, in the All tab.' },
      { label: 'Note', icon: 'NotebookPen', action: 'docs:new:note', tip: 'Start a note, on notebook paper.' },
    ] },
    { label: 'Add', commands: [
      { label: 'Answer', icon: 'Reply', action: 'docs:add:answer', tip: 'An answer to the last message: sender and receiver swapped, Re: before the subject.' },
      { label: 'Proposal', icon: 'MessageSquare', action: 'docs:add:proposal', tip: 'A proposal in the chosen message, quoting it. A mail can only propose: the decision itself belongs in a change order.' },
      { label: 'Attachment', icon: 'Paperclip', action: 'docs:add:attachment', tip: 'Name a file the message came with. The file itself is brought in with Import file.' },
    ] },
    { label: 'This document', commands: [
      { label: 'Next to review', icon: 'CheckCheck', action: 'docs:read:next', tip: 'Go to the next unit that was extracted and nobody has reviewed yet.', use: 'Use it to move to the next unreviewed unit of the open document.' },
      { label: 'Search all', icon: 'Search', action: 'docs:library:search', tip: 'Search every document of the project and the shared Standards; each hit names its document, anchor and line.' },
      { label: 'Print', icon: 'Printer', action: 'docs:read:print', tip: 'Print the page, or keep it as a PDF. A drawing makes its PDF, which keeps its true size.' },
      { label: 'Export', icon: 'FileDown', action: 'docs:read:export', tip: 'Download the saved document as PDF, Word, Markdown or HTML, with its values, tables and pictures.' },
      { label: 'Next revision', icon: 'FilePlus', action: 'docs:read:revise', tip: 'Make the next revision of the open document as a new draft beside it. The one it replaces is marked superseded when the new one is released.' },
    ] },
  ] },
  { id: 'doc_manuals', label: 'Manuals and lists', panels: [
    { label: 'New', commands: [
      { label: 'Manual', icon: 'BookOpen', action: 'docs:new:manual', tip: 'Start a manual: steps to follow.' },
      { label: 'List', icon: 'Table2', action: 'docs:new:list', tip: 'Start a list: a table of items or values.' },
      { label: 'FMEA', icon: 'TriangleAlert', action: 'docs:new:fmea', tip: 'Start an FMEA: how the design can fail, what that does, and what prevents or finds it.' },
      { label: 'Datasheet', icon: 'FileSpreadsheet', action: 'docs:new:datasheet', tip: 'Start a datasheet: the properties of a part, as a supplier states them.' },
    ] },
    { label: 'Add', commands: [
      { label: 'Step', icon: 'Footprints', action: 'docs:add:step', tip: 'The next step of the chosen procedure.' },
      { label: 'Warning', icon: 'TriangleAlert', action: 'docs:add:warning', tip: 'A warning, after the line you chose.' },
      { label: 'Row', icon: 'Rows3', action: 'docs:add:row', tip: 'An empty row at the end of the chosen table.' },
      { label: 'Column', icon: 'Columns3', action: 'docs:add:column', tip: 'An empty column at the end of the chosen table, in every row.' },
    ] },
    { label: 'This document', commands: [
      { label: 'Next to review', icon: 'CheckCheck', action: 'docs:read:next', tip: 'Go to the next unit that was extracted and nobody has reviewed yet.', use: 'Use it to move to the next unreviewed unit of the open document.' },
      { label: 'Search all', icon: 'Search', action: 'docs:library:search', tip: 'Search every document of the project and the shared Standards; each hit names its document, anchor and line.' },
      { label: 'Print', icon: 'Printer', action: 'docs:read:print', tip: 'Print the page, or keep it as a PDF. A drawing makes its PDF, which keeps its true size.' },
      { label: 'Export', icon: 'FileDown', action: 'docs:read:export', tip: 'Download the saved document as PDF, Word, Markdown or HTML, with its values, tables and pictures.' },
      { label: 'Next revision', icon: 'FilePlus', action: 'docs:read:revise', tip: 'Make the next revision of the open document as a new draft beside it. The one it replaces is marked superseded when the new one is released.' },
    ] },
  ] },
  { id: 'doc_presentations', label: 'Presentations', panels: [
    { label: 'Shots', commands: [
      { label: 'Render shots', icon: 'Aperture', action: 'render:open', tip: 'Open the Render panel over the 3D view: choose a look (Realistic, X-ray, Highlight, Flat) and a camera, and keep them as shots.', use: 'Use it to make or change the shots of the open model; their pictures are rendered in the 3D view.' },
      { label: 'Read again', icon: 'RefreshCw', action: 'docs:presentations:refresh', tip: 'Read the shot lists and their pictures again, for example after Render all.' },
    ] },
  ] },
  { id: 'learn', label: 'Learn', panels: [
    { label: 'Tutorials', commands: [
      { label: 'Tutorials', icon: 'GraduationCap', action: 'learn:home', tip: 'Step-by-step tutorials in a panel beside the model: the fuselage course (views, files, the MT language) and workshops on sketching, drilling, pipes, welding, sheet metal and moulding.', use: 'Use it to follow the fuselage course or a workshop on one set of tools, step by step beside the model.' },
      { label: 'A tour', icon: 'Compass', action: 'learn:t0', tip: 'Tutorial 0: explore a finished fuselage in every view. Nothing to build yet.', use: 'Use it to explore a finished fuselage in every view before building anything, for step-by-step building use Tutorials.' },
      { label: 'GitHub', icon: 'GitBranch', action: 'learn:git', tip: 'Before you log out: push this folder to your own GitHub repository.', use: 'Click it to push your current folder to your own GitHub repository before you log out.' },
    ] },
    { label: 'Study', commands: [
      { label: 'Knowledge graph', icon: 'Network', action: 'app:knowledge', tip: 'See how the model, its modules and the library connect.', use: 'Use it to see how the model, its modules and the library connect.' },
      { label: 'Start page', icon: 'Home', action: 'app:start', tip: 'Samples to open, recent models and ways to start.', use: 'Open it when you need to find a sample to start from or see your recent models.' },
      { label: 'Model library', icon: 'Library', action: 'app:library', tip: 'Show or hide the Model Library: your projects, the samples and the standard library.', use: 'Use it to access your saved projects, samples, or the standard library, rather than viewing recent files on the Start page.' },
    ] },
    { label: 'Reference', commands: [
      { label: 'Shortcuts', icon: 'Keyboard', action: 'shortcuts', tip: 'Every keyboard shortcut, searchable, and where to change them.' },
      { label: 'Command search', icon: 'Search', action: 'app:palette', tip: 'Find any command, or type a command id with JSON values (Ctrl+K).', use: 'Use it to find any command or type a command ID with JSON values, rather than looking up keyboard shortcuts.' },
    ] },
  ] },
  // Analysis (2026-12-24): will it hold, and how warm does it get? One state of the model, worked out. Strength keeps the id of the old Statics tab,
  // so saved ribbon choices hold. Mass is in Measure, Parameters in Review > Manage (and Design > Solid), Sweep in Review > What if.
  { id: 'sim_statics', label: 'Strength', panels: [
    { label: 'Strength', columns: 6, commands: [
      { label: 'Solid stress', icon: 'Box', action: 'solid:check', tip: 'Stress, movement and natural frequency of solid parts under supports and loads on their faces, by finite elements: quickly on small cubes, or on a mesh fitted to the exact shape.', use: 'Use it on a solid part (a bracket, a plate, a shaft): pick the faces it is held by and the faces the load is on, then run.' },
      { label: 'Bending and yielding', icon: 'Spline', action: 'large:check', tip: 'Bends a solid part as far as the load takes it, puts the load on in steps and takes it off again: where the metal yields, movement against load, and the shape that stays. One solid part, no contact. With only a yield strength known, the metal does not harden.', use: 'Use it when a part bends visibly or Solid stress says it yields: pick the faces it is held by and the faces the load is on, then run. It takes minutes and needs Gmsh and CalculiX.' },
      { label: 'Buckling', icon: 'FoldVertical', action: 'buckling:check', tip: 'How many times this load a solid part can take before it suddenly folds, the shapes it folds to, and whether it yields first. One solid part, no contact. Real parts fold below this ideal load.', use: 'Use it on a slender or thin part that is pressed: pick the faces it is held by and the faces the load is on, then run. For a frame of members use Frame check. It needs Gmsh and CalculiX.' },
      { label: 'Frame check', icon: 'Activity', action: 'frame:check', tip: 'Supports and loads on a weldment frame: stress in each member, how far it bends, and the load that would buckle it, drawn on the model.', use: 'Use it on a frame of weldment members to see whether it holds a load: pick supports and loads, check Ready to run?, then run.' },
      { label: 'Fatigue', icon: 'Repeat', action: 'fatigue:check', tip: 'How long a part lasts under a load that repeats: Solid stress with the load going from nothing to full and back (or one way then the other), by the stress-life curve and the Goodman line. Frame check has the same option.', use: 'Use it on a part loaded again and again (a pedal crank, a bracket on a vibrating machine): set the cycles it must last, then run.' },
    ] },
  ] },
  { id: 'an_thermal', label: 'Thermal', panels: [
    { label: 'Heat', commands: [
      { label: 'Temperature', icon: 'Sun', action: 'thermal:check', tip: 'Steady temperatures in solid parts: faces held at a temperature, heat put in, cooling to the air, by conduction on a mesh of small cubes.', use: 'Use it on a part that gets warm (a heat sink, a motor mount, a housing): hold a face at a temperature or cool it to the air, add the heat, then run.' },
      { label: 'Heat over time', icon: 'Timer', action: 'heat-over-time:check', tip: 'How one solid part warms up or cools down over time: the temperature of the hottest, the coldest and a picked point, the colours played over time, and how long until a point reaches a temperature. One material, no radiation, no contact, no stress.', use: 'Use it to see how long a part takes to get warm or cool down: pick the heat as in Temperature, give the start temperature and the time, pick a point to follow, then run. It needs Gmsh and CalculiX, and a specific heat in the material library.' },
      { label: 'Thermal stress', icon: 'Flame', action: 'thermal-stress:check', tip: 'Steady temperatures in one solid part, then how much it moves and how much stress comes from its expansion, with loads if you want. It tells the stress from heat and from loads apart. One material, no heating up over time, no radiation, no contact.', use: 'Use it on a part that is held and gets warm or cold: pick the faces that hold it and the heat, give the temperature at which it is free of stress, then run. It needs Gmsh and CalculiX, and an expansion coefficient in the material library.' },
    ] },
  ] },
  // Simulation: what the model does over time, with general tools only: a model to try them on is opened from the library, not from a button.
  // Kinematics (2026-12-24) is how it moves, with no mass and no force: by hand (tryit/TryItPanel.jsx, only the picture moves), over time
  // (motion/KinematicsPanel.jsx, the model rebuilt at each frame) and what runs into what. Dynamics is what mass and forces do: the open model as
  // rigid bodies on joints, stepped by MuJoCo on the server (mtstudio/motion); the joints are found from its own angle and length parameters.
  // `optional` names the setting that shows a group (off by default; the + after the tabs, or Preferences > Layout): Flight throws the open model
  // as a glider (mtstudio/flight/glide.py), and is of use to few models.
  { id: 'sim_kinematics', label: 'Kinematics', panels: [
    { label: 'By hand', commands: [
      { label: 'Live explode', icon: 'Boxes', action: 'motion:try:explode', tip: 'Take the open model apart with one slider while you turn the view: first its sub-assemblies, then their parts. It needs no mates and no saved view, and the model file does not change.', use: 'Use it to look inside an assembly; for a saved exploded view with its own steps, use Exploded views in Assemble.' },
      { label: 'Move the parts', icon: 'Hand', action: 'motion:try:move', tip: 'Move the product by hand: drag a part or a slider and it follows at once, within its limits. Movements are found from the angles and lengths that place parts.', use: 'Use it to try how a product moves; for torque, use Sweep a joint, and for parts that run into each other, Clashes.' },
      { label: 'Put back', icon: 'RotateCcw', action: 'motion:try:reset', tip: 'Put every part back where the model has it.' },
    ] },
    { label: 'Over time', commands: [
      { label: 'Graphs', icon: 'ChartLine', action: 'motion:graphs', tip: 'Position, speed and acceleration over time while a joint moves out and back, or several joints follow a timeline: of the driven joint, of a point you pick, or of how a part turns. Save the numbers as CSV.', use: 'Use it to see how fast a part of a mechanism goes; for the torque it takes, use Sweep a joint in Dynamics.' },
      { label: 'Traced path', icon: 'Spline', action: 'motion:path', tip: 'Pick a point on a part and see the line it draws in the 3D view while the joints move, with how far and how fast it goes.', use: 'Use it to see where a point of a mechanism goes, for example the end of an arm or a link.' },
      { label: 'Swept space', icon: 'Box', action: 'motion:swept', tip: 'The space one part covers over the motion, shown as a see-through shape, with its volume and the parts it runs into, also between two frames.', use: 'Use it to see how much room a moving part needs; to test every joint and every part at once, use Clashes.' },
    ] },
    { label: 'Interference', commands: [
      { label: 'Clashes', group: 'Interference', kind: 'Across the range of every joint', icon: 'Crosshair', action: 'motion:clashes', tip: 'Rebuild the saved model with every joint at points across its range and list what runs into what: moving parts and cables against the rest, screw threads and chain on teeth left out, and any pose the model cannot be built in.', use: 'Use it to find interference anywhere in the motion of a mechanism, for example cables or a fork through the frame as the bars turn.' },
      { label: 'Part contact', group: 'Interference', kind: 'One joint, frame by frame', icon: 'Combine', action: 'parameters:study', tip: 'Drive one joint and see which parts touch or run into each other at each frame, every touch and overlap listed, and scrub the frames in 3D (exact shapes; the MuJoCo runs still collide with the floor only).', use: 'Use it to check which parts touch or collide during a joint\'s motion, unlike Drop which tests static stability.' },
    ] },
  ] },
  { id: 'sim_motion', label: 'Dynamics', panels: [
    { label: 'Study', commands: [
      { label: 'Drop', icon: 'ArrowDownToLine', action: 'motion:drop', tip: 'Let the open model go just above a floor with its joints free: does it stand, roll or fall over, and how hard does it land?', use: 'Use it to test if a model stands, rolls, or falls when dropped onto a floor.' },
      { label: 'Sweep a joint', icon: 'RotateCw', action: 'motion:sweep', tip: 'Hold the base and drive one joint across its range: the torque each joint needs while it moves and when it is held still.', use: 'Use it to find the torque each joint needs while moving or held still, for contact checks use Part contact.' },
      { label: 'Motor', icon: 'Gauge', action: 'motion:motors', tip: 'Drive one joint with a motor at a speed and a torque limit: does it get there, how much torque does it give, and which parts touch on the way.', use: 'Use it to see whether a motor of a given torque can move a joint; for the torque a joint needs, use Sweep a joint.' },
      { label: 'Mass and balance', icon: 'Weight', action: 'inspect:properties', tip: 'Mass, centre of mass, size and moments of inertia of the model or a selected part.' },
    ] },
    { label: 'Forces', commands: [
      { label: 'Joint forces', icon: 'Activity', action: 'motion:forces', tip: 'The full force and torque each joint carries over time, in the directions of the world or of the joint, with the largest value and its time, and the torque and power of the motors. Save the numbers as CSV.', use: 'Use it to size a pin, a bearing or a motor; for the torque to hold each joint still, use Sweep a joint.' },
      { label: 'Loads', icon: 'ArrowDownToLine', action: 'motion:loads', tip: 'Put a force or a torque on a point you pick, all the time or for a span of time, in a fixed direction or turning with the part. Then run Joint forces.', use: 'Use it for what pushes on a mechanism from outside: a hand, a weight, a cutting force.' },
      { label: 'Springs and dampers', icon: 'Spline', action: 'motion:springs', tip: 'Put a spring or a damper between two points you pick, or in a joint, and friction in a joint. You give the values: what is left empty is zero.', use: 'Use it for a mechanism that is held, returned or slowed by a spring or a damper.' },
    ] },
    { label: 'Flight', optional: 'layout.tool.flight', commands: [
      { label: 'Play flight', icon: 'Play', action: 'flight:play', tip: 'Throw the open model and watch it fly in the 3D view: set the throw speed and angle and how far the trailing edge is bent up.', use: 'Use it to visualize how the open model flies, adjusting throw speed, angle, and trailing edge bend.' },
      { label: 'Turns', icon: 'RotateCw', planned: true, tip: 'Roll and yaw, so a bent wing tip makes the plane turn. Planned.' },
      { label: 'Longest glide', icon: 'Target', planned: true, tip: 'Hand the flight distance to Optimise, to search for the best span, clip position and throw. Planned.' },
    ] },
  ] },
  // Production (Production audit 2026-12-18, P1): getting the model made. Prepare sets the shop and batch and shows what it costs and the route;
  // Cut holds the sheet and frame outputs, Machine the milling and laser files, Print the 3D print files. Review > Make keeps the same outputs.
  // Build (2026-12-24): the whole product in one table, before the outputs by stage
  { id: 'prod_build', label: 'Build', panels: [
    { label: 'Product', commands: [
      { label: 'Product table', icon: 'Table2', action: 'make:build', tip: 'Every different part of the product: how many, made or bought, its material, how it is made and what it is cut from. A part with no clear process asks you to choose.', use: 'Start here when you want to make a product: see what to make, what to buy and what is still open.' },
      { label: 'Shopping list', icon: 'ShoppingCart', action: 'make:preview', target: { format: 'buy', from: 'build' }, tip: 'What to buy for the batch: sheets, bars, blocks, material and bought parts. The stock sizes are compared, and the one that buys the least material is on the list.', use: 'Use it before you order: check how full each sheet is and which sizes were compared.' },
      { label: 'Work steps', icon: 'ListChecks', action: 'make:steps', tip: 'What to do, in order, and with which tools: first each part made, then how the parts go together, with the screws and welds of the model. Move a step up or down to change the order.', use: 'Use it to make the first one, or to write a work instruction. Where the model does not say how a part is held, the step says so.' },
      { label: 'Shop and batch', icon: 'Factory', action: 'make:shop', tip: 'The shop and how many products are made: the counts, sheets and bars are for them.' },
    ] },
  ] },
  { id: 'prod_prepare', label: 'Prepare', panels: [
    { label: 'Shop', commands: [
      { label: 'Shop and batch', icon: 'Factory', action: 'make:shop', tip: 'The shop (rates, kerf, sheet and bar sizes) and how many products are made: the cost, nest, cut plan, route and G-code are for them.' },
      { label: 'Shop profiles', icon: 'TableProperties', action: 'rules:shop', tip: 'The shops\' rates and sizes (User Library/Specs/shop.json): add your own, or change one.' },
    ] },
    { label: 'Plan', commands: [
      { label: 'Preview', icon: 'ScanSearch', action: 'make:preview', tip: 'See an output in the app before you save it: a cost, route, check or list as a table, a nest or decal sheet as a picture, G-code as its toolpath.' },
      { label: 'Cost', icon: 'Calculator', action: 'make:preview', target: { format: 'cost' }, tip: 'What each part costs to make by its process, for the shop and batch, shown as a table you can save.' },
      { label: 'Route', icon: 'ListOrdered', action: 'make:preview', target: { format: 'route' }, tip: 'The operations that make each part, in order, with the work centre and a time: the traveller for the shop floor.' },
      { label: 'Work orders', icon: 'CalendarClock', action: 'make:preview', target: { format: 'workorders' }, tip: 'One work order per part and one for the product, each operation planned on its work centre in the shop\'s shift: who waits for what, and when the batch is done.' },
      { label: 'Traveller', icon: 'Printer', action: 'export:traveller', tip: 'A page per work order to print and send with the parts: operations, planned times and boxes to sign each one off.' },
      { label: 'Fabrication drawing', icon: 'FileImage', action: 'make:fabdrawing', tip: 'A fabrication drawing of the model, opened in Documents: views, balloons, bill of materials, cut list, welds and flat patterns, to edit, revise and release.' },
      { label: 'Bill of materials', icon: 'ClipboardList', action: 'inspect:bom', tip: 'Every part with its size, material and mass, grouped by what is the same.' },
      { label: 'Footprint', icon: 'Leaf', action: 'make:preview', target: { format: 'lca' }, tip: 'kg CO2e of making the material of each part, from the materials library; parts with no material are named.' },
    ] },
    { label: 'Check', commands: [
      { label: 'Shop check', icon: 'ShieldCheck', action: 'make:preview', target: { format: 'shopcheck' }, tip: 'Every check that applies, with what fails (cannot be made as it is) and what warns (costly or risky), and the parts with no material.' },
      { label: 'Mould check', icon: 'Scan', action: 'make:preview', target: { format: 'moldcheck' }, tip: 'Plastic parts: wall, draft, undercuts, sink, ribs, gate and flow length, parting line and cycle time.' },
      { label: 'Radius check', icon: 'Radius', action: 'make:preview', target: { format: 'radiuscheck' }, tip: 'The smallest radius of every part and each bend\'s inside radius against its thickness.' },
    ] },
  ] },
  { id: 'prod_cut', label: 'Cut', panels: [
    { label: 'Sheet', commands: [
      { label: 'Flat pattern DXF', icon: 'FileDown', action: 'export:dxf', tip: 'Every sheet-metal part laid flat as a DXF in millimetres, on the shop\'s layer names.' },
      { label: 'Laser kerf DXF', icon: 'FileDown', action: 'export:kerfdxf', tip: 'Flat patterns as cut paths with the shop\'s kerf taken off.' },
      { label: 'Nest', icon: 'Grid2x2', action: 'make:preview', target: { format: 'nest' }, tip: 'The batch\'s flat patterns packed onto the shop\'s stock sheets, shown before you save it.' },
      { label: 'Sheet cut list', icon: 'TableProperties', action: 'make:preview', target: { format: 'sheetlist' }, tip: 'Each sheet part: blank size, cut length, pierces, bends, flat area and mass.' },
      { label: 'Bend table', icon: 'TableProperties', action: 'make:preview', target: { format: 'bends' }, tip: 'Each bend: direction, angle, radius, allowance and deduction.' },
    ] },
    { label: 'Frame', commands: [
      { label: 'Cut list', icon: 'TableProperties', action: 'make:preview', target: { format: 'cutlist' }, tip: 'Frame members: stock, cut length, end cuts, quantity and mass.' },
      { label: 'Cut plan', icon: 'Scissors', action: 'make:preview', target: { format: 'cutplan' }, tip: 'The bars to buy for the batch: the cuts on each bar, the saw kerf and what is left.' },
      { label: 'Weld table', icon: 'ClipboardList', action: 'make:preview', target: { format: 'weldtable' }, tip: 'Every weld bead: size, length, process and quantity.' },
    ] },
    // Forming: dieless sheet folding (after Kheirandish, Jonsson and Tarkian, Production Engineering 20:37, 2026), shown when it is turned on
    { label: 'Forming', optional: 'layout.tool.forming', commands: [
      { label: 'Time steps', icon: 'Timer', action: 'forming:predict', tip: 'The five snapshots t = 0, 0.1, 1, 2, 3 s of the forming run: see the sheet at each.', use: 'Use it to inspect the sheet geometry at specific instants (0, 0.1, 1, 2, 3 s) during the forming run.' },
      { label: 'Sample speeds', icon: 'Dices', action: 'forming:study', tip: 'Spread cases over the cone speeds (Latin hypercube; the paper uses 75) and run the stand-in simulator on each.', use: 'Use it to generate training data by sampling cone speeds and running the stand-in simulator on each case.' },
      { label: 'Random forest', icon: 'TreeDeciduous', action: 'forming:study', tip: 'Train a random forest from node position, time and cone speeds to the X, Y, Z displacement.', use: 'Train a random forest from node position, time and cone speeds to predict X, Y, Z displacement.' },
      { label: 'Predict shape', icon: 'ChartLine', action: 'forming:predict', tip: 'Move the cone speeds and see the predicted sheet at any time step, in milliseconds.', use: 'Use it to see the predicted sheet shape at any time step while adjusting cone speeds.' },
      { label: 'Compare', icon: 'ChartScatter', action: 'forming:compare', tip: 'Predicted against simulated displacement for cases the forest never saw.', use: 'Use it to check how well the model predicts displacement for cases the forest never saw.' },
      { label: 'Accuracy', icon: 'Gauge', action: 'forming:accuracy', tip: 'Normalised RMSE per direction and time step, and which inputs the forest relies on.', use: 'Check the normalised RMSE per direction and time step to see which inputs the forest relies on.' },
      { label: 'FEM results', icon: 'Database', planned: true, tip: 'Load nodal displacements from LS-DYNA runs instead of the stand-in simulator. Planned.' },
    ] },
  ] },
  { id: 'prod_machine', label: 'Machine', panels: [
    { label: 'Milling', commands: [
      { label: 'Milling options', icon: 'Settings2', action: 'make:cam', tip: 'Machine (post), tool, spindle, steps, feeds and holding tabs, with the toolpath drawn before you save it.' },
      { label: 'Milling G-code', icon: 'Cog', action: 'export:camgcode', tip: '2.5D milling G-code of the solid parts with the Milling options.' },
      { label: 'Stock size', icon: 'Ruler', class: 'Geometry.Operations.StockSize', tip: 'Click the part, then choose the box and any extra on every side; you get its raw stock.' },
    ] },
  ] },
  { id: 'prod_print', label: 'Print', panels: [
    { label: '3D print', commands: [
      { label: '3D print', icon: 'Printer', action: 'make:print', tip: 'The print file of the solid parts (flat patterns left out), the material and a rough time, then STL, 3MF or the slicer.' },
      { label: 'Print check', icon: 'Scan', action: 'inspect:print-check', tip: 'What needs support, what lies on the bed, which walls are too thin, and a better way up.' },
      { label: 'Send to slicer', icon: 'Send', action: 'make:slicer', tip: 'Open the model as 3MF or STL in the slicer on this machine; downloads it when none is found.' },
      { label: '3MF', icon: 'Download', action: 'export:3mf', tip: 'The solid parts as 3MF: millimetres, a part per object, colours per face.' },
    ] },
  ] },
  // Production > Decals: logos, labels and text printed on faces, and the list the print shop needs.
  { id: 'prod_decals', label: 'Decals', context: ['Geometry.Decals.SurfaceDecal', 'Geometry.Decals.FaceCanvas'], panels: [
    { label: 'Artwork', commands: [
      { label: 'Decal', icon: 'Stamp', class: 'Geometry.Decals.SurfaceDecal', tip: 'Print a logo, label or text on a face: pick a point on the face, then give text:... or an image from the library, and the printed size. The body does not change.' },
      { label: 'Picture plane', icon: 'FileImage', class: 'Geometry.Decals.PicturePlane', tip: 'Choose a photo or drawing, the side it was taken from and its real width. It stands faded in the 3D view; add one each for front, side and top.', use: 'Model a product between pictures of more than one side.' },
      { label: 'Face canvas', icon: 'FileImage', class: 'Geometry.Decals.FaceCanvas', tip: 'Lay a picture from the library on a face to model over (a canvas outside a sketch): drawn faded on the face, never printed or listed as a decal.' },
    ] },
    { label: 'Output', commands: [
      { label: 'Artwork sheet', icon: 'FileImage', action: 'export:decalsheet', tip: 'Every decal\'s artwork at its printed size on one SVG sheet (1 unit = 1 mm), with its part, size, colours and print method.' },
      { label: 'Decal list', icon: 'ClipboardList', action: 'export:decals', tip: 'Every decal as CSV for the print shop: part, artwork, printed size, place on the part and rotation.', use: 'Use it to export a CSV of all decals with their part, artwork, size, placement, and rotation for the print shop.' },
    ] },
  ] },
  // Production > Packaging: container design for packaging-free and reusable systems (after Jimenez Romanillos et al., 2024-2026, Linkoping:
  // consumers need standard sizes that fit a portion, low effort to carry and refill, and an LCA before any intervention is pushed).
  { id: 'prod_packaging', label: 'Packaging', panels: [
    { label: 'Container', commands: [
      { label: 'Parameters', icon: 'FunctionSquare', action: 'parameters', tip: 'Container size, wall thickness, lid and material: the dimensions that set capacity and mass.' },
      { label: 'Sizes', icon: 'TableProperties', action: 'parameters:configurations', tip: 'Save the standard sizes of one container (for example small, medium, large) and apply them by name.', use: 'Use it to save and apply standard container sizes by name, for a range of sizes use Sweep sizes.' },
      { label: 'Sweep sizes', icon: 'Waves', action: 'parameters:sweep', tip: 'Rebuild across a size range and report which sizes fail.', use: 'Use it to test a container design across a range of sizes and identify which ones fail, rather than saving specific named sizes.' },
    ] },
    { label: 'Check', commands: [
      { label: 'Mass and volume', icon: 'Weight', action: 'inspect:properties', tip: 'Empty mass and material volume of the container, to compare against what it holds.', use: 'Check the empty mass and material volume of a container to compare against what it holds.' },
      { label: 'Lid and fit', icon: 'Scan', action: 'inspect:interference', tip: 'Find parts that overlap or sit closer than a clearance, such as a lid on its body or a stack of containers.', use: 'Check if a lid overlaps its body or sits closer than a set clearance.' },
    ] },
    { label: 'Use', commands: [
      { label: 'Capacity', icon: 'Package', action: 'packaging:container', target: { focus: 'capacity' }, tip: 'How much the container holds, from its shape less its material, with its outside size.' },
      { label: 'Portion fit', icon: 'Boxes', action: 'packaging:container', target: { focus: 'portions' }, tip: 'Give the portions people buy (ml): which fit, and how full each leaves the container.' },
      { label: 'Stacking', icon: 'Layers', action: 'packaging:container', target: { focus: 'stacking' }, tip: 'How many containers go on a pallet, upright, in the better of the two turns, nesting if they nest.' },
      { label: 'Reuse cycles', icon: 'Repeat', action: 'packaging:lca', tip: 'How many uses until the reusable container beats single-use packaging: the LCA with its pay-back.' },
    ] },
    // LCA: Jimenez Romanillos et al. find packaging-free shopping is not automatically greener; trip distance, reuse count and food waste decide it.
    { label: 'LCA', commands: [
      { label: 'LCA', icon: 'Scale', action: 'packaging:lca', tip: 'Screening footprint per use from the model\'s mass and material: reusable container against single-use, with reuse count, washing, trip distance and food waste. Shows when reuse pays back.', use: 'Use it to compare the environmental footprint of reusable versus single-use packaging, showing when reuse pays back.' },
    ] },
  ] },
  // Robotics (redesigned 2026-12-19, docs/audits/ROBOTICS_AUDIT_2026-12-19.md): nine tabs, one for each kind of robot work. Every `robot:<page>` button
  // opens a page of the Robotics panel (robotics/RoboticsPanel.jsx) on the open model; the server side is mtstudio/robotics. The panel moves the
  // picture only. The Parameters group keeps the tools that change the model itself.
  { id: 'robo_robot', label: 'Robot', panels: [
    { label: 'Set up', columns: 6, commands: [
      { label: 'Overview', icon: 'Bot', action: 'robot:overview', tip: 'What the open model is as a robot: its joints with their ranges, its arms and reach, its mass, and what is saved for it.' },
      { label: 'Tool point', icon: 'Crosshair', action: 'robot:tool', tip: 'Where the tool does its work, measured from the end of the arm, and the payload it carries.' },
      { label: 'Joint limits', icon: 'Gauge', action: 'robot:limits', tip: 'How fast each joint may turn, how hard it may speed up and how much load its drive takes.' },
      { label: 'Scene', icon: 'Boxes', action: 'robot:scene', tip: 'The floor and the things around the robot: tables, fixtures and parts to pick up. Paths go around them.' },
      { label: 'Collision pairs', icon: 'Combine', action: 'robot:pairs', tip: 'Which parts are checked against each other, and which pairs are left out because they always touch.' },
    ] },
    { label: 'Bring in', commands: [
      { label: 'Import robot', icon: 'FileInput', action: 'robot:import', tip: 'Bring a robot in from a URDF or MuJoCo file as an MT model with the same links, joints and stops.' },
      { label: 'UR10e', icon: 'Cog', action: 'robot:example:ur10e', tip: 'Open the UR10e six-axis arm from the library: 1300 mm reach, 12.5 kg payload.' },
      { label: 'YuMi', icon: 'Hand', action: 'robot:example:yumi', tip: 'Open the two-arm YuMi from the library: seven joints in each arm.' },
    ] },
    { label: 'Check', commands: [
      { label: 'Interference', icon: 'Scan', action: 'inspect:interference', tip: 'Do any parts collide or come too close in this pose?' },
      { label: 'Stability', icon: 'Anchor', action: 'inspect:stability', tip: 'Check whether the model still stands in this pose: where its centre of mass falls against its footprint.' },
      { label: 'Mass and balance', icon: 'Weight', action: 'inspect:properties', tip: 'Mass, centre of mass, size and moments of inertia of the model or a selected part.' },
    ] },
    { label: 'Output', commands: [
      { label: 'URDF', icon: 'FileDown', action: 'robot:describe:urdf', tip: 'The robot written as URDF with its meshes, for ROS, MoveIt and most simulators.' },
      { label: 'MJCF', icon: 'FileDown', action: 'robot:describe:mjcf', tip: 'The robot written as a MuJoCo model, with motors on its joints.' },
      { label: 'SDF', icon: 'FileDown', action: 'robot:describe:sdf', tip: 'The robot written as SDF, for Gazebo.' },
      { label: 'ROS 2 package', icon: 'Package', action: 'robot:describe:ros2', tip: 'A ROS 2 description package: the URDF, its meshes and a launch file that shows it.' },
    ] },
  ] },
  { id: 'robo_kin', label: 'Kinematics', panels: [
    { label: 'Move', columns: 6, commands: [
      { label: 'Jog joints', icon: 'Move3d', action: 'robot:jog', tip: 'Move each joint with a slider and see the robot follow at once, with where the tool is, how freely it can move and what it runs into.' },
      { label: 'Reach a point', icon: 'Target', action: 'robot:reach', tip: 'Give a point and a direction for the tool: the joints are worked out, within their stops and clear of everything, or you are told why not.' },
      { label: 'Poses', icon: 'TableProperties', action: 'robot:poses', tip: 'Named joint positions of this robot: where a program starts, waits and parks.' },
    ] },
    { label: 'Parameters', commands: [
      { label: 'Drive joints', icon: 'Play', action: 'parameters:drive', tip: 'Change a joint parameter of the model with a slider; the model rebuilds when you let go.' },
      { label: 'Configurations', icon: 'SlidersHorizontal', action: 'parameters:configurations', tip: 'Save and apply named sets of the model\'s parameter values.' },
      { label: 'Sweep a joint', icon: 'Waves', action: 'parameters:sweep', tip: 'Rebuild the model across a joint range and report the values where it does not build.' },
      { label: 'Trace', icon: 'Spline', action: 'parameters:trace', tip: 'The path a point output of the model takes while a joint moves.' },
    ] },
    { label: 'Check', commands: [
      { label: 'Reach envelope', icon: 'Orbit', action: 'robot:envelope', tip: 'Where the tool point can get to, as a cloud of dots, with the volume and the share of positions that run into something.' },
      { label: 'Reach on a surface', icon: 'Grid3x3', action: 'robot:plane', tip: 'Which points of a level surface, such as a table top, the tool can reach with the tool turned the way you choose.' },
    ] },
  ] },
  { id: 'robo_manip', label: 'Manipulation', panels: [
    { label: 'Plan', columns: 6, commands: [
      { label: 'Targets', icon: 'MapPin', action: 'robot:targets', tip: 'Points in the cell where the tool works. Check that every one is reached, and see the robot at each.' },
      { label: 'Path around', icon: 'Waypoints', action: 'robot:path', tip: 'A move to a pose or target that goes around everything in the scene and around the robot itself.' },
      { label: 'Straight move', icon: 'MoveUpRight', action: 'robot:linear', tip: 'The tool point goes in a straight line to a target, as for a weld seam or the last bit down onto a part.' },
      { label: 'Pick and place', icon: 'Hand', action: 'robot:pick', tip: 'Write a program that takes a thing of the scene from above, carries it around what is in the way and sets it down.' },
      { label: 'Grasps', icon: 'Merge', action: 'robot:grasps', tip: 'Ways a two-finger gripper can take hold of a thing: pairs of opposite faces the fingers fit over, best first.' },
    ] },
    { label: 'Set up', commands: [
      { label: 'Scene', icon: 'Boxes', action: 'robot:scene', tip: 'The floor and the things around the robot: tables, fixtures and parts to pick up. Paths go around them.' },
      { label: 'Tool point', icon: 'Crosshair', action: 'robot:tool', tip: 'Where the tool does its work, measured from the end of the arm, and the payload it carries.' },
    ] },
  ] },
  { id: 'robo_program', label: 'Programs', panels: [
    { label: 'Program', columns: 6, commands: [
      { label: 'Program', icon: 'ListOrdered', action: 'robot:program', tip: 'A list of steps over the saved poses, targets and things: moves, the gripper, waits. Run it offline to see it and to find what stops it.' },
      { label: 'Timing', icon: 'Timer', action: 'robot:timing', tip: 'How long a move through saved poses takes when every joint keeps inside its speed and speeding-up limits.' },
      { label: 'Pick and place', icon: 'Hand', action: 'robot:pick', tip: 'Write a program that takes a thing of the scene from above, carries it around what is in the way and sets it down.' },
    ] },
    { label: 'Arrange', commands: [
      { label: 'Base placement', icon: 'LocateFixed', action: 'robot:base', tip: 'Where the robot could stand so that it reaches every target: places on a grid, scored by how many targets each reaches.' },
      { label: 'Safety distance', icon: 'ShieldCheck', action: 'robot:safety', tip: 'How far a light curtain, scanner or two-hand station must stand from the danger so the robot has stopped in time (ISO 13855).' },
    ] },
    { label: 'Output', commands: [
      { label: 'URScript', icon: 'FileDown', action: 'robot:code:urscript', tip: 'The program written for a Universal Robots controller.' },
      { label: 'RAPID', icon: 'FileDown', action: 'robot:code:rapid', tip: 'The program written as an ABB RAPID module.' },
      { label: 'KRL', icon: 'FileDown', action: 'robot:code:krl', tip: 'The program written as KUKA .src and .dat files.' },
      { label: 'Joint table', icon: 'FileSpreadsheet', action: 'robot:code:csv', tip: 'The run as a CSV table: every joint value against time.' },
    ] },
  ] },
  { id: 'robo_nav', label: 'Navigation', panels: [
    { label: 'Floor', columns: 6, commands: [
      { label: 'Floor map', icon: 'Grid2x2', action: 'robot:map', tip: 'The floor as a mobile robot sees it: a grid where a square is taken when a part of the model or the scene stands in it.' },
      { label: 'Floor route', icon: 'Waypoints', action: 'robot:route', tip: 'A way across the floor for a round robot of a given size, or a round of stops in the best order, then driven to see the time it takes.' },
      { label: 'Hall example', icon: 'Factory', action: 'robot:example:hall', tip: 'Open a small workshop hall from the library to try the floor map and routes on.' },
    ] },
    { label: 'Output', commands: [
      { label: 'Nav2 map', icon: 'FileDown', action: 'robot:navexport', tip: 'The floor map as the picture and settings file ROS 2 Nav2 loads.' },
      { label: 'Mobile base', icon: 'Bot', action: 'robot:describe:urdf', tip: 'The open model written as URDF, for the robot description Nav2 and the simulators need.' },
    ] },
  ] },
  { id: 'robo_control', label: 'Control', panels: [
    { label: 'Check', columns: 6, commands: [
      { label: 'Holding loads', icon: 'Weight', action: 'robot:holding', tip: 'What each joint must hold against gravity in the pose the robot stands in, against its load limit.' },
      { label: 'Worst pose', icon: 'TriangleAlert', action: 'robot:holding:worst', tip: 'The largest holding load on each joint over many poses: the figure to size a drive or a brake by.' },
      { label: 'Tracking', icon: 'Activity', action: 'robot:track', tip: 'A program driven by joint controllers in a physics run: how closely the joints follow and whether a drive runs out of load.' },
      { label: 'Joint limits', icon: 'Gauge', action: 'robot:limits', tip: 'How fast each joint may turn, how hard it may speed up and how much load its drive takes.' },
    ] },
  ] },
  { id: 'robo_sense', label: 'Sensing', panels: [
    { label: 'Sensors', columns: 6, commands: [
      { label: 'Sensors', icon: 'Radio', action: 'robot:sensors', tip: 'The sensors of the cell or of the robot: laser scanners, depth cameras and inertial units, each with its place and turn.' },
      { label: 'Laser scan', icon: 'Scan', action: 'robot:lidar', tip: 'What a laser scanner measures from where it stands: the distance along every ray, and what each ray hits.' },
      { label: 'Depth picture', icon: 'Aperture', action: 'robot:depth', tip: 'What a depth camera sees: the distance at every pixel, the things in view, and the camera figures a vision program needs.' },
      { label: 'Inertial unit', icon: 'Compass', action: 'robot:imu', tip: 'What an inertial unit fixed to a part reads while a program runs: the push it feels and how fast it turns.' },
      { label: 'Hand-eye', icon: 'ScanSearch', action: 'robot:handeye', tip: 'Where a camera sits, worked out from a few robot poses and where the camera saw a marker at each.' },
    ] },
    { label: 'Camera', commands: [
      { label: 'Open camera', icon: 'Camera', action: 'camera:open', tip: 'See the open model through a RealSense-style depth camera: colour, depth and the parts in view.' },
      { label: 'Virtual', icon: 'Cuboid', action: 'camera:source:virtual', tip: 'A simulated depth camera in the model: colour, depth and ground-truth detections.' },
      { label: 'Webcam', icon: 'Video', action: 'camera:source:webcam', tip: 'A real camera on this computer. A RealSense shows up as its colour camera.' },
      { label: 'Stream', icon: 'Globe', action: 'camera:source:stream', tip: 'An MJPEG stream from a camera on the network, such as the Jetson.' },
    ] },
  ] },
  { id: 'robo_twin', label: 'Digital twin', panels: [
    { label: 'Links', columns: 6, commands: [
      { label: 'Live link', icon: 'Radio', action: 'robot:live', tip: 'The open model moves as its source moves: a program of the station, a ROS 2 robot or a Universal Robots controller. It only reads.' },
      { label: 'ROS 2 bridge', icon: 'Network', action: 'robot:ros', tip: 'Check a ROS 2 robot\'s joints against the model through rosbridge, and hand a program over as a trajectory. Sending asks first.' },
    ] },
    { label: 'Twin', commands: [
      { label: 'UR monitor', icon: 'Gauge', action: 'twin:open', tip: 'A Universal Robots arm with its joint values, tool pose and joint history, following a made-up motion or a real controller.' },
      { label: 'Simulate', icon: 'Play', action: 'twin:sim', tip: 'Move the monitor\'s arm with a made-up motion: no robot needed.' },
      { label: 'Live robot', icon: 'Plug', action: 'twin:live', tip: 'Follow a real UR controller or URSim over RTDE (read-only). Enter its address in the monitor.' },
      { label: 'UR10e', group: 'Monitor arm', kind: 'UR10e', icon: 'Cog', action: 'twin:model:UR10e', tip: 'The UR10e: 1300 mm reach, 12.5 kg payload.' },
      { label: 'UR15', group: 'Monitor arm', kind: 'UR15', icon: 'Cog', action: 'twin:model:UR15', tip: 'The UR15: 1300 mm reach, 15 kg payload.' },
    ] },
  ] },
  { id: 'robo_learn', label: 'Learning', panels: [
    { label: 'Train', columns: 6, commands: [
      { label: 'Record episodes', icon: 'Database', action: 'robot:episodes', tip: 'Try a program many times with the things of the scene moved a little, record every try, and write the tries as a LeRobot dataset.' },
      { label: 'Training environment', icon: 'GraduationCap', action: 'robot:gym', tip: 'A Gymnasium environment for this arm with its MuJoCo model: the arm learns to bring the tool point to goals it can reach.' },
    ] },
  ] },
  // Agents comes first in the Agentic workspace: agent runs on drafts (Proposals), the skills and the model behind them.
  { id: 'ag_agents', label: 'Orchestrate', panels: [   // the tab was 'Agents', the same name as the Agents button in its Assistants group (2026-12-09)
    { label: 'Runs', commands: [
      { label: 'Proposals', icon: 'Inbox', action: 'agentic:proposals', tip: 'What agents and the Chat did in this project, as a list or as a tree (missions): see what each run changed, then apply or reject it, or ask an agent for a change. Nothing is saved until you apply.', use: 'Use it to review, apply or reject what an agent did, to see variants side by side, or to ask an agent to change a model on a draft.' },
    ] },
    { label: 'Assistants', commands: [
      { label: 'Agents', icon: 'Bot', action: 'agentic:agents', tip: 'Every assistant LOOM runs: its job, the model it uses and why, what it may do, its limits, and how that model did on the agent benchmarks. Choose the models here.', use: 'Use it to see or change which model each assistant uses, and to spot a model nobody has measured.' },
      { label: 'Skills', icon: 'Sparkles', action: 'agentic:skills', tip: 'The skills a design agent uses, read from their files, with evals that build every worked example and check it. New skill: say what one should teach, a model writes the draft, and you check, try and save it; and the tools of the chat assistant.', use: 'Review the capabilities and built-in examples an agent uses, or check how it performs on benchmarks.' },
      { label: 'Models', icon: 'Cpu', action: 'agentic:models', tip: 'The model agent runs use, the bigger ones a stuck run is handed to, and how each model did on the agent benchmarks.', use: 'Check which model runs a stuck agent task, or compare how different models perform on agent benchmarks.' },
    ] },
    { label: 'Project', commands: [
      { label: 'Project memory', icon: 'BookOpen', action: 'agentic:project', tip: 'What every assistant knows about this project: your standing instructions and remembered facts, the Brief and your rules. The Chat and agent runs read it before they propose.', use: 'Use it to see or edit what the assistants are told about this project, in one place.' },
    ] },
    { label: 'Automate', commands: [
      { label: 'Automations', icon: 'Workflow', action: 'agentic:automations', tip: 'What the harness does on its own in a project: checks and Studio commands run on save, on Run now or on a schedule, written by you or a plugin. Commands only propose; you apply.', use: 'Use it to have every save of a model checked against the Brief or your own checks without asking, or to add a workflow of your own.' },
    ] },
    { label: 'Extend', commands: [
      { label: 'Plugins', icon: 'Plug', action: 'agentic:plugins', tip: 'Plugins found beside the library and in the app: what each adds (classes, buttons, commands, skills, automations), checked before it is switched on. New plugin: say what one should add and a model writes the draft.', use: 'Use it to make a plugin, to switch one on or off, or to see what one adds, without opening Preferences.' },
      { label: 'Outside agents', icon: 'Network', action: 'agentic:mcp', tip: 'MCP access for agents outside LOOM (Claude Code, Claude Desktop): off, look only, or propose changes; and how to connect them.', use: 'Use it to let an outside agent read this Studio or propose changes, or to copy the connect command.' },
    ] },
  ] },
  { id: 'ag_trial', label: 'Documents trial', panels: [   // a document's MT file beside the document, before anything moves to Documents (mtstudio/documents/trial.py)
    { label: 'Files', commands: [
      { label: 'Choose files', icon: 'Upload', action: 'agentic:trial:open', tip: 'Choose documents to try: PDF, Word, Excel, email or text. Nothing is saved to the project.', use: 'Use it to see what an MT file would keep of a document, and what it would leave out, before you import it.' },
      { label: 'Clear', icon: 'X', action: 'agentic:trial:clear', tip: 'Take all the tried documents away. The files on your computer are not touched.', use: 'Use it to start again with an empty list.' },
    ] },
  ] },
  // Agentic: work with the assistant. `agent:ask:<text>` asks at once; `agent:draft:<text>` fills the message box for you to edit; `agent:open` brings the chat forward.
  { id: 'ag_assist', label: 'Ask', panels: [
    { label: 'Chat', commands: [
      { label: 'Open chat', icon: 'MessageSquare', action: 'agent:open', tip: 'Bring the assistant forward to ask about the model or have it propose a change you apply with one click.', use: 'Use it to bring the assistant forward to ask about the model or have it propose a change you apply with one click.' },
      { label: 'Ask', icon: 'Sparkles', action: 'agent:draft:', tip: 'Start a message to the assistant about the open model.', use: 'Use it to start a message to the assistant about the open model.' },
    ] },
    { label: 'Understand', commands: [
      { label: 'Explain', icon: 'Info', action: 'agent:ask:What does this model build? Answer in a few sentences.', tip: 'A short description of what this model builds.', use: 'Read a short summary of what the model builds, for a full assembly order use Build steps, for material usage use Materials.' },
      { label: 'Size', icon: 'Ruler', action: 'agent:ask:Which parameters control the overall size, and what are their limits?', tip: 'The parameters that set the overall size, with their limits.', use: 'Check the overall size parameters and their limits to verify the model fits within required dimensions.' },
      { label: 'Materials', icon: 'Palette', action: 'agent:ask:List every material used in this model and where it is used.', tip: 'Every material in the model and where it is used.', use: 'Check which materials are assigned to the model and where they are used.' },
      { label: 'Build steps', icon: 'Network', action: 'agent:ask:How is this model built, step by step?', tip: 'How the model is put together, in order.', use: 'Use it to see the order of operations used to construct the model, for a summary of what it builds use Explain.' },
    ] },
  ] },
  // The harness: each Agentic page is a ribbon tab (`agentic:<page>[:<command>]`); choosing the tab opens the page.
  { id: 'ag_brief', label: 'Brief', panels: [
    { label: 'Requirements', commands: [
      { label: 'Add', icon: 'Plus', action: 'agentic:brief:add', tip: 'Write a requirement: what must be true, how much, and which tool measures it.', use: 'Use it to write a specific requirement, including the condition, amount, and measuring tool, into the brief.' },
      { label: 'Refresh', icon: 'RefreshCw', action: 'agentic:brief:refresh', tip: 'Read the brief again.', use: 'Use it to re-read the brief after changing requirements, ensuring the current state matches the latest specifications.' },
    ] },
    { label: 'Check', commands: [
      { label: 'Verify', icon: 'ShieldCheck', action: 'agentic:brief:verify', tip: 'Measure the open model against the brief: mass, size, interference, stability, cost and more, with a verdict per requirement.', use: 'Run it to check if your current model meets the mass, size, stability, and cost requirements defined in your brief.' },
    ] },
  ] },
  { id: 'ag_versions', label: 'Versions', panels: [
    { label: 'History', commands: [
      { label: 'Start history', icon: 'History', action: 'agentic:versions:start', tip: 'Keep a version history for this project: every save becomes a version you can compare and go back to.', use: 'Activate it to start keeping a version history for this project, so every save becomes a version you can compare and go back to.' },
      { label: 'Save version', icon: 'Save', action: 'agentic:versions:save', tip: 'Record the project as it is now, with a message.', use: 'Record the project\'s current state with a message to create a checkpoint in the version history.' },
      { label: 'Branch', icon: 'GitBranch', action: 'agentic:versions:branch', tip: 'Start a branch at the selected version without switching to it: for a concept, or for an agent to work on.', use: 'Use it to create a separate version for a concept or agent work without switching away from your current state.' },
    ] },
    { label: 'Show', commands: [
      { label: 'Graph', icon: 'Workflow', action: 'agentic:versions:graph', tip: 'Show or hide the version history as a diagram of branches and saves.', use: 'Use it to see the version history as a diagram of branches and saves.' },
      { label: 'Refresh', icon: 'RefreshCw', action: 'agentic:versions:refresh', tip: 'Read the history again, for example after saving elsewhere.', use: 'Use it to reload the version history after saving changes elsewhere, for example to see new branches in the Graph.' },
    ] },
  ] },
  { id: 'ag_diagrams', label: 'Diagrams', panels: [
    { label: 'Drawn for you', commands: [
      { label: 'This model', icon: 'Network', action: 'docs:diagrams:model', tip: 'The open model as a flowchart: parameters and objects, with an arrow wherever one feeds another.', use: 'Use it to see how parameters and objects connect in the current model, unlike History which shows project versions.' },
      { label: 'History', icon: 'History', action: 'docs:diagrams:history', tip: 'The version history of the project as a diagram.', use: 'View the version history of the project as a diagram to see how it evolved.' },
      { label: 'Run states', icon: 'Activity', action: 'docs:diagrams:lifecycle', tip: 'The state chart every agent run follows: queued, running, checking, proposed, merged.', use: 'View the state chart for agent runs to see their status from queued through merged.' },
    ] },
    { label: 'New', commands: [
      { label: 'State chart', icon: 'Activity', action: 'docs:diagrams:state', tip: 'A new Mermaid state chart to edit.', use: 'Choose this to create a diagram showing states and transitions, for a process flow use Flowchart, for message exchanges use Sequence.' },
      { label: 'Flowchart', icon: 'Workflow', action: 'docs:diagrams:flow', tip: 'A new Mermaid flowchart to edit.', use: 'Use it to create a new Mermaid flowchart for editing, choosing it over State chart or Sequence diagrams.' },
      { label: 'Sequence', icon: 'Send', action: 'docs:diagrams:sequence', tip: 'A new Mermaid sequence diagram to edit.', use: 'Use it to create a diagram showing the order of messages between participants, for a state machine use State chart.' },
    ] },
    { label: 'Keep', commands: [
      { label: 'Save', icon: 'Save', action: 'docs:diagrams:save', tip: 'Save the diagram into the project (diagrams/<name>.mmd), so it is versioned with the model.', use: 'Use it to store the current diagram in the project folder so it is versioned with the model.' },
    ] },
  ] },
  { id: 'ag_feedback', label: 'Feedback', panels: [
    { label: 'Open', commands: [
      { label: 'Feedback', icon: 'Bug', action: 'feedback', tip: 'Problems, ideas and unanswered help questions: where they go, sending them, and collecting the ones others sent.', use: 'Open it to see, send or collect feedback about LOOM.' },
    ] },
    { label: 'Report', commands: [
      { label: 'Problem', icon: 'Bug', action: 'help:report', tip: 'Report a problem. Recent steps and errors can be attached; nothing is shared until you send it.', use: 'Send a bug report with recent steps and errors when LOOM behaves incorrectly.' },
      { label: 'Idea', icon: 'Lightbulb', action: 'help:idea', tip: 'Suggest an improvement to LOOM; it is kept with the model and the step you were on.', use: 'Use it to suggest an improvement to LOOM, keeping the suggestion with the model and the step you were on.' },
      { label: 'Ask the helper', icon: 'Sparkles', action: 'help:open', tip: 'Quick help about LOOM and the MT language, from the helper in the corner (Oscar, or whoever you chose).', use: 'Use it to ask questions about LOOM or the MT language, rather than reporting a problem or suggesting an improvement.' },
    ] },
    { label: 'Share', commands: [
      { label: 'Send', icon: 'Share2', action: 'feedback:share', tip: 'Send the listed reports to the folder or address set under Where reports go.', use: 'Use it to send reports directly to a configured folder or address, instead of downloading them as a JSON file.' },
      { label: 'Download', icon: 'Download', action: 'feedback:download', tip: 'Download the listed reports as one JSON file to pass on by hand.', use: 'Use it to save reports as a single JSON file for manual transfer, instead of sending them to a configured destination.' },
    ] },
    { label: 'Collect', commands: [
      { label: 'Import', icon: 'Upload', action: 'feedback:import', tip: 'Merge a feedback file someone sent you into your inbox.', use: 'Use it to merge a feedback file someone sent you into your inbox.' },
      { label: 'Inbox', icon: 'FolderInput', action: 'feedback:collect', tip: 'Read every report that arrived in the shared inbox folder.', use: 'Read every report that arrived in the shared inbox folder.' },
      { label: 'Digest', icon: 'ListOrdered', action: 'feedback:digest', tip: 'Rank problems by reports and how often the app saw them, and write DIGEST.md.', use: 'Use it to rank problems by frequency and reports, writing a DIGEST.md file.' },
    ] },
  ] },
  { id: 'ag_act', label: 'Ask to set up', panels: [
    { label: 'Optimisation', commands: [
      { label: 'Topology', icon: 'Network', class: 'Geometry.Operations.TopologyOptimise', tip: 'The stiffest shape inside a design space that keeps a share of it: pick the design space, the faces held, the faces loaded and the load direction.' },
      { label: 'Minimise mass', icon: 'Weight', action: 'agent:draft:Set up an optimisation that minimises mass. Vary the main dimensions by 25 percent either side and keep the overall height no lower than it is now. If the model has no material, its mass is 0: say so and give it one first.', tip: 'Draft a request to minimise mass; edit it, then send.', use: 'Choose it when the sole goal is reducing weight, unlike Trade-off for competing goals or My own for custom descriptions.' },
      { label: 'Trade-off', icon: 'Scale', action: 'agent:draft:Set up an optimisation that trades the least mass against the most strength: minimise mass and maximise the smallest safety margin from the structure check (or the stiffness, if the model has no load). Vary the main dimensions by 25 percent either side.', tip: 'Draft a request for two competing goals.', use: 'Use it when you need to balance two competing goals, unlike Minimise mass or My own which handle single or custom goals.' },
      { label: 'My own', icon: 'Target', action: 'agent:draft:Set up an optimisation that ', tip: 'Describe the goal and limits in your own words.', use: 'Use it when you have a specific optimisation goal not covered by Minimise mass or Trade-off.' },
    ] },
    { label: 'Then', commands: [
      { label: 'Open the study', icon: 'Target', action: 'goto:optimise:opt_study', tip: 'Go to the Study tab to review and run a saved study.', use: 'Use it to review and run a saved study in the Optimise workspace.' },
    ] },
  ] },
  // Optimise: search a model's design space (modeFRONTIER-style). The commands only talk to the Optimise screen: `opt:<name>`.
  { id: 'opt_study', label: 'Study', panels: [
    { label: 'Overview', commands: [
      { label: 'Workflow', icon: 'Workflow', action: 'opt:view:workflow', tip: 'The study as a pipeline: inputs, sampling, model, results.', use: 'Use it to view the optimisation study as a pipeline of inputs, sampling, model, and results.' },
    ] },
    { label: 'Inputs', commands: [
      { label: 'Variables', icon: 'SlidersHorizontal', action: 'opt:section:variables', tip: 'Choose the model parameters to vary and their bounds.', use: 'Select the model parameters and their bounds to vary before running an optimisation study.' },
      { label: 'Calculator', icon: 'Calculator', action: 'opt:section:derived', tip: 'Derived responses such as mass_kg / volume_m3.', use: 'Select the derived responses, like mass or volume, that you want to track during an optimisation study.' },
    ] },
    { label: 'Goals', commands: [
      { label: 'Objectives', icon: 'Target', action: 'opt:section:goals', tip: 'What the optimiser should minimise or maximise, such as mass or cost.', use: 'Define what the optimiser should minimise or maximise, such as mass or cost, while Constraints set the limits.' },
      { label: 'Constraints', icon: 'ShieldCheck', action: 'opt:section:goals', tip: 'Limits a design must respect to count as feasible.', use: 'Set these to define the limits a design must respect to count as feasible, distinct from the values the optimiser minimises or maximises.' },
    ] },
    { label: 'Search', commands: [
      { label: 'DOE', icon: 'FlaskConical', action: 'opt:section:doe', tip: 'Design of experiments: how the first designs are sampled.', use: 'Select it to define how initial designs are sampled when running a study without an optimisation algorithm.' },
      { label: 'Optimiser', icon: 'Cpu', action: 'opt:section:algorithm', tip: 'Automatic, NSGA-II, response surface + verify, simplex, CMA-ES, gradient (SLSQP), random search, or none for a DOE-only study.', use: 'Use it to find the best parameter values from a completed design of experiments study.' },
    ] },
  ] },
  { id: 'opt_run', label: 'Run', panels: [
    { label: 'Execute', commands: [
      { label: 'Run', icon: 'Play', action: 'opt:run', tip: 'Run the DOE, then the optimiser (if one is chosen). Every design rebuilds the model.', use: 'Press it to start the design of experiments and optimisation process, rebuilding the model for every design.' },
      { label: 'Stop', icon: 'Square', action: 'opt:cancel', tip: 'Stop the run: the design being built ends at once, and every design made is kept. Continue it later.', use: 'Stop the optimisation run after the current design is built, instead of letting it continue to the next one.' },
    ] },
    { label: 'Best design', commands: [
      { label: 'Select best', icon: 'Trophy', action: 'opt:best', tip: 'Select the best feasible design found so far.', use: 'Use it during an optimisation run to pick the best feasible design found so far, before applying it to the model.' },
      { label: 'Apply to model', icon: 'CheckCheck', action: 'opt:apply', tip: 'Write the selected design into the model as an unsaved change.', use: 'Use it to write the best feasible design found so far into the model as an unsaved change.' },
    ] },
  ] },
  { id: 'opt_results', label: 'Results', panels: [
    { label: 'Data', commands: [
      { label: 'Design table', icon: 'Table2', action: 'opt:view:table', tip: 'Every design with its inputs and responses.', use: 'View a list of every design with its inputs and responses after running an optimisation.' },
    ] },
    { label: 'Charts', commands: [
      { label: 'Scatter', icon: 'ScatterChart', action: 'opt:view:scatter', tip: 'Any response against any other, with the Pareto front highlighted.', use: 'Use it to see the trade-off between two responses and identify the best compromise solutions.' },
      { label: 'Scatter matrix', icon: 'Grid3x3', action: 'opt:view:matrix', tip: 'Every pair of variables and goals at once: see which pairs trade off.', use: 'Use it to see every pair of columns at once before picking two for Scatter.' },
      { label: 'Parallel', icon: 'Parentheses', action: 'opt:view:parallel', tip: 'All inputs and outputs on parallel axes; drag along an axis to keep a range.', use: 'Use it to see how inputs and outputs align on parallel axes, filtering by a specific axis.' },
      { label: '3D trade-off', icon: 'Box', action: 'opt:view:pareto3d', tip: 'Three goals (or variables) at once in 3D: drag to turn it.', use: 'Use it when a study has three goals, to see the front as a surface rather than in pairs.' },
      { label: 'Groups', icon: 'Boxes', action: 'opt:view:groups', tip: 'The designs in groups that are alike (k-means): each group with its size, typical values and best design.', use: 'Use it to find distinct families of good designs before choosing one.' },
      { label: 'Map (SOM)', icon: 'LayoutGrid', action: 'opt:view:som', tip: 'A self-organising map: the designs laid out by likeness, with one small map per variable and goal.', use: 'Use it to see where on the map light, stiff or feasible designs live, and which variables go with them.' },
      { label: 'History', icon: 'LineChart', action: 'opt:view:history', tip: 'How the objective improved over the run.', use: 'Use it to see how the objective improved over the run, for input-response relationships use Scatter.' },
      { label: 'Correlation', icon: 'Grid3x3', action: 'opt:view:correlation', tip: 'Which inputs drive which responses, as a coloured table: find the parameters that matter.', use: 'Use it to see which inputs drive which responses in a coloured table, for ranking variables by explained variance use Sensitivity.' },
      { label: 'Sensitivity', icon: 'Gauge', action: 'opt:view:sensitivity', tip: 'Variables ranked by how much of a response they explain, with main-effect curves.', use: 'Use it to rank variables by how much they explain a response, for a table of which inputs drive which responses use Correlation.' },
    ] },
    { label: 'Surrogate', commands: [
      { label: 'Response surface', icon: 'Layers', action: 'opt:view:surface', tip: 'A fast fitted model: explore with sliders and a contour map, then check a point on the real model.', use: 'Use it to quickly explore how inputs affect outputs with sliders and a contour map before checking specific points on the real model.' },
    ] },
    { label: 'Export', commands: [
      { label: 'Export CSV', icon: 'FileSpreadsheet', action: 'opt:export:csv', tip: 'Download every design with its inputs and responses as CSV.', use: 'Use it to download every design with its inputs and responses as a CSV file for external analysis.' },
      { label: 'Report document', icon: 'FileText', action: 'opt:export:document', tip: "Write a report into the project's Documents (MT): the problem, the method, the best designs for your weights, and every limit.", use: 'Use it to keep the result with the project as a document others can read.' },
      { label: 'Report', icon: 'Printer', action: 'opt:export:report', tip: 'Download a report of the run as a web page: problem, method, best design, Pareto front, sensitivity. Print it to PDF.', use: 'Use it to download a web page summary of the run, including the best design and Pareto front, for printing to PDF.' },
    ] },
  ] },
];
applyShared(COMMAND_TABS);
applySketchFlyouts(COMMAND_TABS);      // audit SK-067: the kinds of a sketch shape under one split button (sketch/sketchFlyouts.js)

// The tabs with only the commands whose class is in the catalog; a panel or tab left empty disappears.
export function buildRibbon(catalog = []) {
  const known = new Map(catalog.map(row => [row.class, row]));
  return COMMAND_TABS.map(tab => ({
    ...tab,
    panels: tab.panels.map(panel => ({
      ...panel,
      commands: panel.commands.filter(command => (command.action && (!command.needs || known.has(command.needs))) || command.planned || known.has(command.class)).map(command => ({ ...command, entry: known.get(command.class) })),   // needs: an action that works on one class shows with it
    })).filter(panel => panel.commands.length),
  })).filter(tab => tab.panels.some(panel => panel.commands.some(command => !command.shared)));   // a tab with only another tab's buttons left is empty
}

// One-key shortcuts: { 'e': 'insert:Geometry.Solids.ExtrudedProfile', 'p': 'parameters' }.
export function commandKeys(catalog = []) {
  const keys = {};
  const known = new Set(catalog.map(row => row.class));
  for (const tab of buildRibbon(catalog)) for (const panel of tab.panels) {
    for (const command of panel.commands) if (command.key && !(command.key in keys)) keys[command.key] = command.action || `insert:${command.class}`;
  }
  for (const tab of COMMAND_TABS) for (const panel of tab.panels) {   // a shortcut for a class that lives in the panel's menu, even when the panel shows no button
    for (const extra of panel.more || []) if (extra.key && known.has(extra.class) && !(extra.key in keys)) keys[extra.key] = `insert:${extra.class}`;
  }
  return keys;
}

// Tabs that appear to belong to the model on screen: those whose context classes occur in its modules.
// A context entry ending in '.' is a package: every class in it counts (audit SM-016, 2026-12-08: the Sheet tab listed 19 classes by hand and
// missed CornerRelief, SheetGusset, WallBend and the rest; Weldments missed CustomStructuralMember, BentTube, WeldAtContact ...).
const inContext = (cls, name) => (cls.endsWith('.') ? String(name || '').startsWith(cls) : name === cls);
export const contextTabs = (modules = []) => COMMAND_TABS.filter(tab => tab.context?.some(cls => modules.some(module => !module.suppressed && inContext(cls, module.class)))).map(tab => tab.id);

// Starting values for an Insert form: each required input takes the newest matching output (`drilled.solid`),
// the next required input of the same type the one before it, so Union gets target = newest, tool = previous.
// The file's sheet metal rules (Document Settings) start every sheet metal feature: its thickness and bend radius inputs.
const SHEET_RULES = { thickness: 'sheet_thickness', bendRadius: 'bend_radius', kFactor: 'k_factor' };

const WELD_JOINT = 'Geometry.Joints.WeldJoint';
export function prefillBindings(entry, suggestions = [], document = null) {
  if (!entry) return {};
  const used = new Map(), values = { ...startsWith(entry) };
  if (/SheetMetal/i.test(entry.class || '')) {
    for (const input of entry.inputs || []) if (SHEET_RULES[input.name] && document?.[SHEET_RULES[input.name]]) values[input.name] = document[SHEET_RULES[input.name]];
  }
  // Points are never guessed from the model's newest points: they were nearly always unrelated (a Gusset through the origin, the column's
  // head and a point beside its foot; a tapped hole or a mate at some other part's point), and the row looked done. A point that places
  // something on a body (a hole, a vent, a fitting, a weld side) is clicked on it; a single point of something made on its own (a Box
  // corner, a Sphere centre) starts at the origin, where a new part starts; two or more points (Gusset, Line, Axis, mates) are all clicked
  // (the origin for each would make nothing). Tool audit 2026-11-21, fix 1.
  const pointInputs = (entry.inputs || []).filter(input => input.required && (input.type === 'Point' || input.type === 'List<Point>'));
  const onABody = (entry.inputs || []).some(input => input.required && /^(Solid|Surface|Profile|ClosedProfile|Curve|Line|List<Solid>)$/.test(input.type || ''));
  const origin = suggestions.find(item => item.type === 'Point' && /^Origin\.O$/.test(item.text));
  // A single point that places the thing on geometry (a pipe fitting, a port, a plane through a point) is clicked too: insertGuesses.PICK_ONLY_POINTS (TG re-check batch B)
  if (pointInputs.length === 1 && pointInputs[0].type === 'Point' && !onABody && !pointPickedOnly(entry.class) && origin) values[pointInputs[0].name] = origin.text;
  // the one body a profile is worked into, when the model has one body (TG-204, TG-210): the context decides, not the newest body
  const clamped = clampedBodies(entry, suggestions);   // what a bolted joint measures its grip from
  if (clamped) values.clamped = clamped;
  const sole = soleBodyInput(entry), onlyBody = sole && soleBody(suggestions);
  if (onlyBody) values[sole.name] = onlyBody;
  for (const input of entry.inputs || []) {
    if (!input.required || values[input.name]) continue;
    if (input.type === 'Point' || input.type === 'List<Point>') continue;   // see above: clicked, not guessed
    if (entry.class === WELD_JOINT && /^solids[AB]$/.test(input.name)) continue;      // the two parts of a weld are clicked
    const line = lineRoute(entry, input, suggestions);
    if (line) { values[input.name] = line; continue; }
    if (!mayGuess(entry, input) || input === sole) continue;   // a meaning-bearing plane, surface or body: a click (insertGuesses.js, TG re-check batches A and C)
    const fits = suggestions.filter(item => item.type === input.type && !item.text.startsWith('inputs.')).reverse();
    // what a later feature already uses comes last (a solid is used up by the feature that reads it); a plane is not used up: the newest one,
    // the plane the last sketch was on, comes first, not Origin.XY just because the model's planes are all read by sketches (hand build item 17)
    let matches = input.type === 'Plane' ? fits : [...fits.filter(item => !item.consumed), ...fits.filter(item => item.consumed)];
    // a sheet-metal feature goes into the folded part, not into its flat pattern (a Slot guessed blank.solid because the flat pattern came last);
    // Refold is the one that takes an unfolded sheet
    if (input.type === 'Solid' && /SheetMetal\.(?!Refold|FlatPattern|Unfold)/.test(entry.class || '')) {
      const flat = item => item.flat || /SheetMetal\.(FlatPattern|Unfold)$/.test(item.from || '');
      matches = [...matches.filter(item => !flat(item)), ...matches.filter(flat)];
    }
    const taken = used.get(input.type) || 0;
    if (matches[taken]) { values[input.name] = matches[taken].text; used.set(input.type, taken + 1); }
  }
  // A Sweep takes its path or a path solid, one of the two, so neither is "required" and neither was guessed: the path is the newest curve from a
  // different module than the profile's (the profile's own sketch is the circle, not the way it travels). Sketch pass 16.
  if (/Sweep/.test(entry.class || '') && !values.path && !values.pathSolid && values.profile) {
    const pathInput = (entry.inputs || []).find(input => input.name === 'path');
    const profileModule = /^([A-Za-z_]\w*)\./.exec(String(values.profile))?.[1];
    const curve = pathInput && suggestions.filter(item => item.type === pathInput.type && !item.text.startsWith('inputs.') && !item.text.startsWith(`${profileModule}.`)).reverse().find(item => /\.path$/.test(item.text));
    if (curve) values.path = curve.text;
  }
  // A Loft through sketches takes the profiles not yet used, in the order they were drawn (a list is never matched by type, so it started empty).
  for (const input of entry.inputs || []) {
    const item = /^List<(ClosedProfile|Profile)>$/.exec(input.type || '')?.[1];
    if (!item || !input.required || values[input.name] || !/Loft/.test(entry.class || '')) continue;
    const loose = suggestions.filter(row => row.type === item && !row.consumed && !row.text.startsWith('inputs.')).map(row => row.text);
    if (loose.length >= 2) values[input.name] = `[${loose.join(', ')}]`;
  }
  // A Union (or Subtract, Intersect) adds the newest solid to the part: the target is the earlier body, the tool the newer one (hand build
  // item 40: the flange made last became the target and the lug the tool, so Mirror feature on the union mirrored the wrong solid)
  const target = (entry.inputs || []).find(input => input.name === 'target' && input.type === 'Solid'), tool = (entry.inputs || []).find(input => input.name === 'tool' && input.type === 'Solid');
  if (target && tool && values.target && values.tool) [values.target, values.tool] = [values.tool, values.target];
  // A Union with three or more separate bodies about joins them all: the earliest is the target, the next the tool and the rest Tools.
  // The two newest need not touch (hand build item 47: two bars 10 mm apart, either side of a disc), but all of them together usually do.
  const list = (entry.inputs || []).find(input => input.type === 'List<Solid>');
  if (/Union/.test(entry.class || '') && target && tool && list && !values[list.name]) {
    const loose = suggestions.filter(item => item.type === 'Solid' && !item.consumed && !item.text.startsWith('inputs.')).map(item => item.text);
    if (loose.length >= 3) { values.target = loose[0]; values.tool = loose[1]; values[list.name] = `[${loose.slice(2).join(', ')}]`; }
  }
  // A mirror goes across an origin plane by default (YZ: left and right), not the plane of the last sketch, which is seldom a plane of symmetry
  // Mirror bodies' plane is optional, so it was left empty and the +Y normal was used without a word (TG-222): it starts on YZ too
  if (/Mirror/.test(entry.class || '')) for (const input of entry.inputs || []) if (input.type === 'Plane' && (input.required || /MirrorSolid$/.test(entry.class || '')) && !SHEET_RULES[input.name]) values[input.name] = 'Origin.YZ';
  // Mirror body keeps the body it mirrors (SolidWorks' Mirror bodies does): the panel writes keepOriginal true, so the result is the body and its mirror
  // image in one. The class default stays false, so models already written build as before. Audit PF-009 (2026-12-08)
  if (/(?:^|\.)MirrorSolid$/.test(entry.class || '') && (entry.inputs || []).some(input => input.name === 'keepOriginal')) values.keepOriginal = 'true';
  // A plane that goes with a profile: the plane of the sketch the profile came from (Sketch1.profile -> Sketch1.plane), not the newest plane
  // around, which was often Origin.XY (hand build item 23)
  // Only that one plane, and only from the profile: any Plane input took the module of any other value, so Axis through two planes opened with one
  // plane twice and Extrude to plane with toPlane = the profile's own plane, a zero-length extrude (TG re-check batch A: TG-160, TG-171, TG-208)
  const paired = pairedPlaneInput(entry.inputs || []), owner = paired && values[paired.name] && profilePlaneOwner(entry.inputs || [], values, suggestions);
  if (owner) values[paired.name] = `${owner}.plane`;
  withoutDuplicatePlanes(entry.inputs || [], values);   // guard: no two plane rows start alike
  sketchAxisFor(entry.inputs, values, suggestions);
  return values;
}


// Bodies selected in the Browser or the 3D view before a command that takes several solids (Union: target, tool and the tools list): the
// first fill the Solid inputs in order and the rest go into the List<Solid> input, so three selected bodies make one Union (hand build
// item 22). `selected` are module names; their solid outputs come from the suggestions. Only with two or more bodies selected.
export function selectionBindings(entry, selected = [], suggestions = []) {
  const solids = [...new Set(selected)].map(name => suggestions.find(item => item.type === 'Solid' && item.text.startsWith(`${name}.`))?.text).filter(Boolean);
  const inputs = entry?.inputs || [], single = inputs.filter(input => input.type === 'Solid'), list = inputs.find(input => input.type === 'List<Solid>');
  if (solids.length < 2 || !list) return {};
  if (entry.class === WELD_JOINT) return solids.length === 2 ? { solidsA: `[${solids[0]}]`, solidsB: `[${solids[1]}]` } : {};      // two parts selected, then Weld parts
  const values = {};
  single.forEach((input, index) => { if (solids[index]) values[input.name] = solids[index]; });
  const rest = solids.slice(single.length);
  if (rest.length) values[list.name] = `[${rest.join(', ')}]`;
  return values;
}

// What a new insert panel starts with: the defaults (prefillBindings), the bodies selected when it opened (selectionBindings: they replace
// the default Union's list of every body), then what a Kind change carried over.
export function insertBindings(entry, suggestions = [], document = null, selected = [], carried = {}, scene = sceneNow()) {
  const chosen = selectionBindings(entry, selected, suggestions), base = prefillBindings(entry, suggestions, document);
  const picked = Object.keys(chosen).length ? {} : preselectBindings(entry, selected, suggestions);      // select first, then pick the command: the selection fills the inputs
  if (Object.keys(chosen).length) for (const input of entry?.inputs || []) if (input.type === 'List<Solid>') delete base[input.name];
  // a Mate's Part and Parent are filled by its face clicks, not guessed or taken from a body left selected (Hands-on HA-11, matePicks.js)
  const values = withoutGuessedMateBodies(entry?.class, { ...base, ...picked, ...chosen, ...carried }, carried);
  // GAP-056 (2026-12-13): one part selected is the part to move, so it fills Part and the panel waits for its face. The part's own origin point went into
  // Face on the part before and left Part empty: only a click fills a face. A first click on another part takes over (matePicks.mateClickRow).
  if (isClickMate(entry?.class)) {
    for (const port of ['fromPoint', 'toPoint']) if (!(port in (carried || {}))) delete values[port];
    const parts = [...new Set(selected)].map(name => suggestions.filter(item => item.type === 'Solid' && item.text.startsWith(`${name}.`))).filter(rows => rows.length === 1);
    if (parts.length === 1 && new Set(selected).size === 1 && !('solid' in (carried || {}))) values.solid = parts[0][0].text;
  }
  return { ...values, ...(('operation' in carried) ? cutBindings(entry, values, suggestions) : joinBindings(entry, values, suggestions, scene)) };
}

// What the 3D view on screen tells a new panel: the build's trace (each sketch's plane) and the box round the bodies (metres). Empty outside a browser.
const sceneNow = () => (typeof window === 'undefined' ? {} : { trace: window.mtGuideTrace || null, box: window.mtModelBox || null });

// Merge result on by default when it is plain which body the new feature adds to: the model has exactly one body and the profile's sketch plane meets
// that body (its box, within a hair), as a boss sketched on a face of the part does. The panel then writes operation "join" and the body as the target, and
// the Merge result box shows ticked; anywhere else a new body is still made. The class default ("new") is not changed. Audit PF-003 (2026-12-08)
export function joinBindings(entry, values = {}, suggestions = [], scene = {}) {
  const inputs = entry?.inputs || [], operation = inputs.find(input => input.name === 'operation'), targets = inputs.find(input => input.name === 'targets' && input.type === 'List<Solid>');
  if (!operation || !targets || String(values.operation ?? '').trim() || String(values.targets ?? '').trim()) return {};
  const options = operation.domain?.options;
  if (options && !(options.includes('new') && options.includes('join'))) return {};
  const bodies = suggestions.filter(item => item.type === 'Solid' && !item.consumed && !item.text.startsWith('inputs.') && !item.text.startsWith('Origin.'));
  if (bodies.length !== 1) return {};
  const profile = inputs.find(input => /^(ClosedProfile|Profile)$/.test(input.type || '') && values[input.name]);
  const sketch = profile && /^([A-Za-z_]\w*)\.\w+$/.exec(String(values[profile.name]).trim())?.[1];
  const plane = sketch && sketchPlaneOf(scene.trace, sketch);
  if (!plane || !planeMeetsBox(plane, scene.box)) return {};
  return { operation: '"join"', targets: `[${bodies[0].text}]` };
}

// The Cut button opens Extrude with operation "cut" (Audit PF-004, 2026-12-08): when the model has one body, that body is what it cuts.
export function cutBindings(entry, values = {}, suggestions = []) {
  const targets = (entry?.inputs || []).find(input => input.name === 'targets' && input.type === 'List<Solid>');
  if (!targets || String(values.operation ?? '').trim() !== '"cut"' || String(values.targets ?? '').trim()) return {};
  const bodies = suggestions.filter(item => item.type === 'Solid' && !item.consumed && !item.text.startsWith('inputs.') && !item.text.startsWith('Origin.'));
  return bodies.length === 1 ? { targets: `[${bodies[0].text}]` } : {};
}

// The inputs insertBindings filled in only by guessing from the model's newest outputs of the same type (not chosen: no selection, no
// carried value): {input: value}. The panel marks these rows "filled in for you: check it" instead of a done tick, so a wrong guess (a
// Gusset's three points taken from unrelated points) does not look finished.
export function guessedBindings(entry, suggestions = [], document = null, selected = [], carried = {}) {
  const final = insertBindings(entry, suggestions, document, selected, carried);
  const chosen = { ...selectionBindings(entry, selected, suggestions), ...preselectBindings(entry, selected, suggestions), ...carried };
  // a Merge result ticked for you (joinBindings) is a guess too: its body row says "check it"
  // and so is the body a Cut takes (cutBindings)
  const guessedTargets = final.targets && ((final.operation === '"join"' && !('operation' in chosen)) || (final.operation === '"cut"' && !('targets' in chosen)));
  const base = { ...prefillBindings(entry, suggestions, document), ...(guessedTargets ? { targets: final.targets } : {}) };
  const sole = soleBodyInput(entry)?.name;   // the model's one body (TG-204): no other body could be meant
  return Object.fromEntries(Object.entries(base).filter(([name, value]) => final[name] === value && !(name in chosen) && !(name === 'keepOriginal' && /MirrorSolid$/.test(entry?.class || '')) && name !== sole));   // Mirror's Keep original is a set choice (PF-009), not a guess from the model
}

// Workspaces change only the ribbon: which tabs are offered. The model, history, selection and views stay put.
// A tab that belongs to no workspace here (a new context tab) is shown in every workspace.
export const WORKSPACES = [
  // Design holds everything a part or assembly is modelled with, as SolidCraft's one Design workspace does. All its tabs show; `optional` are the
  // process tabs, grouped apart in the + menu beside the tabs, where any tab can be hidden.
  // The workspace menu (2026-12-19, the user's choice E): Agentic first, then the workspaces in the order a product goes through them, then Learn;
  // `group` puts a plain divider between the three (no headings).
  // Exchange was dissolved on 2026-12-19 (docs/audits/EXCHANGE_AUDIT_2026-12-19.md): Import and Export are in the File menu and Design > Insert,
  // whose Bring in group already had every 'as a feature' reader; Divide faces and Restrict geometry moved to Insert > Output.
  // Make (checks, flat patterns, cut lists, bills) reads the model and reports, like Analysis: it stays in Review; Production holds the same outputs by stage
  { id: 'agentic', group: 'agents', label: 'Agentic', tabs: ['ag_assist', 'ag_agents', 'ag_trial', 'ag_brief', 'ag_versions', 'ag_feedback'] },   // the agents, their runs and the project they work on; Ask (the chat's questions about the open model) is here too since 2026-12-19; Set up is in Optimise
  { id: 'design', group: 'work', label: 'Design', tabs: ['sketch', 'model', 'geometry', 'surface', 'assemble', 'insert', 'sheetmetal', 'weldments', 'plastic', 'threads', 'drilling', 'pipes', 'cables'], optional: ['sheetmetal', 'weldments', 'plastic', 'threads', 'drilling', 'pipes', 'cables'] },
  // Analysis (2026-12-23): measuring and checking the model, right after Design, and since 2026-12-24 its strength and heat too; Review signs it off, Simulation moves it
  { id: 'analysis', group: 'work', label: 'Analysis', tabs: ['inspect', 'an_check', 'an_surface', 'sim_statics', 'an_thermal'] },
  { id: 'review', group: 'work', label: 'Review', tabs: ['model_check', 'drawing_check', 'make', 'manage', 'whatif', 'view'] },
  { id: 'simulation', group: 'work', label: 'Simulation', tabs: ['sim_kinematics', 'sim_motion'] },
  { id: 'optimise', group: 'work', label: 'Optimise', tabs: ['ag_act', 'opt_study', 'opt_run', 'opt_results'] },
  { id: 'robotics', group: 'work', label: 'Robotics', tabs: ['robo_robot', 'robo_kin', 'robo_manip', 'robo_program', 'robo_nav', 'robo_control', 'robo_sense', 'robo_twin', 'robo_learn'] },
  { id: 'production', group: 'work', label: 'Production', tabs: ['prod_build', 'prod_prepare', 'prod_cut', 'prod_machine', 'prod_print', 'prod_packaging', 'prod_decals'] },
  { id: 'documents', group: 'work', label: 'Documents', tabs: ['doc_all', 'doc_standards', 'drawing', 'doc_reports', 'doc_changes', 'doc_messages', 'doc_manuals', 'ag_diagrams', 'doc_presentations'] },
  { id: 'learn', group: 'learn', label: 'Learn', tabs: ['learn'] },
];



// The process tab (Sheet, Weldments ...) a model has just gained: a feature of that kind added to the model already open. A model just opened,
// the app starting, or the list of another model is not a gain: the ribbon then stays where the person left it. (Every load of a sheet-metal
// part used to count as a gain, so opening one, or starting the app with one open, threw the person out of the workspace they were in into Design.)
// It only brings a tab of the workspace in front: a gained tab of another workspace waits there; the workspace never changes on its own.
export function gainedTab(before, now, workspaceId) {
  if (!before?.path || !now?.path || before.path !== now.path) return null;
  const mine = WORKSPACES.find(item => item.id === workspaceId)?.tabs || [];
  return (now.tabs || []).find(id => !(before.tabs || []).includes(id) && mine.includes(id)) || null;
}

// The groups that show only when their setting is on (off by default): [{ setting, label, tab, space }], for the + menu, Preferences and the search.
export const OPTIONAL_TOOLS = COMMAND_TABS.flatMap(tab => tab.panels.filter(panel => panel.optional).map(panel => ({ setting: panel.optional, label: panel.label, tab: tab.id, space: WORKSPACES.find(item => item.tabs.includes(tab.id))?.id })));
export const withOptionalTools = (tabs, settings = {}) => tabs.map(tab => (tab.panels.some(panel => panel.optional) ? { ...tab, panels: tab.panels.filter(panel => !panel.optional || settings[panel.optional] === true) } : tab));

export const workspaceOf = tabId => WORKSPACES.find(item => item.tabs.includes(tabId))?.id;
export const workspaceTabs = (workspaceId, tabs) => {
  const space = WORKSPACES.find(item => item.id === workspaceId);
  if (!space) return tabs;
  // in the workspace's own order (2026-12-13): in the order of the whole table, Review opened on Drawing check, an empty page for a model with no drawing
  const place = item => (at => at === -1 ? space.tabs.length : at)(space.tabs.indexOf(item.id));
  return tabs.filter(item => space.tabs.includes(item.id) || !workspaceOf(item.id)).sort((a, b) => place(a) - place(b));
};

// The "kind" of each insert command that has one ("Whole body", "A feature", "Several features"), by class: what tells Mirror, Mirror feature and Mirror features apart.
export function kindsByClass() {
  const kinds = new Map();
  for (const tab of COMMAND_TABS) for (const panel of tab.panels) for (const command of [...panel.commands, ...(panel.more || [])]) if (command.kind && command.class) kinds.set(command.class, command.kind);
  return kinds;
}


// The ribbon commands that run a model action (Drive joints, Interference, Capture position ...), once each, for the command palette: { action, label, tab, panel, tip }.
// Only the actions that work on the open model: parameters:*, inspect:*, manage:*, pipes:* (Line list check), and the file exports (export:*, except the ones that need a picked sketch).
// The pages of the Agentic workspace for the search (Ctrl+K): each ribbon button that opens one, and two ways into Proposals that have no button.
export function agenticPages() {
  const rows = COMMAND_TABS.flatMap(tab => tab.panels || []).flatMap(panel => panel.commands || []).filter(command => /^agentic:[a-z]+$/.test(command.action || ''));
  const pages = [...new Map(rows.map(command => [command.action, { action: command.action, label: `Agentic: ${command.label}`, tip: command.tip || '' }])).values()];
  return [...pages,
    { action: 'agentic:proposals:tree', label: 'Agentic: Missions (the runs as a tree)', tip: 'The runs on Proposals, one entry per ask: variants side by side, continued and handed-over runs under the run they continued.' },
    { action: 'agentic:proposals:ask', label: 'Agentic: Ask an agent', tip: 'Ask an agent to change the open model on a draft; you apply or reject what it proposes.' }];
}

// The ribbon's actions that Ctrl+K lists. Model sizes and the display styles were missing, so a search for "Model sizes" found only "Close tab: Sizes" (2026-12-14).
// Actions that need something picked first (module:, sketch:) and the view commands with their own rows stay out.
const PALETTE_ACTIONS = /^(parameters:|inspect:|manage:|export:|pipes:|style:|rules:|dimensions$|projection$|setting:graphics\.|setting:layout\.nav|motion:(clashes|sweep|drop)$)/;

export function ribbonActions() {
  const seen = new Set(), out = [];
  for (const tab of COMMAND_TABS) for (const panel of tab.panels || []) for (const command of panel.commands || []) {
    const action = command.action, key = command.target ? `${action}:${JSON.stringify(command.target)}` : action;   // one Preview action, many outputs: each its own row
    if (!action || !PALETTE_ACTIONS.test(action) || action === 'export:sketchdxf' || seen.has(key)) continue;
    seen.add(key); out.push({ action, label: command.label, tab: tab.label, panel: panel.label, tip: command.tip, ...(command.target ? { target: command.target, key } : {}) });
  }
  return out;
}
