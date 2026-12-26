import { Prec, RangeSet, StateEffect, StateField } from '@codemirror/state';
import { Decoration, EditorView, GutterMarker, ViewPlugin, WidgetType, gutter } from '@codemirror/view';
import { modulesOnLine } from './mtBuildStatus.js';
import { mateLines } from './mtMateLines.js';

// The code editor's half of mtBuildStatus.js: a dot in the margin of each `module` line and the faint result line above it.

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
