import { typedSize } from '../typedSizes.js';
// Configuration rules, the configuration table and the parameter graph (Manage > Parameters and Configurations). Pure helpers: the dialogs
// in ParametersDialog.jsx use them and test-p6.mjs tests them.
const RULES_KEY = 'mt-studio.config-rules.v1:';
const guard = (fn, fallback) => { try { return fn(); } catch { return fallback; } };
const defaultStorage = () => { try { return window.localStorage; } catch { return null; } };

// Units a parameter value or a rule may be written in, to SI (metres, radians, kilograms).
const UNITS = { m: 1, mm: 0.001, cm: 0.01, um: 1e-6, in: 0.0254, ft: 0.3048, deg: Math.PI / 180, rad: 1, kg: 1, g: 0.001, N: 1, kN: 1000, s: 1, '%': 0.01 };

// A value as written in MT ("40 mm", "2.5", "30 deg") as a number in SI, or null when it is an expression of its own.
export function valueOf(text) {
  const found = /^\s*(-?\d+(?:\.\d*)?(?:[eE][-+]?\d+)?|-?\.\d+)\s*([A-Za-z%]+)?\s*$/.exec(String(text ?? ''));
  if (!found) return null;
  if (found[2] && !(found[2] in UNITS)) return null;
  return Number(found[1]) * (found[2] ? UNITS[found[2]] : 1);
}

function tokens(text) {
  const out = [], pattern = /\s*(?:(\d+(?:\.\d*)?(?:[eE][-+]?\d+)?|\.\d+)\s*(mm|cm|um|m|in|ft|deg|rad|kg|g|kN|N|s|%)?(?![A-Za-z_])|([A-Za-z_][A-Za-z0-9_]*)|(<=|>=|==|!=|&&|\|\||[-+*/()<>!]))/y;
  let at = 0;
  while (at < text.length) {
    if (!text.slice(at).trim()) break;
    pattern.lastIndex = at;
    const found = pattern.exec(text);
    if (!found) throw new Error(`I do not understand "${text.slice(at).trim()}"`);
    at = pattern.lastIndex;
    if (found[1] !== undefined) out.push({ kind: 'number', value: Number(found[1]) * (found[2] ? UNITS[found[2]] : 1) });
    else if (found[3] === 'if' && !out.length) continue;   // "if A then B": the condition and the action of a rule
    else if (found[3] !== undefined) out.push(['and', 'or', 'not', 'then', 'implies'].includes(found[3]) ? { kind: 'op', value: { and: '&&', or: '||', not: '!', then: '=>', implies: '=>' }[found[3]] } : { kind: 'name', value: found[3] });
    else out.push({ kind: 'op', value: found[4] });
  }
  return out;
}

// Evaluate a rule ("length >= 2 * width", "height < 100 mm and width > 20 mm") against values {name: number in SI}: true or false, or an Error
// thrown with the reason (an unknown parameter, a typing slip).
export function evaluateRule(text, values) {
  const list = tokens(String(text || ''));
  let at = 0;
  const peek = () => list[at], take = () => list[at++];
  const expect = op => { const next = take(); if (!next || next.value !== op) throw new Error(`"${op}" is missing`); };
  function primary() {
    const next = take();
    if (!next) throw new Error('The rule ends too soon');
    if (next.kind === 'number') return next.value;
    if (next.kind === 'name') { if (!(next.value in values)) throw new Error(`No parameter called ${next.value} with a value`); return values[next.value]; }
    if (next.value === '(') { const inner = or(); expect(')'); return inner; }
    if (next.value === '-') return -primary();
    if (next.value === '!') return !truth(primary());
    throw new Error(`"${next.value}" cannot stand there`);
  }
  function product() { let value = primary(); while (peek()?.value === '*' || peek()?.value === '/') value = take().value === '*' ? value * primary() : value / primary(); return value; }
  function sum() { let value = product(); while (peek()?.value === '+' || peek()?.value === '-') value = take().value === '+' ? value + product() : value - product(); return value; }
  function compare() {
    let value = sum();
    while (['<', '<=', '>', '>=', '==', '!='].includes(peek()?.value)) {
      const op = take().value, right = sum(), close = Math.abs(value - right) <= 1e-9 * Math.max(1, Math.abs(value), Math.abs(right));
      value = { '<': value < right && !close, '<=': value <= right || close, '>': value > right && !close, '>=': value >= right || close, '==': close, '!=': !close }[op];
    }
    return value;
  }
  function and() { let value = compare(); while (peek()?.value === '&&') { take(); const right = compare(); value = truth(value) && truth(right); } return value; }
  function or() { let value = and(); while (peek()?.value === '||') { take(); const right = and(); value = truth(value) || truth(right); } return value; }
  const truth = value => (typeof value === 'boolean' ? value : value !== 0);
  // A condition and an action: "if width > 50 mm then length >= 2 * width" holds when the condition does not, or when the action does.
  function implies() {
    const condition = or();
    if (peek()?.value !== '=>') return condition;
    take();
    const action = or();
    if (typeof condition !== 'boolean' || typeof action !== 'boolean') throw new Error('Both sides of then must compare: use <, <=, >, >=, == or !=');
    return !condition || action;
  }
  const result = implies();
  if (at < list.length) throw new Error(`"${list[at].value}" is left over`);
  if (typeof result !== 'boolean') throw new Error('A rule must compare: use <, <=, >, >=, == or !=');
  return result;
}

// The numbers a configuration gives, over the model's current values: what its rules are checked against.
export function valuesFor(configuration, parameters = []) {
  const values = {};
  for (const row of parameters) { const value = valueOf(row.default); if (value !== null) values[row.name] = value; }
  for (const [name, text] of Object.entries(configuration?.values || {})) { const value = valueOf(text); if (value !== null) values[name] = value; }
  return values;
}

// Each rule's verdict for one configuration: [{ rule, ok, error }]. A rule is its text, or { rule, enabled } as the file keeps it: a disabled one
// is not checked.
export const ruleText = rule => (typeof rule === 'string' ? rule : rule?.rule || '');
export const activeRules = rules => rules.filter(rule => typeof rule === 'string' || rule?.enabled !== false).map(ruleText);
export function checkRules(rules, configuration, parameters) {
  const values = valuesFor(configuration, parameters);
  return activeRules(rules).map(rule => { try { return { rule, ok: evaluateRule(rule, values) }; } catch (error) { return { rule, ok: false, error: error.message }; } });
}

export function readRules(path, storage = defaultStorage()) {
  return guard(() => { const rows = JSON.parse(storage.getItem(RULES_KEY + path) || '[]'); return Array.isArray(rows) ? rows.filter(row => typeof row === 'string') : []; }, []);
}

export function writeRules(path, rules, storage = defaultStorage()) {
  const clean = [...new Set(rules.map(rule => String(rule).trim()).filter(Boolean))].slice(0, 40);
  guard(() => storage.setItem(RULES_KEY + path, JSON.stringify(clean)));
  return clean;
}

// The configuration table: one row per configuration, one column per parameter any configuration sets (then the rest of the model's).
export function tableColumns(configurations, parameters = []) {
  const used = new Set(configurations.flatMap(row => Object.keys(row.values || {})));
  return [...parameters.filter(row => used.has(row.name)).map(row => row.name), ...parameters.filter(row => row.default && !used.has(row.name)).map(row => row.name)];
}

// The same columns with those that tell the configurations apart first: a table of eleven that agree hides the two that do not.
export function variedFirst(configurations, columns) {
  const varies = name => new Set(configurations.map(row => String(row.values?.[name] ?? '').trim())).size > 1;
  return [...columns.filter(varies), ...columns.filter(name => !varies(name))];
}

// One cell changed: an empty cell leaves that parameter out of the configuration (it keeps the model's value), as SolidWorks' "not configured".
export function setCell(configurations, name, parameter, text) {
  return configurations.map(row => {
    if (row.name !== name) return row;
    const values = { ...row.values };
    if (String(text ?? '').trim()) values[parameter] = typedSize(String(text).trim()); else delete values[parameter];
    return { ...row, values };
  });
}

export function tableCsv(configurations, columns, extra = []) {
  const cell = text => (/[",\n]/.test(String(text)) ? `"${String(text).replace(/"/g, '""')}"` : String(text));
  return [['configuration', ...columns, ...extra.map(columnLabel)], ...configurations.map(row => [row.name, ...columns.map(column => row.values?.[column] ?? ''), ...extra.map(column => extraCell(row, column))])]
    .map(line => line.map(cell).join(',')).join('\n') + '\n';
}

// What else a configuration can vary besides parameters (SolidCraft's Configure: features, materials, appearances): one column per module,
// { kind: 'features' | 'materials' | 'appearances', module }. A feature cell is true (suppressed) or false (built); the others are a material name or
// a colour. A cell left empty is not configured: the model keeps what it has.
export const EXTRA_KINDS = { features: 'Suppress', materials: 'Material', appearances: 'Appearance' };
export const columnLabel = column => `${EXTRA_KINDS[column.kind]} ${column.module}`;
export function extraColumns(configurations, added = []) {
  const seen = new Map();
  const used = configurations.flatMap(row => Object.keys(EXTRA_KINDS).flatMap(kind => Object.keys(row[kind] || {}).map(module => ({ kind, module }))));
  for (const column of [...used, ...added]) if (EXTRA_KINDS[column.kind] && column.module) seen.set(`${column.kind}:${column.module}`, column);
  return [...seen.values()];
}
export function extraCell(row, column) {
  const value = row?.[column.kind]?.[column.module];
  if (column.kind === 'features') return value === true ? 'suppressed' : value === false ? 'built' : '';
  return value ?? '';
}
export function setExtraCell(configurations, name, column, text) {
  return configurations.map(row => {
    if (row.name !== name) return row;
    const table = { ...(row[column.kind] || {}) }, value = String(text ?? '').trim();
    if (!value) delete table[column.module];
    else table[column.module] = column.kind === 'features' ? value === 'suppressed' : value;
    const next = { ...row, [column.kind]: table };
    if (!Object.keys(table).length) delete next[column.kind];
    return next;
  });
}
// The modules a column of each kind may name: any feature can be suppressed; a material column needs a class with a material input, an
// appearance column one with a colour.
const MATERIAL_CLASSES = /\.(AssignMaterial|AssignMaterialItem)$/, APPEARANCE_CLASSES = /\.(FaceAppearance|BodyAppearance)$/;
export function columnModules(kind, modules = []) {
  const live = modules.filter(row => row.name);
  if (kind === 'materials') return live.filter(row => MATERIAL_CLASSES.test(row.class || '')).map(row => row.name);
  if (kind === 'appearances') return live.filter(row => APPEARANCE_CLASSES.test(row.class || '')).map(row => row.name);
  return live.map(row => row.name);
}
// Mates have no column of their own kind: a value of a mate becomes a parameter the mate reads (size.parameter), and every parameter is a column (DM-136).
const MATE = /^Geometry\.(?:Joints\.|Assembly\.(?:Mate|Constrain|.*Joint))/, MATE_VALUES = /^(?:angle|offset|offsetX|offsetY|spin|tilt|distance)(?:Min|Max)?$/;
export const mateModules = (modules = []) => modules.filter(row => row.name && !row.suppressed && MATE.test(row.class || ''));
// `classes`: { class name: its inputs }. [{ module, field, text }], leaving out a value that a parameter gives already
export function mateValues(modules = [], classes = {}) {
  return mateModules(modules).flatMap(row => (classes[row.class] || []).filter(input => (input.type === 'Length' || input.type === 'Angle') && MATE_VALUES.test(input.name))
    .map(input => ({ module: row.name, field: input.name, text: String(row.bindings?.[input.name] ?? input.default ?? '').trim() })).filter(value => value.text && !/inputs\./.test(value.text)));
}
// What applying a configuration would change now, one row each: { name, from, to } for a value, and `kind` for a feature, material or appearance.
export function configurationChangeRows(configuration, parameters = [], modules = []) {
  const now = new Map(parameters.map(row => [row.name, String(row.default ?? '').trim()]));
  const byName = new Map(modules.map(row => [row.name, row]));
  const out = Object.entries(configuration.values || {}).filter(([name, value]) => now.has(name) && now.get(name) !== String(value).trim()).map(([name, value]) => ({ kind: 'values', name, from: now.get(name), to: String(value).trim() }));
  for (const [module, suppressed] of Object.entries(configuration.features || {}))
    if (byName.has(module) && Boolean(byName.get(module).suppressed) !== suppressed) out.push({ kind: 'features', name: module, from: suppressed ? 'built' : 'suppressed', to: suppressed ? 'suppressed' : 'built' });
  for (const [kind, port] of [['materials', 'material'], ['appearances', 'colour']]) {
    for (const [module, value] of Object.entries(configuration[kind] || {})) {
      const bindings = byName.get(module)?.bindings || {}, bound = String(bindings[port] ?? bindings.color ?? '').trim();
      if (byName.has(module) && bound !== JSON.stringify(value)) out.push({ kind, name: `${module} ${port}`, from: bound.replace(/^"|"$/g, ''), to: String(value) });
    }
  }
  return out;
}
// The same as short phrases.
export const configurationDiff = (configuration, parameters = [], modules = []) => configurationChangeRows(configuration, parameters, modules)
  .map(row => row.kind === 'features' ? `${row.to === 'suppressed' ? 'suppress' : 'build'} ${row.name}` : `${row.name} → ${row.to}`);

// An earlier configuration that holds exactly the same things, by name: two such rows are one variant twice, which the window says.
const held = row => JSON.stringify(['values', ...Object.keys(EXTRA_KINDS)].map(kind => Object.entries(row[kind] || {}).map(([name, value]) => [name, String(value).trim()]).sort()));
export function sameAsEarlier(configurations, name) {
  const at = configurations.findIndex(row => row.name === name);
  return at < 1 ? '' : configurations.slice(0, at).find(row => held(row) === held(configurations[at]))?.name || '';
}
// A configuration set to new values in its own place (what it says about features, materials and appearances stays).
export const updatedRow = (rows, name, values) => rows.map(row => (row.name === name ? { ...row, values } : row));
// A configuration renamed, or an { error } in words.
export function renamedRows(rows, name, next) {
  const clean = String(next || '').trim().slice(0, 40);
  if (!clean) return { error: 'A configuration needs a name.' };
  if (clean !== name && rows.some(row => row.name === clean)) return { error: `There is already a configuration called ${clean}.` };
  return { rows: rows.map(row => (row.name === name ? { ...row, name: clean } : row)) };
}

// The rows to show and where they live: the file's own table when it has one, else rows kept in this browser by an older LOOM
// (shown so they are not lost; the next change writes them into the file).
export function tableSource(document, legacyRows = [], legacyRules = []) {
  const rows = document?.configurations, rules = document?.configuration_rules;
  const inFile = Boolean(rows?.length || rules?.length);
  return { inFile, rows: inFile ? rows || [] : legacyRows, rules: inFile ? rules || [] : legacyRules.map(rule => ({ rule, enabled: true })) };
}
// A new row from the current parameter values (and nothing else configured), replacing a row of the same name.
export function withRow(rows, name, values, limit = 64) {
  const clean = String(name || '').trim().slice(0, 40);
  if (!clean) return rows;
  return [...rows.filter(row => row.name !== clean), { name: clean, values }].slice(-limit);
}

// The parameter graph: which parameter drives which (a parameter whose expression names another) and which modules each one drives.
// { nodes: [{ id, kind: 'parameter' | 'module', label, level }], edges: [{ from, to }] }: level 0 is a parameter that reads no other one.
export function parameterGraph(parameters = []) {
  const names = new Set(parameters.map(row => row.name));
  const reads = new Map(parameters.map(row => [row.name, [...new Set((String(row.default || '').match(/[A-Za-z_][A-Za-z0-9_]*/g) || []).map(word => word.replace(/^inputs\./, '')).filter(word => names.has(word) && word !== row.name))]]));
  const level = new Map();
  const depth = (name, seen = new Set()) => {
    if (level.has(name)) return level.get(name);
    if (seen.has(name)) return 0;   // a loop: the model would not build, but the graph still draws
    seen.add(name);
    const value = Math.max(0, ...reads.get(name).map(other => depth(other, seen) + 1));
    level.set(name, value);
    return value;
  };
  parameters.forEach(row => depth(row.name));
  const nodes = parameters.map(row => ({ id: 'p:' + row.name, kind: 'parameter', label: row.name, level: level.get(row.name), value: row.default || '' }));
  const modules = [...new Set(parameters.flatMap(row => row.users || []))];
  const top = Math.max(0, ...nodes.map(node => node.level)) + 1;
  nodes.push(...modules.map(name => ({ id: 'm:' + name, kind: 'module', label: name, level: top })));
  const edges = [];
  for (const row of parameters) {
    for (const other of reads.get(row.name)) edges.push({ from: 'p:' + other, to: 'p:' + row.name });
    for (const user of row.users || []) edges.push({ from: 'p:' + row.name, to: 'm:' + user });
  }
  return { nodes, edges };
}

// Everything a node drives, directly or through other parameters: what changes when it does.
export function drivenBy(graph, id) {
  const found = new Set(), queue = [id];
  while (queue.length) { const here = queue.shift(); for (const edge of graph.edges) if (edge.from === here && !found.has(edge.to)) { found.add(edge.to); queue.push(edge.to); } }
  return found;
}

// Manage > Parameters list filters (P13): all, the ones some module uses, the unused ones, or by type; and a text that the name or the expression holds.
export const PARAMETER_FILTERS = { all: 'All', used: 'Used', unused: 'Unused', sketch: 'Sketch parameters', feature: 'Feature parameters', length: 'Lengths', angle: 'Angles', other: 'Other types' };
export function filterParameters(parameters = [], filter = 'all', text = '', modules = []) {
  const word = String(text || '').trim().toLowerCase();
  const usage = new Map(modules.map(module => [module.name, /(?:^|\.)(?:Sketch|Sketch3D)$/.test(module.class) ? 'sketch' : 'feature']));
  return parameters.filter(row => {
    const users = row.users || [], type = String(row.type || '');
    if (filter === 'used' && !users.length) return false;
    if (filter === 'unused' && users.length) return false;
    if ((filter === 'sketch' || filter === 'feature') && !users.some(name => usage.get(name.replace(/ \(suppressed\)$/, '')) === filter)) return false;
    if (filter === 'length' && type !== 'Length') return false;
    if (filter === 'angle' && type !== 'Angle') return false;
    if (filter === 'other' && (type === 'Length' || type === 'Angle')) return false;
    return !word || row.name.toLowerCase().includes(word) || String(row.default || '').toLowerCase().includes(word);
  });
}
// The parameters as CSV (name, type, expression, used by) or JSON, to keep or to share.
export function parametersCsv(parameters = []) {
  const cell = text => (/[",\n]/.test(String(text)) ? `"${String(text).replace(/"/g, '""')}"` : String(text));
  const extra = ['tolerance', 'note'].filter(key => parameters.some(row => row[key]));      // read back by Read (parameter_tools.py table_rows)
  return [['name', 'type', 'expression', ...extra, 'used by'], ...parameters.map(row => [row.name, row.type || '', row.default || '', ...extra.map(key => row[key] || ''), (row.users || []).join(' ')])].map(line => line.map(cell).join(',')).join('\n') + '\n';
}
export const parametersJson = (parameters = []) => JSON.stringify(parameters.map(row => ({ name: row.name, type: row.type || '', expression: row.default || '', ...(row.tolerance ? { tolerance: row.tolerance } : {}), ...(row.note ? { note: row.note } : {}), usedBy: row.users || [] })), null, 2) + '\n';
