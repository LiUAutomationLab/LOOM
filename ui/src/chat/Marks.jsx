import React from 'react';

/* The Chat's working marks: one small animated sign per kind of work, beside the line that says what it is doing now.
     think   a pair of dots circling each other          the model thinking or writing
     look    a dot on a tilted orbit, fading behind      looking at the model (view tools)
     tool    a dot with a fading tail                    running a tool: searching, reading, measuring
     build   a breathing centre with two moons           building or checking a part
   They take the chat's accent colour, and hold still when Preferences > Chat > Movement is Reduce (or the system asks for less motion). */

const calm = () => {
  const root = document.documentElement;
  return root.classList.contains('pref-chat-calm')
    || (!root.classList.contains('pref-chat-motion') && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches);
};

/** Which mark fits a step of the turn: the skill of the tool running now, or nothing while the model thinks or writes. */
export function markFor(skill = '') {
  if (/^view_/.test(skill)) return 'look';
  if (/^(propose_edit|plan_part|guided_build|build_from_drawing|agent_|step_agent|check_)/.test(skill)) return 'build';
  return skill ? 'tool' : 'think';
}

export default function Mark({ kind = 'think', size = 14, title }) {
  const still = calm();
  const label = title ? { role: 'img', 'aria-label': title } : { 'aria-hidden': true };
  const svg = children => <svg className={`mtc-mark mtc-mark-${kind}${still ? ' still' : ''}`} width={size} height={size} viewBox="0 0 40 40" {...label}>{children}</svg>;
  if (kind === 'look') return svg(<>
    <circle cx="20" cy="20" r="6" className="mtc-mark-main" />
    {still ? <circle cx="35" cy="20" r="4" className="mtc-mark-main" />
      : <circle r="4" className="mtc-mark-main">
        <animateMotion dur="2s" repeatCount="indefinite" path="M36 20 A16 7 0 1 1 4 20 A16 7 0 1 1 36 20" />
        <animate attributeName="opacity" values="1;0.25;1" keyTimes="0;0.5;1" dur="2s" repeatCount="indefinite" />
        <animate attributeName="r" values="4.2;2.4;4.2" keyTimes="0;0.5;1" dur="2s" repeatCount="indefinite" /></circle>}</>);
  if (kind === 'tool') return svg(<>
    <circle cx="20" cy="20" r="6" className="mtc-mark-main" />
    <g className="mtc-mark-spin"><path d="M20 4 A16 16 0 0 1 36 20" fill="none" className="mtc-mark-tail" strokeWidth="4" strokeLinecap="round" />
      <circle cx="36" cy="20" r="4" className="mtc-mark-main" /></g></>);
  if (kind === 'build') return svg(<>
    <g className="mtc-mark-breathe"><circle cx="20" cy="20" r="6" className="mtc-mark-main" /></g>
    <g className="mtc-mark-spin"><circle cx="20" cy="5" r="4" className="mtc-mark-main" /></g>
    <g className="mtc-mark-spin-back"><circle cx="20" cy="33" r="3.5" className="mtc-mark-soft" /></g></>);
  return svg(<g className="mtc-mark-spin"><circle cx="12" cy="20" r="7" className="mtc-mark-main" /><circle cx="32" cy="20" r="5" className="mtc-mark-soft" /></g>);
}
