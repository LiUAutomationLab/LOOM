// What an empty or overridden row of a sheet-metal panel really builds with (hands-on pass, 2026-12-08). The rows said the class default, which is
// not what the build uses:
//   HS-10  Base flange with a Sheet rule: the rule sets thickness, bend radius and K-factor (geometry_sheet.base), but the rows still read 2 mm.
//   HS-06  Edge flange (and Jog, Miter flange, Wall bend, ...): an empty bend radius is the sheet's own (`... or sheet['radius']` in the kernel),
//          not the "default 0 mm" the row said.
//   HS-05  Hem: an empty gap is the sheet rule's hemGap, else 0.5 mm (geometry_sheet.hem); the row said only "number in mm, or an expression".
// Pure functions over the MT text, so the rules are tested without a browser; ModuleForm.jsx puts the words in the rows.
import { evaluateLength, readNames } from './guideHandles.js';

const short = cls => String(cls || '').split('.').pop();
const unquote = text => String(text ?? '').trim().replace(/^"|"$/g, '');
const isSheetClass = cls => /(^|\.)SheetMetal\./.test(String(cls || ''));

// The rows a named rule sets on the classes that take one (BaseFlange, PathFlange, SheetFromDxf), with the rule pack's field for each.
const RULE_ROWS = { thickness: 'thickness', bendRadius: 'bendRadius', kFactor: 'kFactor' };
// The class defaults of the classes a sheet starts at, in metres (the library's .mt files; test-sheet-row-words checks they still agree).
const START_DEFAULTS = {
  BaseFlange: { thickness: 0.002, bendRadius: 0.002 }, PathFlange: { thickness: 0.002, bendRadius: 0.002 }, SheetFromDxf: { thickness: 0.002, bendRadius: 0.002 },
  SheetMetalFlange: { thickness: 0.002, bendRadius: 0.002 }, ConvertToSheet: { bendRadius: 0.002 },
};
export const HEM_GAP_DEFAULT = 0.0005;   // metres: geometry_sheet.hem without a rule hemGap

const escapeName = name => String(name).replace(/[^\w]/g, '');
function assigned(source, name, field) {
  const match = new RegExp(String.raw`(?:^|[;{}\s])${escapeName(name)}\.${field}\s*=\s*([^;]+);`).exec(source);
  return match ? match[1].trim() : null;
}
function classOf(source, name) {
  return new RegExp(String.raw`\bmodule\s+([\w.]+)\s+${escapeName(name)}\s*;`).exec(source)?.[1] || null;
}

// Whether a rule is chosen: its row has a name in it.
export const ruleChosen = values => Boolean(unquote(values?.rule));

// The module a sheet starts at, followed back from a reference such as `walls.solid`: through each feature's `sheet` (or, for a plain operation
// such as HoleSolid, its `solid`) to the first module that takes neither. { name, cls, values: (field) => text | null } or null.
export function sheetStart(source, reference) {
  const text = String(source ?? '');
  let name = /^\s*([A-Za-z_]\w*)\.[A-Za-z_]\w*\s*$/.exec(String(reference ?? ''))?.[1];
  for (let hops = 0; name && hops < 50; hops++) {
    const cls = classOf(text, name);
    if (!cls) return null;
    const next = assigned(text, name, 'sheet') ?? assigned(text, name, 'solid');
    const upstream = next && /^\s*([A-Za-z_]\w*)\.[A-Za-z_]\w*\s*$/.exec(next)?.[1];
    if (!upstream) return { name, cls, field: field => assigned(text, name, field) };
    name = upstream;
  }
  return null;
}

// A rule's value for one row: a number in the row's own terms (metres for a length, a ratio for kFactor), or null when the rule is not known here.
function ruleValue(rules, rule, row) {
  const values = rules?.[rule];
  const raw = values && Number(values[RULE_ROWS[row] || row]);
  if (!Number.isFinite(raw)) return null;
  return row === 'kFactor' ? raw : raw / 1000;   // the rule pack holds millimetres
}

// The sheet's settings a later feature builds with: { thickness, bendRadius, rule, hemGap } (metres; a value is null when the text does not say it plainly).
export function sheetSettings(source, reference, rules = {}) {
  const start = sheetStart(source, reference);
  if (!start || !isSheetClass(start.cls)) return null;
  const names = readNames(source), defaults = START_DEFAULTS[short(start.cls)] || {};
  const rule = unquote(start.field('rule'));
  const own = field => {
    if (rule && field in RULE_ROWS) return ruleValue(rules, rule, field);
    const text = start.field(field);
    if (text === null) return defaults[field] ?? null;
    const value = evaluateLength(text, names);
    return Number.isFinite(value) ? value : null;
  };
  const hemGap = rule ? ruleValue(rules, rule, 'hemGap') : null;
  const radii = rule && Array.isArray(rules?.[rule]?.radii) ? rules[rule].radii.map(Number).filter(Number.isFinite) : [];   // a gauge rule's tool radii, mm (SM-007)
  return { thickness: own('thickness'), bendRadius: own('bendRadius'), rule, hemGap, radii };
}

// The placeholder of a sheet-metal row, or null to keep the usual one. `inputs` are the names of the class's inputs, `source` the model's MT,
// `rules` the sheet_rules pack ({ name: { thickness, bendRadius, kFactor, hemGap, ... } }, millimetres) and `shown` turns '0.0015 m' into the panel's units.
// `measured` is what Convert to sheet metal read from its solid ({ thickness } in metres, or { why }; sheetMeasure.js), null until it is in.
export function sheetRowWords(cls, rowName, values = {}, { inputs = [], source = '', rules = {}, shown = text => text, measured = null } = {}) {
  if (!isSheetClass(cls)) return null;
  const length = metres => shown(`${Number(metres.toPrecision(8))} m`);
  // HS-10: a rule sets these rows; what they hold is not used
  if (ruleOverrides(cls, rowName, values, inputs)) {
    const value = ruleValue(rules, unquote(values.rule), rowName);
    return value === null ? 'from the rule' : `from the rule: ${rowName === 'kFactor' ? value : length(value)}`;
  }
  // SM-024 (audit, 2026-12-08): Convert to sheet metal measures the thickness from the solid unless one is given
  if (short(cls) === 'ConvertToSheet' && rowName === 'thickness') {
    // round 3 (2026-12-09): the measured value itself, live, once the picked solid has been read
    if (Number.isFinite(measured?.thickness)) return `empty: measured ${length(measured.thickness)}`;
    if (measured?.why) return 'empty: this solid does not read as sheet metal';
    return 'empty: measured from the solid';
  }
  if (!inputs.includes('sheet')) return null;   // a sheet's own start (Base flange) keeps its class defaults
  // HS-06: an empty bend radius is the sheet's
  if (rowName === 'bendRadius') {
    const settings = sheetSettings(source, values.sheet, rules), radius = settings?.bendRadius;
    const tools = settings?.radii?.length ? ` (the rule's tools: ${settings.radii.join(', ')} mm)` : '';   // SM-007: a gauge rule's radii
    return Number.isFinite(radius) ? `the sheet's: ${length(radius)}${tools}` : `the sheet's bend radius${tools}`;
  }
  // HS-05: an empty hem gap is the rule's hem gap, else 0.5 mm
  if (short(cls) === 'Hem' && rowName === 'gap') {
    const gap = sheetSettings(source, values.sheet, rules)?.hemGap;
    return Number.isFinite(gap) ? `empty: the rule's ${length(gap)}` : `empty: ${length(HEM_GAP_DEFAULT)} (or the sheet rule's hem gap)`;
  }
  return null;
}

// The rows a rule overrides on this panel: shown empty and read-only, with sheetRowWords saying the rule's value (HS-10).
export const ruleOverrides = (cls, rowName, values = {}, inputs = []) => isSheetClass(cls) && rowName in RULE_ROWS && inputs.includes('rule') && ruleChosen(values);

// Choosing a rule clears what it overrides, so the MT does not keep a thickness the build ignores (and the panel does not show it).
export function withRule(cls, values = {}) {
  if (!isSheetClass(cls) || !ruleChosen(values)) return values;
  const out = { ...values };
  for (const row of Object.keys(RULE_ROWS)) if (row in out) out[row] = '';
  return out;
}
