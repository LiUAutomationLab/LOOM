// What a peek shows for a name that is declared in the same file: the whole of its declaration, as full lines.
//   a module       its `module Class name;` line and the `name.input = ...;` lines under it (or its `{ ... }` block)
//   a let, parameter, value, output   the statement's own line(s)
// Returns { from, to } (offsets, `to` at the end of the last line), or null.

const escapeName = name => name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

export function declarationRange(text, index, symbol) {
  if (!symbol) return null;
  const lineStart = at => text.lastIndexOf('\n', at - 1) + 1, lineEnd = at => { const end = text.indexOf('\n', at); return end < 0 ? text.length : end; };
  const from = lineStart(symbol.from);
  let to = lineEnd(symbol.to);
  if (symbol.kind === 'instance') {
    // block form: `module X name { width = 1 m; ... }` runs to its closing brace
    let at = symbol.to;
    while (/\s/.test(index.masked[at] || '') && index.masked[at] !== '\n') at++;
    if (index.masked[at] === '{') {
      let depth = 0, close = at;
      for (; close < index.masked.length; close++) { if (index.masked[close] === '{') depth++; else if (index.masked[close] === '}' && --depth === 0) break; }
      return { from, to: lineEnd(close) };
    }
    // the input lines right under it: `name.port = ...;`, indented like the module line or deeper, stopping at the first line that is not one
    const mine = new RegExp(`^\\s*${escapeName(symbol.name)}\\.\\w+\\s*(?:\\[[^\\]]*\\])?\\s*=(?!=)`);
    let cursor = to;
    while (cursor < text.length) {
      const next = cursor + 1, end = lineEnd(next);
      if (next > text.length || !mine.test(text.slice(next, end))) break;
      to = end; cursor = end;
    }
  } else if (symbol.kind === 'let' || symbol.kind === 'parameter' || symbol.kind === 'value' || symbol.kind === 'output') {
    // a statement that runs on over several lines (an open bracket or no semicolon yet) takes them
    let depth = 0;
    const opens = (s) => { for (const ch of s) { if ('([{'.includes(ch)) depth++; else if (')]}'.includes(ch)) depth--; } };
    opens(index.masked.slice(from, to));
    while (depth > 0 && to < text.length) { const end = lineEnd(to + 1); opens(index.masked.slice(to + 1, end)); to = end; }
  }
  return { from, to };
}

// The line numbers (1-based) a range covers, for the peek's header.
export function lineSpan(text, range) {
  const first = text.slice(0, range.from).split('\n').length, last = text.slice(0, range.to).split('\n').length;
  return { first, last };
}
