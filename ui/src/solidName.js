// The name of the solid a module makes, as the model's code writes it. A feature's is `name.solid`, but a part placed from a library file keeps the
// output names of its own file (`stand_base_1.extrude_1`): the guess `.solid` made Face edges, the Chat's crosshair and the appearance dialogs fail on
// every part of an assembly that no mate had moved yet (hand trial 2026-12-13). The file's own outputs, or else another line that reads it, say which.
export function solidNameOf(source, module) {
  if (!module) return '';
  const text = String(source || '').replace(/\/\/[^\n]*|\/\*[\s\S]*?\*\//g, ''), made = `${module}\\.(\\w+)`;
  const port = new RegExp(`\\boutput\\s+Solid\\s+\\w+\\s+source\\s+(?:steps|algorithm)\\.${made}`).exec(text)?.[1]
    || new RegExp(`\\.(?:parent|solid|target|tool|body)\\s*=\\s*${made}`).exec(text)?.[1];
  return `${module}.${port || 'solid'}`;
}
