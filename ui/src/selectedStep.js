// One "selected step" for the open file, shared by the Browser tree, the 3D view and the code view.
//
// The tree (a row clicked) and the 3D view (a body or face picked) each publish the step they now point at; the code view in Split follows it:
// it scrolls to that step's block (its `module ... name;` line and the `name.x = ...` lines under it) and marks it, as an editor marks a peek.
// A step is { path, module, from: 'tree' | '3d' | 'open', part? }: `path` is the file the step is in (a code view of another file ignores it),
// an empty `module` clears the mark, and `part` says that a body picked in an assembly was made inside a part's own file
// ({ path, module, via }: the part's file, the step in it, and the module of this file that brings the part in).
import { sourceKeysForRow } from './sourceLinks.js';

export const STEP_EVENT = 'mt-step-selected';
let last = null;

export function publishStep(step) {
  last = step ? { ...step, at: Date.now() } : null;
  window.dispatchEvent(new CustomEvent(STEP_EVENT, { detail: last }));
}

/** The step published last: a code view that opens after it (the part's file, opened from the note) still shows it. */
export const lastStep = () => last;

const moduleLine = name => new RegExp(`^([ \\t]*)module\\s+[\\w.<>, ]+?\\s+${name}\\s*;`, 'm');

/** The block of step `name` in `text`: its module line and its binding lines (`name.x = ...;`, several on one line too, and a value that runs
 *  over several lines inside [ ] or { }), right under the module line or further down, where a file keeps its declarations apart from their
 *  values (SimpleTable). { from, to, ranges }: from-to is the module line, ranges every run of the block's lines in characters, the module
 *  line's first. Null when the text has no such step. */
export function stepBlock(text, name) {
  if (!text || !/^\w+$/.test(name || '')) return null;
  const found = moduleLine(name).exec(text);
  if (!found) return null;
  const binding = new RegExp(`^\\s*${name}\\.\\w+(\\[[^\\]]*\\])?\\s*=`);
  const ranges = [];
  let depth = 0, own = false;
  for (let at = 0; at <= text.length;) {
    let end = text.indexOf('\n', at); if (end < 0) end = text.length;
    const line = text.slice(at, end), stop = line.endsWith('\r') ? end - 1 : end;
    const declaration = at === found.index;
    const mine = declaration || (own && depth > 0) || binding.test(line);
    if (mine) {
      depth = declaration ? 0 : Math.max(0, depth + bracketBalance(line));
      const begin = declaration ? found.index + found[1].length : at + (line.length - line.trimStart().length), last = ranges.at(-1);
      if (last && last.next === at) { last.to = stop; last.next = end + 1; } else ranges.push({ from: begin, to: stop, next: end + 1 });
    } else depth = 0;
    own = mine;
    at = end + 1;
  }
  const clean = ranges.map(({ from, to }) => ({ from, to }));
  const first = clean.find(range => range.from <= found.index + found[1].length && found.index <= range.to) || clean[0];
  return { from: found.index + found[1].length, to: first.to, ranges: [first, ...clean.filter(range => range !== first)] };
}

// [ and { opened minus closed on one line, outside "strings" and // comments
function bracketBalance(line) {
  let depth = 0, quoted = false;
  for (let at = 0; at < line.length; at++) {
    const char = line[at];
    if (quoted) { if (char === '\\') at++; else if (char === '"') quoted = false; continue; }
    if (char === '"') quoted = true;
    else if (char === '/' && line[at + 1] === '/') break;
    else if (char === '[' || char === '{') depth++;
    else if (char === ']' || char === '}') depth--;
  }
  return depth;
}

/** A body of an assembly made inside one of its parts: the part's file and the step in it that made the body, from the body's call chain
 *  (innermost call first, ending at the open file). The part is the outermost file the body passed through that is neither the open file
 *  nor a Standard Library class. Null for a body made by the open file's own steps. */
export function partStepOf(chain, openPath) {
  if (!Array.isArray(chain) || !openPath) return null;
  let own = -1;
  for (let i = chain.length - 1; i >= 0; i--) if (chain[i]?.source_path === openPath) { own = i; break; }
  if (own < 0) return null;
  for (let i = own - 1; i >= 0; i--) {
    const path = chain[i]?.source_path || '';
    if (!path || path === openPath || path.startsWith('Standard Library/')) continue;
    const row = { provenance: { mt_call_chain: chain.slice(0, i + 1) } };
    const module = sourceKeysForRow(row, path).map(key => /^body:algorithm\.(\w+)$/.exec(key)?.[1]).find(Boolean) || '';
    const root = chain[own].instance_path || '', inner = chain[i].instance_path || '';
    const via = inner.startsWith(root + '.') ? inner.slice(root.length + 1).split('.')[0].replace(/\[.*$/, '') : '';
    return { path, module, via };
  }
  return null;
}
