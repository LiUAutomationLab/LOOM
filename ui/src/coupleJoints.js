// Couple two joints by clicking them (gap audit AS-062, AS-053). The words and the small sums of CoupleJoints.jsx; the server writes the link
// (joint.couple, mtstudio/studio/joint_couple.py).
export const openCoupleJoints = () => window.dispatchEvent(new CustomEvent('mt-couple-joints'));

export const RELATIONS = [
  { id: 'gear', label: 'Gears', from: 'turns', to: 'turns', asks: ['driverTeeth', 'followerTeeth'] },
  { id: 'belt', label: 'Belt or chain', from: 'turns', to: 'turns', asks: ['driverTeeth', 'followerTeeth'] },
  { id: 'linear', label: 'Two sliders', from: 'slides', to: 'slides', asks: ['ratio'] },
  { id: 'rack', label: 'Pinion and rack', from: 'turns', to: 'slides', asks: ['radius'] },
  { id: 'screw', label: 'Screw', from: 'turns', to: 'slides', asks: ['travel'] },
];
export const ASKS = { driverTeeth: 'Teeth, first', followerTeeth: 'Teeth, second', ratio: 'Ratio', radius: 'Pitch radius (mm)', travel: 'Travel a turn (mm)' };
export const FIRST = { driverTeeth: '20', followerTeeth: '40', ratio: '1', radius: '20', travel: '2' };

/** The numbers to type for a coupling: none when the teeth are read from the parts. */
export const asksOf = (kind, fromParts) => (fromParts && kind?.asks.includes('driverTeeth') ? [] : kind?.asks || []);
export const askedValues = (kind, values, fromParts) => (fromParts && kind.asks.includes('driverTeeth') ? { fromParts: true } : Object.fromEntries(kind.asks.map(ask => [ask, values[ask]])));

/** The joint a click names: the joint itself, or the last joint that moves the part clicked. */
export const jointOf = (joints = [], name = '') => joints.find(row => row.name === name) || joints.filter(row => row.part === name).pop() || null;

/** The couplings these two joints can have. */
export const relationsFor = (driver, follower) => RELATIONS.filter(row => driver?.ways?.includes(row.from) && follower?.ways?.includes(row.to));

/** What to do next, in words. */
export function coupleWords(driver, follower) {
  if (!driver) return 'Click the joint or part that drives.';
  if (!follower) return 'Now click the one that follows.';
  if (!relationsFor(driver, follower).length) return driver.ways.includes('slides') && follower.ways.includes('turns') ? 'A slider cannot drive a turning joint: click them the other way round.' : 'These two cannot be coupled.';
  return follower.follows?.length ? `${follower.name} already follows another joint.` : '';
}
