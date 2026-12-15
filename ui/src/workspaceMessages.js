// The evaluator reports a class that is opened with no inputs as
// "Unresolved inputs: make_output.left: unresolved value input (required binding)".
// Say what it means for the person looking at the class. The server text is unchanged, so Python and Rust agree.
const UNRESOLVED = /(?:[\w$]+\.)*([\w$]+): unresolved value input(?: \(required binding\))?/g;

/** What the 3D view still has to say in its corner: its build's messages without the ones the notice line and the Problems list already say
 *  (2026-12-13: a warning stood there twice, half under the toolbar). A request that failed, or a warning only this view's build has, stays. */
export const notYetTold = (messages, told) => messages.filter(row => !told.includes(row)).join('; ');

export function friendlyWarning(text) {
  if (typeof text !== 'string' || !text.includes('unresolved value input')) return text;
  const names = [...new Set([...text.matchAll(UNRESOLVED)].map(match => match[1]))];
  if (!names.length) return text;
  return `This block needs ${names.length === 1 ? 'an input' : 'inputs'} before it can show a result: ${names.join(', ')}. ` +
    'It is meant to be used inside a model, which supplies them.';
}
