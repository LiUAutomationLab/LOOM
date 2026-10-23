// Server spans count Unicode code points in the original file. Textareas use
// UTF-16 offsets after normalizing Windows CRLF to LF.
export function sourceSelectionRange(text, location) {
  const codepoints = Array.from(text);
  const offset = index => codepoints.slice(0, index).join('').replace(/\r\n/g, '\n').length;
  return [offset(location.start), offset(location.end)];
}
