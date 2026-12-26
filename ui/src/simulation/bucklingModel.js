// Buckling: the words of a run (mtstudio/physics/buckling.py) and what the 3D view draws. No React here.
export const times = value => value >= 100 ? value.toFixed(0) : value >= 10 ? value.toFixed(1) : value.toFixed(2);

/** The headline: a factor of 1 or less is a failure, and a part that yields under this load fails too, whatever the factor. */
export function bucklingVerdict(summary) {
  if (!summary) return { tone: '', text: '' };
  const yields = summary.yield_factor !== null && summary.yield_factor <= 1 ? ' It also reaches its yield strength under this load.' : '';
  if (summary.factor === null) return { tone: yields ? 'bad' : 'ok', text: `No buckling found below ${summary.far} x this load.${yields}` };
  const folds = `folds at ${times(summary.factor)} x this load`;
  if (summary.factor <= 1) return { tone: 'bad', text: `Fails: ${folds}.${yields}` };
  return { tone: yields ? 'bad' : 'close', text: `F${folds.slice(1)}.${yields}` };
}

/** Which comes first when the load grows: yielding or buckling. */
export function firstText(summary) {
  if (summary.yield_factor === null) return 'The material has no yield strength in the library, so it is not known whether it yields first.';
  const at = `the peak stress reaches the yield strength at ${times(summary.yield_factor)} x`;
  if (summary.factor === null) return `Yielding comes first: ${at} this load.`;
  if (summary.first === 'buckling') return `Buckling comes first: ${at}, after it folds.`;
  if (summary.first === 'yielding') return `Yielding comes first: ${at}, before it folds.`;
  return `Not certain which comes first: ${at}, but that peak is at the edge of a support, where the stress has no true value.`;
}

/** The part in the shape it folds to. How far it moves is not known, only the shape, so the scale has no unit. */
export function bucklingOverlay(answer, show, before) {
  if (!answer) return before(null, 'stress');
  const base = before({ ...answer, summary: { ...answer.summary, max_von_mises_at: null } }, 'stress');
  return { ...base, meshes: answer.shapes[Number(show)] || answer.shapes[0] || answer.surface, legend: { type: 'range', min: 0, max: 1 } };
}
