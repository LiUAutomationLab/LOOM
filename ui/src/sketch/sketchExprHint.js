// The box on a sketch dimension suggests and evaluates as the feature panel's fields do (expressionHints.js): what the text works out to
// ("= 42 mm") and what could come next (a document parameter, a function, a constant, a unit). A leading "name =" (a new parameter) is kept aside.
import { evaluateHint, suggestNext } from '../expressionHints.js';

const NAMED = /^(\s*#?[A-Za-z_]\w*\s*:?=(?!=)\s*)(.*)$/s;

// `kind` is 'Length' or 'Angle'; `parameters` the document's rows ({ name, type, default }). Returns { shown, next } for the box, or null for nothing to show.
// `unit`: what a bare number is in, the document's unit the box opened in (audit X-002).
export function dimensionHints(text, kind, parameters = [], unit = 'mm') {
  const named = NAMED.exec(String(text ?? ''));
  const prefix = named ? named[1] : '', body = named ? named[2] : String(text ?? '');
  const shown = evaluateHint(body, kind, parameters, unit);
  const next = suggestNext(body, kind, parameters).map(item => ({ ...item, insert: prefix + item.insert }));
  return shown || next.length ? { shown, next } : null;
}
