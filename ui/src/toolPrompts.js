// What each row of a tool's panel asks for, in the user's words, where the general hint ("Click a face, edge or corner") does not say which
// one or why (tool guide audit 2026-11-21). Keyed by the class's own name, then the input. A row not listed keeps the general hint.
import * as weld from './toolPromptsWeld.js';
import * as mates from './toolPromptsMates.js';
import * as axis from './toolPromptsAxis.js';
import * as hints from './toolPromptsHints.js';
import * as sheet from './toolPromptsSheet.js';   // Audit SM-004 (2026-12-08)
import * as rows from './toolPromptsRows.js';     // tool guide re-check batch G (2026-12-09)
import * as route from './toolPromptsRoute.js';   // tool guide batch D (2026-12-09): pipe and cable rows by clicks
import * as construction from './toolPromptsConstruction.js';   // tool guide batch I (2026-12-09): merged row by row, below
import * as place from './toolPromptsPlace.js';   // tool guide batch F (2026-12-09)
import { PLACE_LABELS, PLACE_PROMPTS } from './placeBindings.js';   // a part's place rows, on any class (AS-014 follow-up)

// A hint says what to click or type, in the user's words, and what it is for: "Click the side of the column", not "Click a face".
const OWN_PROMPTS = {
  GussetAtFaces: {
    faceA: 'Click the first face the gusset joins: the side of the column (or member) it braces. A round tube works too.',
    faceB: 'Click the second face: the plate or member it stands on (the top of the base plate). The gusset fills the corner between the two.',
    solid: 'The body with the first face. Clicking the face fills it.',
    other: 'Only when the second face is on another body: click that body (or its face).',
    legA: 'How far the gusset runs along the first face (up the column). 0 fits it: twice the other leg.',
    legB: 'How far it runs along the second face (out across the plate). 0 fits it: to 5 mm short of the plate edge.',
    clip: 'How much of the inside corner is cut off, to leave room for the weld.',
  },
};

// Row names for those rows, where the input's own name says too little ("Faces" twice for a Gusset's two faces)
const OWN_LABELS = {
  GussetAtFaces: { faceA: 'First face (column side)', faceB: 'Second face (plate)', solid: 'Body', other: 'Other body', legA: 'Leg along first face', legB: 'Leg along second face' },
};
// toolPromptsRows.js adds rows to classes the other files already cover (Coil, Thread...), so it is merged row by row, not class by class
const addRows = (table, extra) => ({ ...table, ...Object.fromEntries(Object.entries(extra).map(([name, more]) => [name, { ...(table[name] || {}), ...more }])) });
// a class's rows from a later file replace those rows only, not the class's other rows
const mergeRows = (base, more) => Object.fromEntries(Object.entries(more).map(([cls, rows]) => [cls, { ...(base[cls] || {}), ...rows }]));
// a class named in construction keeps the rows the other files give it; construction's rows win
const rowByRow = (base, more) => ({ ...base, ...Object.fromEntries(Object.entries(more).map(([cls, rows]) => [cls, { ...(base[cls] || {}), ...rows }])) });
export const TOOL_PROMPTS = rowByRow(rowByRow(addRows({ ...hints.PROMPTS, ...mergeRows(hints.PROMPTS, route.PROMPTS), ...weld.PROMPTS, ...mates.PROMPTS, ...axis.PROMPTS, ...sheet.PROMPTS, ...OWN_PROMPTS }, rows.PROMPTS), construction.PROMPTS), place.PROMPTS);   // place (batch F): Boss, Hole ... keep their other rows' hints
export const TOOL_LABELS = rowByRow(rowByRow(addRows({ ...hints.LABELS, ...mergeRows(hints.LABELS, route.LABELS), ...weld.LABELS, ...mates.LABELS, ...axis.LABELS, ...sheet.LABELS, ...OWN_LABELS }, rows.LABELS), construction.LABELS), place.LABELS);

export const toolLabelFor = (className, port) => TOOL_LABELS[String(className || '').split('.').pop()]?.[port] || PLACE_LABELS[port] || '';

export const toolPromptFor = (className, port) => TOOL_PROMPTS[String(className || '').split('.').pop()]?.[port] || PLACE_PROMPTS[port] || '';
