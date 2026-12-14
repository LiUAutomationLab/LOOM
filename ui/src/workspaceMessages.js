// The evaluator reports a class that is opened with no inputs as
// "Unresolved inputs: make_output.left: unresolved value input (required binding)".
// Say what it means for the person looking at the class. The server text is unchanged, so Python and Rust agree.
const UNRESOLVED = /(?:[\w$]+\.)*([\w$]+): unresolved value input(?: \(required binding\))?/g;

export function friendlyWarning(text) {
  if (typeof text !== 'string' || !text.includes('unresolved value input')) return text;
  const names = [...new Set([...text.matchAll(UNRESOLVED)].map(match => match[1]))];
  if (!names.length) return text;
  return `This block needs ${names.length === 1 ? 'an input' : 'inputs'} before it can show a result: ${names.join(', ')}. ` +
    'It is meant to be used inside a model, which supplies them.';
}
