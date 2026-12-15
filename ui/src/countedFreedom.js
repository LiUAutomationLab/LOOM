// What each part of an assembly can still do, counted by the server from all its mates together (motion.freedoms, mtstudio/motion/linkage.py): a part of a
// Mate set, of a ring of mate lines or of a chain of joints gets its own number (gap audit AS-087). Asked again after every build; until the answer comes,
// and for a mate the server has no conditions for, the mates' kinds say it (mateFreedom.js).
import { useEffect, useRef, useState } from 'react';

/** { dof, text } of a part from the server's count, or null when it has none. */
export function countedPart(counted, part) {
  const found = counted?.[part];
  if (!found || !Number.isFinite(found.dof)) return null;
  const alone = found.dof > found.held && found.held === 0 ? ', the other parts follow' : '';
  return { dof: found.dof, text: `${found.dof} DOF${found.dof ? ' left' : ''}: ${found.text}${found.dof ? alone : ''} (${(found.by || []).join(', ')})` };
}

/** The arrows of a part from the server's count: { slides, turns, by }, or null. A part that goes along a curve with the linkage shows the way it goes now. */
export function countedMotions(counted, part) {
  const found = counted?.[part];
  if (!found || !Number.isFinite(found.dof)) return null;
  return { slides: found.linked && found.way ? [found.way] : found.slides || [], turns: (found.turns || []).map(turn => turn.axis), by: (found.by || [])[0] || part };
}

/** The count for the model on screen: asked when a build is done (`trace` is new) and there are mates. */
export function useCountedFreedom(run, trace, mates, source) {
  const [counted, setCounted] = useState({}), latest = useRef(run);
  latest.current = run;
  useEffect(() => {
    if (!mates || !trace || !latest.current) { setCounted({}); return undefined; }
    let live = true;
    const timer = window.setTimeout(() => Promise.resolve(latest.current('motion.freedoms', {})).then(reply => { if (live) setCounted(reply?.ok ? reply.parts || {} : {}); }).catch(() => { if (live) setCounted({}); }), 250);
    return () => { live = false; window.clearTimeout(timer); };
  }, [trace, mates, source]);   // eslint-disable-line react-hooks/exhaustive-deps
  return counted;
}
