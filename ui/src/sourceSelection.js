// Server spans count Unicode code points in the original file. Textareas use
// UTF-16 offsets after normalizing Windows CRLF to LF.
// Inverse of sourceSelectionRange: the object whose MT span holds a textarea caret.
// `locations` maps object id -> {start, end, line} in code points. When spans nest
// (a module call inside a group) the tightest one wins, so clicking a statement
// selects what that statement produced rather than its enclosing block.
export function objectAtOffset(text, locations, offset) {
  const codepoints = Array.from(text);
  let normalized = 0, index = 0;
  while (index < codepoints.length && normalized < offset) {
    if (codepoints[index] === '\r' && codepoints[index + 1] === '\n') index++;
    normalized++; index++;
  }
  let best = null;
  for (const [id, span] of Object.entries(locations || {})) {
    if (!Number.isInteger(span?.start) || !Number.isInteger(span?.end)) continue;
    if (index < span.start || index > span.end) continue;
    const size = span.end - span.start;
    if (!best || size < best.size) best = { id, size };
  }
  return best?.id ?? null;
}

// The declaration lines for an object, for a read-only peek beside the 3D view.
export function sourceSnippet(text, location, context = 1) {
  if (!location?.line) return null;
  const lines = text.split(/\r?\n/);
  const first = Math.max(1, location.line - context);
  const last = Math.min(lines.length, location.line + context);
  return { first, active: location.line, lines: lines.slice(first - 1, last) };
}

export function sourceSelectionRange(text, location) {
  const codepoints = Array.from(text);
  const offset = index => codepoints.slice(0, index).join('').replace(/\r\n/g, '\n').length;
  return [offset(location.start), offset(location.end)];
}
