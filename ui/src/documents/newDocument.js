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
  { id: 'testplan', label: 'Test plan', hint: 'How a test is done and what makes it pass.' },
  { id: 'inspection', label: 'Inspection report', hint: 'Each size of the first part made, measured against the drawing.' },
  { id: 'review', label: 'Design review', hint: 'What was reviewed, what was found, and the decision.' },
  { id: 'fmea', label: 'FMEA', hint: 'How the design can fail, and what prevents or finds it.' },
  { id: 'datasheet', label: 'Datasheet', hint: 'The properties of a part, as a supplier states them.' },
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

const SUMMARY = /\bsummary\s+"(?:[^"\\]|\\.)*"\s*;/;
/** The file's own `about { }` section (a section of MT X { }, not a word after a block): { start, end, body } with `start` at its line, or null.
 * Read with the braces counted and strings skipped, so an about that holds { } of its own is found whole (DOC-059). */
export function aboutSection(source) {
  let depth = 0;
  for (let index = 0; index < source.length; index += 1) {
    const letter = source[index];
    if (letter === '"') { index += 1; while (index < source.length && source[index] !== '"') index += source[index] === '\\' ? 2 : 1; continue; }
    if (source.startsWith('//', index)) { const end = source.indexOf('\n', index); index = end < 0 ? source.length : end; continue; }
    if (letter === '{') depth += 1;
    else if (letter === '}') depth -= 1;
    else if (depth === 1 && /^about\s*\{/.test(source.slice(index, index + 40)) && !/\w/.test(source[index - 1] || '')) {
      const open = source.indexOf('{', index);
      let level = 0, close = open;
      for (; close < source.length; close += 1) {
        if (source[close] === '"') { close += 1; while (close < source.length && source[close] !== '"') close += source[close] === '\\' ? 2 : 1; continue; }
        if (source[close] === '{') level += 1;
        else if (source[close] === '}' && (level -= 1) === 0) break;
      }
      const start = source.lastIndexOf('\n', index - 1) + 1, after = /^[ \t]*\r?\n?/.exec(source.slice(close + 1))[0];
      return { start, end: close + 1 + after.length, indent: source.slice(start, index), body: source.slice(open + 1, close) };
    }
  }
  return null;
}

export function setAbout(source, name) {
  const object = name ? `object ${name}; level type; ` : '';
  const found = aboutSection(source);
  if (found) { const said = SUMMARY.exec(found.body)?.[0]; return source.slice(0, found.start) + (object || said ? `${found.indent}about { ${said ? `${said} ` : ''}${object}}\n` : '') + source.slice(found.end); }
  if (!name) return source;
  const start = source.search(/\bdescriptor\s*\{/), block = start < 0 ? null : /^[^{]*\{(?:"(?:[^"\\]|\\.)*"|[^"}])*\}/.exec(source.slice(start));   // a } inside quotes does not end it
  if (!block) return source;
  const end = start + block[0].length;
  return `${source.slice(0, end)}\n  about { ${object}}${source.slice(end)}`;
}
