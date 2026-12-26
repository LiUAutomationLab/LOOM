// Scene lighting for the 3D view and the render: a key light you can aim, a sky/ground fill, and presets. Pure functions, so the rules are
// testable; ThreeWireframe and renderStudio read the result, and Review > View > Light changes the settings through `lightAction`.
// Azimuth is measured in the model's XY plane from +X toward +Y, so it grows anticlockwise seen from above; the Front view looks along +Y,
// so a light at 270 degrees is straight in front and 180 to 270 is front left.

export const TINTS = {   // [key light, sky, ground]
  neutral: [0xffffff, 0xffffff, 0xd7dde1],
  warm: [0xffe2b8, 0xfff3e0, 0xd9cbb8],
  cool: [0xdbe8ff, 0xe6f0ff, 0xc9d4e4],
  night: [0x9fb5e8, 0x8fa8d8, 0x2a3550],
};

export const PRESETS = {
  studio: { label: 'Studio', tint: 'neutral', key: 1.0, azimuth: 235, elevation: 50, ambient: 1.1 },
  daylight: { label: 'Daylight', tint: 'cool', key: 1.8, azimuth: 120, elevation: 62, ambient: 1.3 },
  soft: { label: 'Soft box', tint: 'neutral', key: 0.55, azimuth: 40, elevation: 72, ambient: 1.9 },
  dramatic: { label: 'Dramatic', tint: 'warm', key: 2.4, azimuth: 300, elevation: 24, ambient: 0.35 },
  night: { label: 'Night', tint: 'night', key: 0.6, azimuth: 205, elevation: 30, ambient: 0.8 },
};

export const LIMITS = { key: [0, 3], azimuth: [0, 360], elevation: [5, 85], ambient: [0, 3] };
export const DEFAULTS = { 'lighting.preset': 'studio', 'lighting.tint': 'neutral', 'lighting.key': 1.0, 'lighting.azimuth': 235, 'lighting.elevation': 50, 'lighting.ambient': 1.1 };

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
  if (kind === 'az') change['lighting.azimuth'] = ((Math.round(((values['lighting.azimuth'] ?? DEFAULTS['lighting.azimuth']) + delta) / 5) * 5) % 360 + 360) % 360;
  else if (kind === 'el') change['lighting.elevation'] = clamp((values['lighting.elevation'] ?? 50) + delta, LIMITS.elevation);
  else if (kind === 'key') change['lighting.key'] = round(clamp((values['lighting.key'] ?? 1) + delta, LIMITS.key));
  else if (kind === 'ambient') change['lighting.ambient'] = round(clamp((values['lighting.ambient'] ?? 1.1) + delta, LIMITS.ambient));
  else return null;
  return change;
}

/** The light of a look as the lighting.* settings, every one filled in: what Render uses and what a shot keeps (LGT-001, LGT-007). */
export const lightValues = values => Object.fromEntries(Object.keys(DEFAULTS).map(id => [id, values?.[id] ?? DEFAULTS[id]]));

/**
 * Aim the key light so a face shows a highlight (LGT-016): the light goes where a mirror would show it, the reflection of the direction
 * to the eye in the face. Both are in the model's frame (Z up); the eye direction is from the model towards the camera.
 * Returns the lighting.* changes, or null for a normal or eye that is not a direction.
 */
export function aimAtFace(normal, toEye) {
  const unit = v => { const n = Math.hypot(...v); return n > 1e-9 && v.every(Number.isFinite) ? v.map(c => c / n) : null; };
  const n = unit(normal), e = unit(toEye);
  if (!n || !e) return null;
  const facing = n[0] * e[0] + n[1] * e[1] + n[2] * e[2] < 0 ? n.map(c => -c) : n;   // the side of the face the eye sees
  const dot = facing[0] * e[0] + facing[1] * e[1] + facing[2] * e[2];
  const l = [2 * dot * facing[0] - e[0], 2 * dot * facing[1] - e[1], 2 * dot * facing[2] - e[2]];
  const azimuth = ((Math.round(Math.atan2(l[1], l[0]) * 180 / Math.PI) % 360) + 360) % 360;
  const elevation = clamp(Math.round(Math.asin(Math.max(-1, Math.min(1, l[2]))) * 180 / Math.PI), LIMITS.elevation);
  return { 'lighting.preset': 'custom', 'lighting.azimuth': azimuth, 'lighting.elevation': elevation };
}

/** The light in the view's frame (Y up), for three.js: where the key light comes from, as a unit vector. */
export const viewDirection = ([x, y, z]) => [x, z, -y];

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
