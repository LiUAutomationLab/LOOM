// The motion study's timeline (Audit AS-027 round 3, 2026-12-09): several joints keyed on one row of frames, each joint its own track. A track's
// keys are typed as "step: value" pairs ("1: 0, 7: 90, 13: 0"); between keys the joint moves straight, before the first and after the last it
// holds. motion.study takes them as tracks: [{parameter, keys: [{step, value}]}].

// [{step, value}] from "1: 0, 7: 90", or null when a pair does not read or a step is outside 1..steps or used twice.
export function parseKeys(text, steps) {
  const pairs = String(text || '').split(/[,;]+/).map(part => part.trim()).filter(Boolean);
  if (!pairs.length) return null;
  const keys = [];
  for (const pair of pairs) {
    const found = /^(\d+)\s*[:=]\s*(-?\d+(?:\.\d+)?)$/.exec(pair);
    if (!found) return null;
    const step = Number(found[1]), value = Number(found[2]);
    if (step < 1 || step > steps || keys.some(key => key.step === step)) return null;
    keys.push({ step, value });
  }
  return keys.sort((a, b) => a.step - b.step);
}

// The study's tracks from the editor's rows [{parameter, text}], or { error } naming the first row that does not read.
export function timelineTracks(rows = [], steps = 13) {
  const tracks = [];
  for (const row of rows) {
    if (!row.parameter) return { error: 'Choose a joint for each track' };
    if (tracks.some(track => track.parameter === row.parameter)) return { error: `${row.parameter} has two tracks` };
    const keys = parseKeys(row.text, steps);
    if (!keys) return { error: `${row.parameter}: type keys as step: value, steps 1 to ${steps}, for example 1: 0, ${steps}: 90` };
    tracks.push({ parameter: row.parameter, keys });
  }
  return { tracks };
}
