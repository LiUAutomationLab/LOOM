// Hands-on HA-07 option C (2026-12-08): an assembly class offers one `parts` port, every Solid and List<Solid> output of it in order
// (mtstudio/language/mt_assembly_parts.py). Inserted into another assembly it is one output line and one Components row, and the parts it
// holds fold out under that row, read only. The port is not written in the file, so the Code view shows it as a dim line after the
// outputs, so it is not invisible: `// parts: top, leg1 (Assembly)`. An `output ... parts` written by the author wins: no hint then.

const OUTPUT = /\boutput\s+(List<Solid>|Solid|[\w<>]+)\s+([A-Za-z_]\w*)\b[^;]*;/g;

// The text with comments and strings blanked, same length, so offsets still match the editor's.
const masked = text => String(text ?? '').replace(/\/\/[^\n]*|\/\*[\s\S]*?\*\/|"(?:[^"\\\n]|\\.)*"/g, found => found.replace(/[^\n]/g, ' '));

function block(text, name) {
  const start = new RegExp(`\\b(?:${name})\\s*\\{`).exec(text);
  if (!start) return null;
  let depth = 0;
  for (let at = start.index + start[0].length - 1; at < text.length; at += 1) {
    if (text[at] === '{') depth += 1;
    else if (text[at] === '}' && --depth === 0) return { open: start.index + start[0].length, end: at };
  }
  return null;
}

// The generated port of an assembly file's own text: { members, at (end of the last output statement's line) }, or null for a part, for an
// assembly with its own `parts` output, or for one with no outputs.
export function assemblyPartsPort(text) {
  const plain = masked(text), descriptor = block(plain, 'descriptor'), signature = block(plain, 'outputs|methodSignature');
  if (!descriptor || !signature || !/\brole\s+Assembly\s*;/.test(plain.slice(descriptor.open, descriptor.end))) return null;
  const outputs = [...plain.slice(signature.open, signature.end).matchAll(OUTPUT)].map(found => ({ type: found[1], name: found[2], end: signature.open + found.index + found[0].length }));
  if (!outputs.length || outputs.some(output => output.name === 'parts')) return null;
  const last = outputs[outputs.length - 1], lineEnd = String(text).indexOf('\n', last.end);
  return { members: outputs.filter(output => output.type === 'Solid' || output.type === 'List<Solid>').map(output => output.name), at: lineEnd < 0 ? String(text).length : lineEnd };
}

export const partsPortText = members => `// parts: ${members.length ? members.join(', ') : 'none yet'} (Assembly)`;

// A module's sub-assembly parts, from the outputs the server lists for its class (studio_commands._class_outputs): the members of its generated
// `parts` port, or null when the class is not an assembly.
export function subAssemblyParts(module) {
  const port = (module?.outputs || []).find(output => output?.generated === 'Assembly' && Array.isArray(output.members));
  return port ? port.members : null;
}
// The Code view's dim `// parts: ...` line is in assemblyPartsPortHint.js, so the 3D view need not load CodeMirror for this file.
