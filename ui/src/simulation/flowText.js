// The server's own sentences of Simulation > Flow (mtstudio/physics/flow.py, mtstudio/studio/flow.py), which it writes in English with numbers in them. Each is
// kept here with holes, found again by its fixed words, and shown through t(). tests/test_flow.py holds the server to this list.
import { t } from '../i18n/index.js';

export const SENTENCES = [
  // how far a run is; the seconds at the end are taken off first
  'finding the inner volume', 'measuring the part', 'drawing the pictures',
  'mesh {k} of 2, making the mesh', 'mesh {k} of 2, {cells} cells: starting', 'mesh {k} of 2, {cells} cells: round {round}, still changing {n} %', 'mesh {k} of 2, {cells} cells: round {round}',
  // the openings and the channel
  'There is no opening at the {opening} picked at {place}. Click the flat face round the opening, close to its edge.',
  'The {opening} could not be closed with a flat lid.',
  'Something of the part stands in the opening at {place}, as in a ring-shaped inlet. Flow takes openings that are free all over.',
  'No channel joins the inlet and outlet {n}, at {place}.',
  'The channel has 1 more opening that is not picked: {places}. Pick each as an outlet, or close it in the model.',
  'The channel has {n} more openings that are not picked: {places}. Pick each as an outlet, or close it in the model.',
  '{parts} has no exact solid, and Flow needs one.',
  'The model has {n} separate solids. Flow takes one part: open the part with the channel, or join the parts in the model.',
  // which kind of flow
  'The Reynolds number is {re} at the openings. Below {low} the flow is laminar and above {high} turbulent. Between them, or with some of each, it can be either, so no answer is reliable and none is given. Change the flow or the size of the openings.',
  'At Reynolds number {re} the flow is turbulent but still so slow that the wall model does not fit in the channel. No number is given: raise the flow until the Reynolds number is about {need}.',
  'At the openings the flow is laminar, but in narrower places inside the Reynolds number reaches about {re}, above {low}. No answer is reliable there, so none is given.',
  'The Reynolds number is {re}. Round a compact body like this the flow is only sure to be steady and laminar up to about {limit}. Above that no drag is given: the turbulent drag of a car body came out about 35 % wrong in our own test.',
  'The Reynolds number is {re}. Round a long body like this the flow is only sure to be steady and laminar up to about {limit}. Above that no drag is given: the turbulent drag of a car body came out about 35 % wrong in our own test.',
  'The Reynolds number is {re}. Below {low} the flow reaches so far from the body that the box round it changes the answer, so no drag is given.',
  'The {fluid} would pass Mach {mach}, where it compresses. Flow leaves that out, so no number is given.',
  'The highest speed, {speed} m/s, passes Mach {mach}, where the {fluid} compresses. Flow leaves that out, so no number is given.',
  // size and time
  'The channel is long and narrow: it needs about {need} million cells, and {most} million is the most here. Take a shorter piece of the channel.',
  'The body is long and thin: it needs about {need} million cells, and {most} million is the most here.',
  'This run is expected to take about {n} minutes. Confirm it first, or give a larger cell size.',
  'The flow took longer than {n} minutes and was stopped. Try a shorter channel or a larger cell size.',
  // the checks of a run
  'The mesh lost the {opening}: the cells are too large for it. Give a smaller cell size.',
  'The mesh lets in {n} % of the flow asked for. Give a smaller cell size.',
  'The answer kept changing, by {n} % at the end, so there is no steady answer to give. The flow itself may be unsteady.',
  'What flows in and what flows out differ by {n} %, more than {most} %.',
  'The wall model is only good for y+ from {low} to {high}, and {out} % of the wall is outside that ({below} % below, {above} % above). At most {most} % is accepted, so no number is given.',
  "OpenFOAM's {program} stopped: {why}",
  'OpenFOAM is on this computer but cannot start without Microsoft MPI. To run it on one core, go to {folder}, rename libPstream.dll to libPstream.dll-msmpi, and copy libPstream.dll-dummy to libPstream.dll.',
  // what was typed
  '{what} must be a number.', '{what} must be above {low} and at most {high}.',
];
/** Words that fill a hole. */
export const WORDS = ['inlet', 'outlet', 'wall', 'water', 'air', 'fluid', 'the fluid', 'The density (kg/m³)', 'The viscosity (Pa·s)', 'The temperature (°C)', 'The cell size (m)', 'The speed (m/s)', 'The flow (m³/s)', 'The mean speed (m/s)'];

const RULES = SENTENCES.map(text => {
  const names = [...text.matchAll(/\{(\w+)\}/g)].map(match => match[1]);
  return { text, names, rule: new RegExp(`^${text.split(/\{\w+\}/).map(part => part.replace(/[.*+?^$()|[\]\\]/g, '\\$&')).join('(.+?)')}$`, 's') };
});
const word = value => {
  const numbered = value.match(/^outlet(\d+)$/);
  if (numbered) return `${t('outlet')} ${numbered[1]}`;
  if (WORDS.includes(value)) return t(value);
  return value.replace(/at (\([^)]*\) mm), ([\d.]+) mm wide/g, (_all, place, width) => t('at {place}, {width} mm wide', { place, width }));
};

/** A sentence of the server in the language of the app; one that is not known here stays as it is. */
export function flowText(said) {
  const text = String(said || ''), time = text.match(/ \(\d+ s\)$/)?.[0] || '', bare = time ? text.slice(0, -time.length) : text;
  for (const { text: sentence, names, rule } of RULES) {
    const found = bare.match(rule);
    if (found) return t(sentence, Object.fromEntries(names.map((name, k) => [name, word(found[k + 1])]))) + time;
  }
  return t(bare) + time;
}
