import { Decoration, ViewPlugin, WidgetType } from '@codemirror/view';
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

class PortWidget extends WidgetType {
  constructor(text) { super(); this.text = text; }
  eq(other) { return other.text === this.text; }
  toDOM() {
    const span = document.createElement('span');
    span.className = 'cm-mt-defaults-hint cm-mt-parts-port';
    span.title = 'Not written: an assembly offers its parts as one port, `parts`, which a parent assembly inserts and moves as one unit. Write your own `output ... parts` to replace it.';
    span.textContent = this.text; span.setAttribute('aria-hidden', 'true');
    return span;
  }
  ignoreEvent(event) { return event.type !== 'mousedown'; }
}

export const partsPortHint = ViewPlugin.fromClass(class {
  constructor(view) { this.decorations = this.build(view); }
  update(update) { if (update.docChanged) this.decorations = this.build(update.view); }
  build(view) {
    try {
      const port = assemblyPartsPort(view.state.doc.toString());
      return port ? Decoration.set([Decoration.widget({ widget: new PortWidget(partsPortText(port.members)), side: 1 }).range(port.at)]) : Decoration.none;
    } catch { return Decoration.none; }
  }
}, { decorations: plugin => plugin.decorations });
