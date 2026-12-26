import { moduleProblems, stoppedLine, unbuiltModules } from './browserColours.js';
import { formatMs, moduleCosts } from './mtEfficiency.js';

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

// The modules a line is about: those it declares, or the one whose inputs it sets (`top.ax = 0 m;`).
export function modulesOnLine(index, lineNumber) {
  const names = index.symbols.filter(symbol => symbol.kind === 'instance' && symbol.line === lineNumber).map(symbol => symbol.name);
  const owner = /^\s*([A-Za-z_]\w*)\s*\./.exec(index.masked.split('\n')[lineNumber] || '');
  if (!names.length && owner && index.instances.has(owner[1])) names.push(owner[1]);
  return names;
}

// The editor's half (the dots, the lens, the hover link, setBuildStatus) is in mtBuildStatusView.js, so the 3D view need not load CodeMirror.
