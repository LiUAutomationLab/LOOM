# UI glossary

One word per idea on screen (Audit X-006, 2026-12-08). The MT language, class names and code keep their own names; this is about what a
person reads in the ribbon, panels, prompts and messages. The lint `ui/test-ui-glossary.mjs` checks the ribbon's labels, tips and
"use" lines and the tool prompts against `ui/src/uiGlossary.js`; add a word there when a new clash is found.

| Say | Not | Meaning |
|---|---|---|
| relation | sketch constraint, geometric constraint, rule, mark | A rule between sketch items (coincident, parallel, tangent, equal...). The sketch's Relations list, the AutoConstrain tool's tip and the relation chips all say "relation". |
| Constraints (optimiser only) | | The limits of an optimisation study. A different idea from a sketch relation, so the word stays there. |
| mate | constraint, joint (for a fixed placement) | How a part sits on another in an assembly. A *joint* is a mate that lets the part move (revolute, slider...). |
| Reverse | Flip, Invert, Opposite | A feature goes the other way along its own direction (extrude, revolve, cut). Clicking the direction arrow turns Reverse over. |
| Flip | Reverse | Mirror a picked side or an item about a line (flip a dimension side, flip a fillet's side, Flip in the sketch). |
| Horizontal / Vertical | level, upright, across, up | Sketch relations and dimension directions in the sketch plane. Plain-words prompts may say "level" or "upright" to explain them. |
| Aligned | slanted, true length | A dimension measured along the line between its two points. |
| centre, colour, optimise, minimise, metre | center, color, optimize, minimize, meter | British spelling everywhere on screen. Code, CSS and file names keep the spelling they need (`textAlign: 'center'`). |
| Bend table | bend chart, gauge table | The sheet-metal table of bend allowances per thickness and radius. |
| K-factor | k factor, K factor | Where the neutral line sits in a bend, as a share of the thickness. |
| bend up / bend down | bend out / bend in | Which side of the sheet a flange or hem goes, seen from the face picked. |
| Rebuild all | Regenerate, Compute all (in prompts) | Build the whole model again (Ctrl+Q). The ribbon button keeps its "Compute all" label. |
| Fit | Zoom to fit, Zoom all | Show the whole model (F6, and F in the SolidWorks keys). |
| S bar | shortcut box, radial menu | The ring of commands under the pointer (S key, or a right-button drag for the gesture ring). |

## Words the lint lets through

`AutoConstrain` (a tool name), `Constrain` (the `Geometry.Joints.Constrain` class) and `Constraints` (the optimiser's limits). They are
listed in `ALLOWED` in `ui/src/uiGlossary.js`.
