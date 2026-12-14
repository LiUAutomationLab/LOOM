// Quick add: the methods offered when a wire is dropped on empty canvas, or the canvas is double-clicked.
// The server makes the edit and has the last word (mt_graph_connect.add_node); this only filters and ranks.
import { valueTypesMatch } from './portRules.js';

const inputsOf = method => [...(method.method_signature?.geometry_inputs || []), ...(method.method_signature?.value_inputs || [])];

// The input a wire of this type would land on, as the server picks it: the first non-static input that fits.
export function wireTarget(method, type) {
  return inputsOf(method).find(port => !port.static && valueTypesMatch(type, port.type)) || null;
}

// Required inputs with no default that would still be empty. A hint for ranking; the server checks for real.
export function stillNeeded(method, wiredPort = null) {
  const defaults = new Set((method.parameters || []).filter(p => p.default !== undefined && p.default !== null && p.default !== '').map(p => p.name));
  return inputsOf(method).filter(port => !port.optional && port.name !== wiredPort
    && !defaults.has(String(port.source || '').replace(/^configuration\./, ''))).map(port => port.name);
}

// Where a method comes from decides how near the top it goes: the Standard Library first, then the file's own project,
// then everything else (other projects' whole models are rarely what a wire wants). The file itself is never offered.
function homeRank(method, sourcePath) {
  const path = method.source_path || '';
  if (sourcePath && path === sourcePath) return null;
  if (path.startsWith('Standard Library/')) return 0;
  const project = sourcePath.split('/').slice(0, 2).join('/');
  return project && path.startsWith(project + '/') ? 20 : 60;
}

export function quickAddOptions(methods, { query = '', fromType = null, sourcePath = '', limit = 40 } = {}) {
  const words = String(query).toLowerCase().split(/\s+/).filter(Boolean);
  const rows = [];
  for (const method of methods || []) {
    if (!method.qualified_class || !method.selectable || !method.method_signature || method.generic || method.compiler_generated) continue;
    const home = homeRank(method, sourcePath);
    if (home === null) continue;
    const text = [method.qualified_class, method.summary, ...(method.aliases || [])].join(' ').toLowerCase();
    if (!words.every(w => text.includes(w))) continue;
    const target = fromType ? wireTarget(method, fromType) : null;
    if (fromType && !target) continue;
    const needs = stillNeeded(method, target?.name);
    const name = method.qualified_class.split('.').pop().toLowerCase();
    rows.push({ method, className: method.qualified_class, summary: method.summary || '', target: target?.name || null, needs,
      score: home + (needs.length ? 100 : 0) + (words[0] && name.startsWith(words[0]) ? 0 : words[0] && name.includes(words[0]) ? 5 : 10) + method.qualified_class.length / 100 });
  }
  return rows.sort((a, b) => a.score - b.score).slice(0, limit);
}
