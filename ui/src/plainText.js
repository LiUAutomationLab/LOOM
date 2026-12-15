// DN80 typed into a text field of a feature panel is the text "DN80". The field takes an MT expression, so without its quotes the word was looked up as a
// name and refused: "Unknown MT symbol DN80" (seen while changing the size of a pipe line, 2026-12-14).
const EXPRESSION = /["'=()[\]{}+*<>]|^\s*-|(?:^|[^\w.])[A-Za-z_]\w*\.[A-Za-z_]/;       // quoted already, a formula, a call, a list, or name.output

// `names` are the features and parameters of the model: text that uses one is an expression and is left as it was typed.
// So is `written`, what the file holds already (a name the panel does not know of stays what it is).
export function plainText(text, type, names = [], written) {
  const value = String(text ?? '').trim();
  if (type !== 'String' || !value || EXPRESSION.test(value) || value === String(written ?? '').trim()) return text;
  const known = new Set(names);
  if ((value.match(/[A-Za-z_]\w*/g) || []).some(word => known.has(word))) return text;
  return JSON.stringify(value);
}

// The names in a panel's suggestions: `cls.route` gives cls, `inputs.size` gives inputs and size.
export const namesIn = suggestions => suggestions.flatMap(item => String(item.text || '').match(/[A-Za-z_]\w*/g) || []);
