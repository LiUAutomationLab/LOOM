// Configuration inputs (audit EXP-058, as Onshape's): independent choices, a list ("Size": S/M/L) or a check ("Lid": off/on), each option setting
// several cells; configuration.combine writes every combination into the table. Pure helpers for the Inputs page.

// An option's cells as the lines the page edits, and back (EXP-058 round 2: not only parameters):
//   width = 40 mm             a parameter value
//   suppress lid | build lid  a feature (step) left out, or built
//   material body = Steel     the material of a step with a material input
//   colour body = #c03030     the colour of a step with a colour input
export function cellLines(option) {
  return [
    ...Object.entries(option?.values || {}).map(([name, value]) => `${name} = ${value}`),
    ...Object.entries(option?.features || {}).map(([name, off]) => `${off ? 'suppress' : 'build'} ${name}`),
    ...Object.entries(option?.materials || {}).map(([name, value]) => `material ${name} = ${value}`),
    ...Object.entries(option?.appearances || {}).map(([name, value]) => `colour ${name} = ${value}`),
  ].join('\n');
}
export function readCellLines(text, parameters = [], modules = []) {
  const known = new Set(parameters.map(row => row.name)), steps = new Set(modules.map(row => (typeof row === 'string' ? row : row.name)));
  const out = { values: {}, features: {}, materials: {}, appearances: {} }, problems = [];
  const step = (name, index) => { if (steps.size && !steps.has(name)) { problems.push(`line ${index + 1}: ${name} is not a step of this model`); return false; } return true; };
  String(text || '').split(/\r?\n/).forEach((line, index) => {
    if (!line.trim()) return;
    let found = /^\s*(suppress|build)\s+([A-Za-z_]\w*)\s*$/i.exec(line);
    if (found) { if (step(found[2], index)) out.features[found[2]] = found[1].toLowerCase() === 'suppress'; return; }
    found = /^\s*(material|colou?r)\s+([A-Za-z_]\w*)\s*=\s*(.+?)\s*$/i.exec(line);
    if (found) { if (step(found[2], index)) out[found[1].toLowerCase() === 'material' ? 'materials' : 'appearances'][found[2]] = found[3]; return; }
    found = /^\s*([A-Za-z_]\w*)\s*=\s*(.+?)\s*$/.exec(line);
    if (!found) { problems.push(`line ${index + 1}: write parameter = value, suppress step, build step, material step = name or colour step = #rrggbb`); return; }
    if (known.size && !known.has(found[1])) { problems.push(`line ${index + 1}: ${found[1]} is not a parameter`); return; }
    out.values[found[1]] = found[2];
  });
  return { ...out, problems };
}

// The combinations the inputs make, as the server names them (a check's Off is left out of the name; On shows as the input's name).
export function combinationNames(inputs = []) {
  let names = [''];
  for (const input of inputs) {
    const options = input.options || [];
    names = names.flatMap(name => options.map((option, index) => {
      const word = input.kind === 'check' ? (index === 1 ? (String(option.name).toLowerCase() === 'on' ? input.name : option.name) : '') : option.name;
      return [name, word].filter(Boolean).join(' · ');
    }));
  }
  return inputs.length ? names.map(name => name || 'Base') : [];
}

export const newInput = (inputs = [], kind = 'list') => {
  let n = inputs.length + 1;
  while (inputs.some(row => row.name === `Input ${n}`)) n += 1;
  return kind === 'check' ? { name: `Input ${n}`, kind, options: [{ name: 'Off' }, { name: 'On', values: {} }] }
    : { name: `Input ${n}`, kind, options: [{ name: 'A', values: {} }, { name: 'B', values: {} }] };
};
