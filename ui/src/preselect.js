// Select first, then pick the command (as in SolidWorks): what is selected when a feature opens fills its inputs, instead of the newest thing of the right kind.
// A selected sketch gives its profile and its plane (select sketch2, pick Extrude: the profile is sketch2.profile, not the last sketch's); a selected body gives its
// solid; two selected bodies give a boolean its target and tool. Pure, so it is tested without a browser (ui/test-preselect.mjs).

// `entry`: the catalog row ({ class, inputs: [{ name, type, required }] }). `selected`: module names, in the order they were selected. `suggestions`: the outputs
// available to bind ([{ text: 'sketch2.profile', type: 'Profile' }, ...]). Returns { inputName: 'module.output' } for the inputs the selection fills.
import { pairedPlaneInput, profilePlaneOwner, withoutDuplicatePlanes } from './insertGuesses.js';

export function preselectBindings(entry, selected = [], suggestions = []) {
  const inputs = entry?.inputs || [], values = {}, used = new Set();
  if (!inputs.length || !selected.length) return values;
  const outputsOf = name => suggestions.filter(item => item.text.startsWith(`${name}.`) && !item.text.startsWith('inputs.'));
  for (const name of [...new Set(selected)]) {
    for (const output of outputsOf(name)) {
      const input = inputs.find(row => !used.has(row.name) && row.type === output.type && (row.required || output.type === 'Plane'));
      if (!input) continue;
      values[input.name] = output.text; used.add(input.name);
    }
  }
  // a plane that goes with a profile: the plane of the sketch the profile came from. Only the one plane that pairs with the profile, and only from the
  // profile: a selected plane filled every other plane row with itself (Axis through two planes, Extrude to plane's end: TG re-check batch A)
  const paired = pairedPlaneInput(inputs), owner = paired && !values[paired.name] && profilePlaneOwner(inputs, values, suggestions);
  if (owner) values[paired.name] = `${owner}.plane`;
  withoutDuplicatePlanes(inputs, values);
  return sketchAxisFor(inputs, values, suggestions);      // and a revolve's axis: the centre line of that sketch
}

// Revolve about the centre line of the sketch its profile came from (Sketch1.profile -> Sketch1.axis), as SolidWorks takes the sketch's
// centre line: the Axis input was left empty and the preview failed (sketch pass 4). Only an empty axis input is filled.
export function sketchAxisFor(inputs = [], values = {}, suggestions = []) {
  const input = inputs.find(row => row.name === 'axis' && row.type === 'Line');
  if (!input || String(values[input.name] ?? '').trim()) return values;
  const owner = Object.entries(values).map(([name, text]) => name !== input.name && /^([A-Za-z_]\w*)\.profile$/.exec(String(text))?.[1]).find(module => module && suggestions.some(item => item.text === `${module}.axis`));
  if (owner) values[input.name] = `${owner}.axis`;
  return values;
}
