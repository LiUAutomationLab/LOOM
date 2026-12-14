// "line 12" or "line 12, column 5" in an MT error message becomes a place in the code (an error marker, a Problems row).
export function diagnosticsFrom(message) {
  const match = /line\s+(\d+)(?:\s*[,:]?\s*col(?:umn)?\s+(\d+))?/i.exec(message || '');
  return message ? [{ line: match ? Number(match[1]) : 0, column: match?.[2] ? Number(match[2]) : 0, message }] : [];
}
