// Scene lighting for the 3D view: a key light you can aim, a sky/ground fill, and presets. Pure functions, so the rules are testable;
// ThreeWireframe reads the result and the Lighting ribbon changes the settings through `lightAction`.

export const TINTS = {   // [key light, sky, ground]
  neutral: [0xffffff, 0xffffff, 0xd7dde1],
  warm: [0xffe2b8, 0xfff3e0, 0xd9cbb8],
  cool: [0xdbe8ff, 0xe6f0ff, 0xc9d4e4],
  night: [0x9fb5e8, 0x8fa8d8, 0x2a3550],
};

export const PRESETS = {
  studio: { label: 'Studio', tint: 'neutral', key: 1.0, azimuth: 35, elevation: 50, ambient: 1.1 },
  daylight: { label: 'Daylight', tint: 'cool', key: 1.8, azimuth: 120, elevation: 62, ambient: 1.3 },
  soft: { label: 'Soft box', tint: 'neutral', key: 0.55, azimuth: 40, elevation: 72, ambient: 1.9 },
  dramatic: { label: 'Dramatic', tint: 'warm', key: 2.4, azimuth: 300, elevation: 24, ambient: 0.35 },
  night: { label: 'Night', tint: 'night', key: 0.6, azimuth: 205, elevation: 30, ambient: 0.8 },
};

export const LIMITS = { key: [0, 3], azimuth: [0, 360], elevation: [5, 85], ambient: [0, 3] };
export const DEFAULTS = { 'lighting.preset': 'studio', 'lighting.tint': 'neutral', 'lighting.key': 1.0, 'lighting.azimuth': 35, 'lighting.elevation': 50, 'lighting.ambient': 1.1 };

const clamp = (value, [low, high]) => Math.min(high, Math.max(low, value));
const round = value => Math.round(value * 100) / 100;

/** The settings a preset sets (all of them, so choosing a preset always gives the same light). */
export function presetSettings(name) {
  const preset = PRESETS[name];
  if (!preset) return null;
  return { 'lighting.preset': name, 'lighting.tint': preset.tint, 'lighting.key': preset.key, 'lighting.azimuth': preset.azimuth, 'lighting.elevation': preset.elevation, 'lighting.ambient': preset.ambient };
}

/**
 * What a Lighting ribbon button does: a map of setting changes, or null for an action it does not know.
 *   preset:<name>   choose a preset          reset   back to Studio
 *   az:<+/-deg>     turn the key light       el:<+/->    raise or lower it
 *   key:<+/->       brighter or dimmer       ambient:<+/->   more or less fill
 * Any manual change leaves the preset label as "custom".
 */
export function lightAction(values, action) {
  const [kind, argument = ''] = String(action).split(':');
  if (kind === 'preset') return presetSettings(argument);
  if (kind === 'reset') return presetSettings('studio');
  const delta = Number(argument);
  if (!Number.isFinite(delta) || !argument) return null;
  const change = { 'lighting.preset': 'custom' };
  if (kind === 'az') change['lighting.azimuth'] = ((Math.round(((values['lighting.azimuth'] ?? 35) + delta) / 5) * 5) % 360 + 360) % 360;
  else if (kind === 'el') change['lighting.elevation'] = clamp((values['lighting.elevation'] ?? 50) + delta, LIMITS.elevation);
  else if (kind === 'key') change['lighting.key'] = round(clamp((values['lighting.key'] ?? 1) + delta, LIMITS.key));
  else if (kind === 'ambient') change['lighting.ambient'] = round(clamp((values['lighting.ambient'] ?? 1.1) + delta, LIMITS.ambient));
  else return null;
  return change;
}

/** Resolved light for the renderer: colours, intensities and the direction the key light comes FROM (a unit vector, z up). */
export function resolveLighting(values) {
  const v = { ...DEFAULTS, ...values };
  const [keyColour, sky, ground] = TINTS[v['lighting.tint']] || TINTS.neutral;
  const azimuth = (clamp(Number(v['lighting.azimuth']), LIMITS.azimuth) * Math.PI) / 180, elevation = (clamp(Number(v['lighting.elevation']), LIMITS.elevation) * Math.PI) / 180;
  return {
    keyColour, sky, ground,
    key: clamp(Number(v['lighting.key']), LIMITS.key), ambient: clamp(Number(v['lighting.ambient']), LIMITS.ambient),
    direction: [Math.cos(elevation) * Math.cos(azimuth), Math.cos(elevation) * Math.sin(azimuth), Math.sin(elevation)],
  };
}
