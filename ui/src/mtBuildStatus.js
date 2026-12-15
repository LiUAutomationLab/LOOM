import { Prec, RangeSet, StateEffect, StateField } from '@codemirror/state';
import { Decoration, EditorView, GutterMarker, ViewPlugin, WidgetType, gutter } from '@codemirror/view';
import { moduleProblems, stoppedLine, unbuiltModules } from './browserColours.js';
import { formatMs, moduleCosts } from './mtEfficiency.js';
import { mateLines } from './mtMateLines.js';

// What each module built, shown in the code: a dot in the margin of its `module` line (built, failed, not built) and one
// faint line of result above it (`→ 1 solid · 70.6 cm³`, `failed: …`), like VS Code's code lens. It is the same verdict as
// the 3D view's Browser (moduleProblems + unbuiltModules), so the code and the Browser never disagree.

// m³ in the unit a person reads: cm³ under a litre, litres under a cubic metre.
export function formatVolume(volume) {
  if (!(volume > 0)) return '';
  const round = value => Number(value.toPrecision(3)).toString();
  if (volume < 1e-3) return `${round(volume * 1e6)} cm³`;
  if (volume < 1) return `${round(volume * 1e3)} L`;
  return `${round(volume)} m³`;
}

// The model output a module made: meshes whose geometry_id names it right after the output method (`make_output.drilled.cut.solid`).
function outputsOf(meshes = []) {
  const by = new Map();
  for (const mesh of meshes || []) {
    const name = String(mesh?.geometry_id || '').split('.')[1];
    if (!name) continue;
    const row = by.get(name) || { solids: 0, surfaces: 0, volume: 0 };
    if (mesh.closed === false) row.surfaces += 1; else { row.solids += 1; row.volume += Number(mesh.volume) || 0; }
    by.set(name, row);
  }
  return by;
}

// The model's modules a mesh came through, outermost call first: `make_output.top` and `make_output.topWood` both made
// the tabletop (the plate, then its material). From mt_call_chain, else the geometry id.
export function modulesOfMesh(row) {
  const names = [];
  for (const step of row?.mt_call_chain || []) {
    const hit = /^make_output\.([A-Za-z_]\w*)$/.exec(step?.instance_path || '');
    if (hit && !names.includes(hit[1])) names.push(hit[1]);
  }
  const fromId = String(row?.geometry_id || '').split('.')[1];
  if (!names.length && fromId) names.push(fromId.replace(/\[\d+\]$/, ''));
  return names;
}

function outputText(row) {
  if (!row) return '';
  const parts = [];
  if (row.solids) parts.push(`${row.solids} ${row.solids === 1 ? 'solid' : 'solids'}`);
  if (row.surfaces) parts.push(`${row.surfaces} ${row.surfaces === 1 ? 'surface' : 'surfaces'}`);
  if (row.volume) parts.push(formatVolume(row.volume));
  return parts.join(' · ');
}

// The first sentence of a message, cut to fit one line; the full text is the tooltip.
export function brief(message, limit = 80) {
  const first = String(message || '').split(/(?<=[.!?])\s/)[0].trim();
  return first.length > limit ? first.slice(0, limit - 1).trimEnd() + '…' : first;
}

// The labels a failed build's warnings start with (studio_library_workspace.build_warnings).
const FAILED = /^(Unresolved inputs?|Build error|Build stopped|Sketch error|Not built because)\b/;

// Map(module name -> { state: 'built' | 'warning' | 'failed' | 'blocked' | 'suppressed', text, title }) from an evaluation
// ({ module_states?, warnings, wireframe }). Without an evaluation there is nothing to say, so the map is empty.
// A model that built carries no module_states: then every module that is not failed, blocked or suppressed was built.
export function moduleBuildStatus({ modules = [], evaluation = null, sourcePath = '', source = '' } = {}) {
  const result = new Map();
  if (!evaluation || !modules.length) return result;
  const warnings = evaluation.warnings || [], states = evaluation.module_states || null;
  const problems = moduleProblems(modules, warnings, sourcePath, source);
  const blocked = unbuiltModules(modules, problems, states, stoppedLine(warnings, sourcePath), evaluation.module_blocked_by);
  const stopped = Boolean(states) || Boolean(evaluation.evaluation_error) || warnings.some(text => typeof text === 'string' && FAILED.test(text));
  const built = !stopped && Boolean(evaluation.wireframe);
  const outputs = outputsOf(evaluation.wireframe?.meshes), costs = moduleCosts(evaluation.module_timings);
  for (const row of modules) {
    const problem = problems.get(row.name), waits = blocked.get(row.name);
    if (row.suppressed) result.set(row.name, { state: 'suppressed', text: 'suppressed', title: `${row.name} is suppressed` });
    else if (problem?.level === 'failed') result.set(row.name, { state: 'failed', text: /\bfail/i.test(brief(problem.message)) ? brief(problem.message) : `failed: ${brief(problem.message)}`, title: `${row.name} failed: ${problem.message}` });
    else if (waits) {
      const why = waits.reason === 'depends' ? `it depends on ${waits.root}, which failed` : `the model stopped at ${waits.root}`;
      result.set(row.name, { state: 'blocked', text: `not built: ${why}`, title: `${row.name} was not built: ${why}` });
    } else if (built || states?.[row.name] === 'built') {
      const made = outputText(outputs.get(row.name));
      // its build time: on the result line when it has one, and a line of its own when it is one of the slow ones
      const cost = costs.get(row.name), time = cost ? `${formatMs(cost.ms)}${cost.slow ? ` · ${Math.round(cost.share * 100)}% of the build` : ''}` : '';
      const said = [made && `→ ${made}`, (made || cost?.slow) && time].filter(Boolean).join(' · ');
      const titled = `${row.name} built${made ? `: ${made}` : ''}${cost ? ` in ${formatMs(cost.ms)} (${Math.round(cost.share * 100)}% of the ${formatMs(cost.total)} build)` : ''}`;
      if (problem) result.set(row.name, { state: 'warning', text: `warning: ${brief(problem.message)}`, title: `${row.name} built with a warning: ${problem.message}` });
      else result.set(row.name, { state: 'built', slow: Boolean(cost?.slow), text: said, title: titled });
    }
  }
  return result;
}

export const setBuildStatus = StateEffect.define();

const statusField = StateField.define({
  create: () => new Map(),
  update(value, tr) { for (const effect of tr.effects) if (effect.is(setBuildStatus)) value = effect.value || new Map(); return value; },
});

class DotMarker extends GutterMarker {
  constructor(status) { super(); this.status = status; }
  eq(other) { return other.status.state === this.status.state && other.status.title === this.status.title && other.status.slow === this.status.slow; }
  toDOM() {
    const dot = document.createElement('span');
    dot.className = `cm-mt-build-dot ${this.status.state}${this.status.slow ? ' slow' : ''}`;
    dot.title = this.status.title;
    return dot;
  }
}

class LensWidget extends WidgetType {
  constructor(status, indent) { super(); this.status = status; this.indent = indent; }
  eq(other) { return other.status.state === this.status.state && other.status.text === this.status.text && other.status.slow === this.status.slow && other.indent === this.indent; }
  toDOM() {
    const row = document.createElement('div'), span = document.createElement('span');
    row.className = 'cm-mt-build-lens-row'; row.style.paddingLeft = `calc(${this.indent}ch + 6px)`; row.setAttribute('aria-hidden', 'true');
    span.className = `cm-mt-build-lens ${this.status.state}${this.status.slow ? ' slow' : ''}`;
    span.textContent = this.status.text; span.title = this.status.title;
    row.appendChild(span);
    return row;
  }
  ignoreEvent() { return true; }
}

// The `module` declarations the status speaks about, at their current place in the text: [{ from, lineEnd, status }], one
// per line; when one line declares several modules, the line shows the worst of them.
const RANK = { failed: 4, warning: 3, blocked: 2, built: 1, suppressed: 0 };
function placed(state, index) {
  const statuses = state.field(statusField), lines = new Map();
  if (!statuses.size) return [];
  for (const symbol of index.instances.values()) {
    const status = statuses.get(symbol.name);
    if (!status) continue;
    const line = state.doc.lineAt(symbol.from), known = lines.get(line.from);
    if (!known || RANK[status.state] > RANK[known.status.state]) lines.set(line.from, { from: line.from, lineEnd: line.to, indent: line.text.length - line.text.trimStart().length, status });
  }
  return [...lines.values()].sort((a, b) => a.from - b.from);
}

// `indexOf(state)` gives the symbol index the rest of the editor keeps up to date. The lens sits on a line of its own above
// the module, as VS Code's code lens does (modules are often one long line, so text at its end would be off screen); block
// widgets have to come from a state field, not a view plugin.
export function buildStatus(indexOf) {
  const lensFor = state => {
    try {
      return Decoration.set(placed(state, indexOf(state)).filter(row => row.status.text)
        .map(row => Decoration.widget({ widget: new LensWidget(row.status, row.indent), side: -1, block: true }).range(row.from)));
    } catch { return Decoration.none; }
  };
  const lens = StateField.define({
    create: lensFor,
    update(value, tr) { return tr.docChanged || tr.startState.field(statusField) !== tr.state.field(statusField) ? lensFor(tr.state) : value; },
    provide: field => EditorView.decorations.from(field),
  });
  const dots = gutter({
    class: 'cm-mt-build-gutter',
    markers: view => {
      try { return RangeSet.of(placed(view.state, indexOf(view.state)).map(row => new DotMarker(row.status).range(row.from)), true); } catch { return RangeSet.empty; }
    },
  });
  return [statusField, lens, Prec.highest(dots)];   // highest: the dots sit left of the line numbers, so the fold arrow stays next to the code
}

// The modules a line is about: those it declares, or the one whose inputs it sets (`top.ax = 0 m;`).
export function modulesOnLine(index, lineNumber) {
  const names = index.symbols.filter(symbol => symbol.kind === 'instance' && symbol.line === lineNumber).map(symbol => symbol.name);
  const owner = /^\s*([A-Za-z_]\w*)\s*\./.exec(index.masked.split('\n')[lineNumber] || '');
  if (!names.length && owner && index.instances.has(owner[1])) names.push(owner[1]);
  return names;
}

// Code -> 3D: the module line under the pointer lights up its bodies in the 3D view (mt-code-hover; ThreeWireframe listens).
export const codeHoverLink = indexOf => ViewPlugin.fromClass(class {
  constructor(view) { this.view = view; this.sent = ''; }
  send(modules) {
    const key = modules.join(',');
    if (key === this.sent) return;
    this.sent = key;
    window.dispatchEvent(new CustomEvent('mt-code-hover', { detail: { modules } }));
  }
  destroy() { this.send([]); }
}, {
  eventHandlers: {
    mousemove(event, view) {
      const pos = view.posAtCoords({ x: event.clientX, y: event.clientY }, false);
      try { this.send(pos === null || event.buttons ? [] : modulesOnLine(indexOf(view.state), view.state.doc.lineAt(pos).number - 1)); } catch { this.send([]); }
    },
    mouseleave() { this.send([]); },
  },
});

// The build status of the module a line declares (`module name`, found in the text), for the minimap.
export function statusAtLine(state, text) {
  const names = state.field(statusField);
  const declared = /\bmodule\s+[\w.]+(?:<[^>]*>)?\s+([A-Za-z_]\w*)/.exec(text), owner = /^\s*([A-Za-z_]\w*)\s*\./.exec(text);
  const mate = mateLines(text.replace(/\/\/.*$/, ''))[0];
  if (mate) return names.get(mate.name) || null;
  return (declared && names.get(declared[1])) || (owner && names.get(owner[1])) || null;
}
