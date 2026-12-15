// What the open model's file says about itself: display units, precision and saved views (see studio_document.py).
// The file's units and precision win over the Preferences ("Display units", "Length decimals"), which stay the fallback
// for a file that says nothing. They change how sizes are shown, never the model: expressions keep their own units.
import { useSyncExternalStore } from 'react';
import { useSettings } from './useSettings.js';

export const UNIT_CHOICES = ['mm', 'cm', 'm', 'in', 'ft'];
export const PRECISION_CHOICES = [0, 1, 2, 3, 4, 5, 6];
// The other document properties (studio_document.py checks the same lists): angles and masses are shown in, the drawing
// projection, and the label of each choice.
export const ANGLE_CHOICES = [['deg', 'Degrees'], ['rad', 'Radians'], ['dms', 'Degrees, minutes, seconds']];
export const MASS_CHOICES = [['g', 'g'], ['kg', 'kg'], ['lb', 'lb']];
// ISO 2768-1: what a size without a tolerance of its own may be off by. Drawings, stack-ups and the Parameters window read it (DM-099).
export const GENERAL_TOLERANCE_CHOICES = [['f', 'ISO 2768 fine'], ['m', 'ISO 2768 medium'], ['c', 'ISO 2768 coarse'], ['v', 'ISO 2768 very coarse']];
export const DRAWING_STANDARD_CHOICES = [['ISO', 'ISO GPS'], ['ASME', 'ASME Y14.5']];
export const PROJECTION_CHOICES = [['first', 'First angle (ISO, Europe)'], ['third', 'Third angle (ANSI, US)']];

let current = { units: null, precision: null, angles: null, mass: null };
const listeners = new Set();
const subscribe = listener => { listeners.add(listener); return () => listeners.delete(listener); };
const pick = (value, choices) => choices.some(([key]) => key === value) ? value : null;

// The active model tab reports its file's settings; an inactive or closed one clears them.
export function setDocumentDisplay(next) {
  const units = UNIT_CHOICES.includes(next?.units) ? next.units : null, precision = Number.isInteger(next?.precision) ? next.precision : null;
  const angles = pick(next?.angle_units, ANGLE_CHOICES), mass = pick(next?.mass_units, MASS_CHOICES);
  if (units === current.units && precision === current.precision && angles === current.angles && mass === current.mass) return;
  current = { units, precision, angles, mass };
  listeners.forEach(listener => listener());
}

// The units and decimals to show lengths in: the file's, else the Preferences'. Angles in degrees and masses in kg unless the
// file says otherwise (there is no Preferences value for those).
export const displayFor = (document, settings) => ({
  units: UNIT_CHOICES.includes(document?.units) ? document.units : settings['design.units'],
  decimals: Number.isInteger(document?.precision) ? document.precision : settings['design.lengthDecimals'],
  angles: pick(document?.angles ?? document?.angle_units, ANGLE_CHOICES) || 'deg',
  mass: pick(document?.mass ?? document?.mass_units, MASS_CHOICES) || 'kg',
  dual: UNIT_CHOICES.includes(settings['design.dualUnits']) ? settings['design.dualUnits'] : '',   // PF-062: labels only (format.lengthShown)
  fractions: Number(settings['design.inchFractions']) || 0, ...(settings['design.feetInches'] ? { feetInches: true } : {}),
});

const MASS_FACTORS = { g: 1000, kg: 1, lb: 1 / 0.45359237 };
// A mass given in kg, shown in the file's mass unit with four significant figures.
export const formatMass = (kg, unit = 'kg') => kg === null || kg === undefined || !Number.isFinite(kg) ? ''
  : `${Number((kg * (MASS_FACTORS[unit] || 1)).toPrecision(4))} ${MASS_FACTORS[unit] ? unit : 'kg'}`;
// An angle given in degrees, in the file's angle unit: the one formatter's (format.js angleIn, audit X-001), named as before for its callers.
export { angleIn as formatAngleIn } from './format.js';

export function useDisplayUnits() {
  const settings = useSettings();
  const file = useSyncExternalStore(subscribe, () => current);
  return displayFor(file, settings);
}


// The text properties Design Properties edits (the keys are the server's whitelist in studio_document.py), and what an OK sends.
export const PROPERTY_FIELDS = [
  ['project', 'Project'], ['part_number', 'Part number'], ['revision', 'Revision'], ['author', 'Author'], ['organization', 'Organization'],
  ['description', 'Description'], ['license', 'Licence'],
];

export const changedProperties = (opened = {}, edited = {}) => Object.fromEntries(
  PROPERTY_FIELDS.map(([key]) => [key, String(edited[key] ?? '').trim()]).filter(([key, text]) => text !== String(opened[key] ?? '').trim()));

