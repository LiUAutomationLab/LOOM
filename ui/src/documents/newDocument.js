// The types a new document can be started as: in the ribbon (commandMap.js), in the Library and in the New document window (NewDocument.jsx).
// The first text of each is written by the server (mtstudio/documents/starters.py); a drawing is drawn from its model instead.
export const NEW_TYPES = [
  { id: 'standard', label: 'Standard', hint: 'Rules that hold for more than one product.' },
  { id: 'specification', label: 'Specification', hint: 'What this product must achieve.' },
  { id: 'drawing', label: 'Drawing', hint: 'A sheet drawn from a model.' },
  { id: 'report', label: 'Report', hint: 'What was tested or worked out, and the result.' },
  { id: 'change', label: 'Change order', hint: 'What changes, who decided it and from when.' },
  { id: 'email', label: 'Email', hint: 'A message and its answers.' },
  { id: 'note', label: 'Note', hint: 'Something written down at work.' },
  { id: 'manual', label: 'Manual', hint: 'Steps to follow.' },
  { id: 'list', label: 'List', hint: 'A table of items or values.' },
];

/** The models of one project: [{ path, name, label }], with `name` as MT writes it (CoolantPump.CoverJoint). */
export function modelsOf(entries, project) {
  const start = `User Library/${project}/`;
  return (entries || []).map(row => row.source_path || '').filter(path => project && path.startsWith(start) && path.endsWith('.mt') && !/\/(Documents|Drawings|old)\//.test(path))
    .map(path => ({ path, name: path.slice('User Library/'.length, -3).replace(/\//g, '.'), label: path.slice(start.length, -3) })).sort((a, b) => a.label.localeCompare(b.label, undefined, { numeric: true }));
}

/** The model a new document is most likely for: the one that is open, or the only one of the project. */
export function likelyModel(models, openPath) {
  return (models.find(row => row.path === openPath) || (models.length === 1 ? models[0] : null))?.name || '';
}

const ABOUT = /^([ \t]*)about[ \t]*\{((?:"(?:[^"\\]|\\.)*"|[^{}"])*)\}[ \t]*\r?\n?/m, SUMMARY = /\bsummary\s+"(?:[^"\\]|\\.)*"\s*;/;
/** The source with the document tied to another model, or to none. Only the `about` line changes, and its summary stays; what else it said (a configuration, a serial) goes with the old model. */
export function setAbout(source, name) {
  const object = name ? `object ${name}; level type; ` : '';
  if (ABOUT.test(source)) return source.replace(ABOUT, (line, space, body) => { const said = SUMMARY.exec(body)?.[0]; return object || said ? `${space}about { ${said ? `${said} ` : ''}${object}}\n` : ''; });
  if (!name) return source;
  const start = source.search(/\bdescriptor\s*\{/), block = start < 0 ? null : /^[^{]*\{(?:"(?:[^"\\]|\\.)*"|[^"}])*\}/.exec(source.slice(start));   // a } inside quotes does not end it
  if (!block) return source;
  const end = start + block[0].length;
  return `${source.slice(0, end)}\n  about { ${object}}${source.slice(end)}`;
}
