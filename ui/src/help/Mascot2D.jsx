import React, { useEffect, useId, useRef, useState } from 'react';
import './mascot.css';

// Oscar, MT Studio's helper: a calm, heavy-lidded man with a wide egg-shaped head and ears, a short tight cap of hair, thick
// sloped brows, small almond eyes, a big rounded nose and a full, dark, dense curly beard over a shirt collar in the workspace
// colour. Form comes from soft overlays (warm light from the top left, a core shadow on the right, shadows under the cap and
// brows, lit curls) rather than from filters, so it stays cheap at 30-40 px.
// Moods: idle, thinking, talking, happy, confused, alert, reporting, sleeping. The lids and brows carry the expression;
// the pupils follow the pointer (--look-x/--look-y on the root), it blinks at random and the beard moves when it talks.
export const MOODS = ['idle', 'thinking', 'talking', 'happy', 'confused', 'alert', 'reporting', 'sleeping'];

const BROWS = {   // [left, right] eyebrow paths per mood; the outer end comes first
  idle: ['M16 31 Q26 21.5 36 28', 'M44 28 Q54 21.5 64 31'],
  thinking: ['M16 30 Q26 22 36 28', 'M44 24 Q54 16.5 64 25'],
  talking: ['M16 30 Q26 21 36 27', 'M44 27 Q54 21 64 30'],
  happy: ['M16 29 Q26 19.5 36 26', 'M44 26 Q54 19.5 64 29'],
  confused: ['M16 32 Q26 27 36 31', 'M44 24 Q54 15.5 64 25'],
  alert: ['M16 26 Q26 16.5 36 23', 'M44 23 Q54 16.5 64 26'],
  reporting: ['M16 30 Q26 25 36 30', 'M44 30 Q54 25 64 30'],
  sleeping: ['M16 32 Q26 28.5 36 32', 'M44 32 Q54 28.5 64 32'],
};
const LIDS = {   // how far the upper lid hangs over each eye, 0 wide open .. 11 shut
  idle: [3.6, 3.6], thinking: [2.3, 1.8], talking: [2.6, 2.6], happy: [11, 11], confused: [4.6, 1.2], alert: [0, 0], reporting: [4.2, 4.2], sleeping: [11, 11],
};
const SHUT = { happy: 'smile', sleeping: 'rest' };   // closed-eye moods draw a line instead of an eye
const EYE_Y = 42, EYE_RX = 7.8, EYE_RY = 5.4, EYES = [27.5, 52.5];
const MOUTHS = {   // a lip peeking out under the moustache; shaped per mood, open and moving while talking
  idle: <path d="M35 70 Q40 71.2 45 70 Q44.2 74.6 40 75 Q35.8 74.6 35 70 Z" className="emti-lip" />,
  thinking: <circle cx="40" cy="71.8" r="2.7" className="emti-lip emti-lip-o" />,
  talking: <rect x="33.5" y="68" width="13" height="8.5" rx="4.2" className="emti-lip emti-lip-open" />,
  happy: <path d="M32 68.5 Q40 69.8 48 68.5 Q46.5 77.5 40 78 Q33.5 77.5 32 68.5 Z" className="emti-lip" />,
  confused: <path d="M33.5 71.8 Q36.7 68.6 40 71.8 Q43.3 75 46.5 71.8" className="emti-lip emti-lip-line" />,
  alert: <circle cx="40" cy="72.2" r="3.2" className="emti-lip emti-lip-o" />,
  reporting: <ellipse cx="40.5" cy="71.8" rx="3.2" ry="2" className="emti-lip" />,
  sleeping: <ellipse cx="40" cy="71.8" rx="3.6" ry="2" className="emti-lip" />,
};

// Head, ears, cap and beard. The hair is drawn twice, once as a slightly lighter rim (so the silhouette holds on dark panels)
// and once as the fill.
const HEAD = 'M40 3 C58 3 71 15 72.5 35 C73.5 49 71 59 65 66 L15 66 C9 59 6.5 49 7.5 35 C9 15 22 3 40 3 Z';
const CAP = 'M8.6 30 C8 14 22 2.4 40 2.4 C58 2.4 72 14 71.4 30 C67 22.5 55 18.5 40 18.5 C25 18.5 13 22.5 8.6 30 Z';
const CAP_BUMPS = [[11.5, 26], [17, 22.6], [24, 20.2], [32, 18.9], [40, 18.5], [48, 18.9], [56, 20.2], [63, 22.6], [68.5, 26]];
const CAP_CURLS = 'M20 14q2.5 -3 5 0M32 9q2.5 -3 5 0M45 9q2.5 -3 5 0M57 14q2.5 -3 5 0M26 17q2 -2.5 4 0M50 17q2 -2.5 4 0M38 13.5q2 -2.5 4 0';
const BEARD = 'M7 47 C9 58 19 65 31 62 C35 61 38 63 40 64 C42 63 45 61 49 62 C61 65 71 58 73 47 C77 56 78 70 76 84 C74 98 60 106 40 106 C20 106 6 98 4 84 C2 70 3 56 7 47 Z';
const OUTLINE = [[5, 55], [3.5, 67], [4, 79], [6, 91], [12, 100], [22, 106], [33, 108.5], [40, 109.5], [47, 108.5], [58, 106], [68, 100], [74, 91], [76, 79], [76.5, 67], [75, 55]];
// A smoother edge than before: between each pair of big curls a smaller one, pushed slightly outward, so the outline is a soft
// dense fringe instead of a row of beads.
const SCALLOPS = OUTLINE.flatMap(([x, y], i) => {
  const next = OUTLINE[i + 1];
  if (!next) return [[x, y, 4.6]];
  const mx = (x + next[0]) / 2, my = (y + next[1]) / 2, dx = mx - 40, dy = my - 76, length = Math.hypot(dx, dy) || 1;
  return [[x, y, 4.6], [mx + (dx / length) * 1.1, my + (dy / length) * 1.1, 3.5]];
});
// Fine curl texture: small arcs on a jittered grid inside the beard (seeded, so every Oscar has the same beard).
function curlArcs(seed, offset, spacing, width) {
  let state = seed;
  const random = () => { state = (state * 1664525 + 1013904223) % 4294967296; return state / 4294967296; };
  const out = [];
  for (let row = 0, y = 66 + offset; y < 106; row += 1, y += spacing * 0.86) {
    for (let x = 6 + offset + (row % 2) * (spacing / 2); x < 76; x += spacing) {
      const px = x + (random() - 0.5) * 3.6, py = y + (random() - 0.5) * 3.4, w = width * (0.75 + random() * 0.55);
      const inside = ((px - 40) / 35) ** 2 + ((py - 85) / 25) ** 2 < 1;
      const mouth = px > 25 && px < 55 && py < 82;   // keep the lip and moustache clear
      if (inside && !mouth) out.push(`M${px.toFixed(1)} ${py.toFixed(1)}q${(w / 2).toFixed(1)} ${(-w * 0.7).toFixed(1)} ${w.toFixed(1)} 0`);
    }
  }
  return out.join('');
}
const CURLS = curlArcs(7, 0, 5.2, 3.6);
const CURLS_DARK = curlArcs(31, 2.4, 6.4, 3.2);
const SHIRT = 'M-1 121 L-1 113 Q-1 100 14 97 L66 97 Q81 100 81 113 L81 121 Z';
const hair = (cls, cap) => <g className={cls}>
  <path d={cap ? CAP : BEARD} />
  {(cap ? CAP_BUMPS.map(([cx, cy]) => [cx, cy, 2.4]) : SCALLOPS).map(([cx, cy, r]) => <circle key={`${cx}-${cy}`} cx={cx} cy={cy} r={r} />)}
</g>;

export default function Mascot({ mood = 'idle', size = 56, follow = true, label = 'Oscar, one of the MT Studio helpers', className = '' }) {
  const root = useRef(null);
  const id = `emti${useId().replace(/[^a-zA-Z0-9]/g, '')}`;
  const [blink, setBlink] = useState(false);
  const near = { nodding: 'happy', greet: 'happy', annoyed: 'confused' }[mood] || mood;   // (the reactions the 3D look has)
  const shown = MOODS.includes(near) ? near : 'idle';
  useEffect(() => {   // blink now and then, never on a fixed beat
    if (SHUT[shown]) return undefined;
    let timer, closing;
    const next = () => { timer = window.setTimeout(() => { setBlink(true); closing = window.setTimeout(() => { setBlink(false); next(); }, 140); }, 1800 + Math.random() * 4200); };
    next();
    return () => { window.clearTimeout(timer); window.clearTimeout(closing); };
  }, [shown]);
  useEffect(() => {   // pupils look toward the pointer
    if (!follow || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return undefined;
    let frame = 0;
    const move = event => {
      if (frame) return;
      frame = window.requestAnimationFrame(() => {
        frame = 0;
        const box = root.current?.getBoundingClientRect();
        if (!box) return;
        const dx = event.clientX - (box.left + box.width / 2), dy = event.clientY - (box.top + box.height * 0.35);
        const distance = Math.hypot(dx, dy) || 1, reach = Math.min(1, distance / 260);
        root.current.style.setProperty('--look-x', `${(dx / distance) * 2.8 * reach}px`);
        root.current.style.setProperty('--look-y', `${(dy / distance) * 1.8 * reach}px`);
      });
    };
    window.addEventListener('pointermove', move);
    return () => { window.removeEventListener('pointermove', move); if (frame) window.cancelAnimationFrame(frame); };
  }, [follow]);
  const [left, right] = BROWS[shown];
  const u = name => `url(#${id}-${name})`;
  const eye = (x, lid) => SHUT[shown]
    ? <path d={SHUT[shown] === 'smile' ? `M${x - 6.8} ${EYE_Y + 2} Q${x} ${EYE_Y - 6.4} ${x + 6.8} ${EYE_Y + 2}` : `M${x - 6.4} ${EYE_Y + 0.6} Q${x} ${EYE_Y + 4.4} ${x + 6.4} ${EYE_Y + 0.6}`} className="emti-shut" />
    : <g>
      <g className="emti-eye" clipPath={u(`eye${x}`)} style={{ '--lid': `${lid}px` }}>
        <ellipse cx={x} cy={EYE_Y} rx={EYE_RX} ry={EYE_RY} fill={u('sclera')} />
        <g className="emti-pupil"><circle cx={x} cy={EYE_Y + 0.3} r="4.3" fill={u('iris')} /><circle cx={x} cy={EYE_Y + 0.3} r="2" className="emti-pupil-core" /><circle cx={x + 1.5} cy={EYE_Y - 1.2} r="1.15" className="emti-glint" /><circle cx={x - 1.4} cy={EYE_Y + 1.7} r=".5" className="emti-glint emti-glint-soft" /></g>
        <path d={`M${x - 10.5} ${EYE_Y - EYE_RY - 40} h21 V${EYE_Y - EYE_RY} Q${x} ${EYE_Y - EYE_RY + 2.6} ${x - 10.5} ${EYE_Y - EYE_RY} Z`} className="emti-lid" />
      </g>
      <path d={`M${x - 6.6} ${EYE_Y + 3} Q${x} ${EYE_Y + 6.3} ${x + 6.6} ${EYE_Y + 3}`} className="emti-lowlid" />
      <path d={`M${x - 8.4} ${EYE_Y - 6.3} Q${x} ${EYE_Y - 10.4} ${x + 8.4} ${EYE_Y - 6.3}`} className="emti-crease" />
    </g>;
  return <span ref={root} className={`emti emti-${shown}${blink ? ' emti-blink' : ''} ${className}`} style={{ width: size, height: size * 1.5 }} role="img" aria-label={label}>
    <svg viewBox="0 0 80 120" width={size} height={size * 1.5} aria-hidden="true">
      <defs>
        {EYES.map(x => <clipPath key={x} id={`${id}-eye${x}`}><ellipse cx={x} cy={EYE_Y} rx={EYE_RX} ry={EYE_RY} /></clipPath>)}
        <clipPath id={`${id}-head`}><path d={HEAD} /></clipPath>
        <clipPath id={`${id}-beard`}><path d={BEARD} />{SCALLOPS.map(([cx, cy, r]) => <circle key={`${cx}-${cy}`} cx={cx} cy={cy} r={r} />)}</clipPath>
        <clipPath id={`${id}-cap`}><path d={CAP} />{CAP_BUMPS.map(([cx, cy]) => <circle key={`${cx}-${cy}`} cx={cx} cy={cy} r="2.4" />)}</clipPath>
        {/* skin: warm light from the top left, core shadow on the right */}
        <linearGradient id={`${id}-core`} gradientUnits="userSpaceOnUse" x1="7" y1="0" x2="73" y2="0">
          <stop offset="0" stopColor="#ffd6aa" stopOpacity=".16" /><stop offset=".4" stopColor="#ffd6aa" stopOpacity="0" />
          <stop offset=".62" stopColor="#140804" stopOpacity=".12" /><stop offset="1" stopColor="#0a0402" stopOpacity=".58" />
        </linearGradient>
        <radialGradient id={`${id}-hl`} gradientUnits="userSpaceOnUse" cx="31" cy="27" r="24"><stop offset="0" stopColor="#ffe0b8" stopOpacity=".44" /><stop offset="1" stopColor="#ffe0b8" stopOpacity="0" /></radialGradient>
        <radialGradient id={`${id}-cheek`}><stop offset="0" stopColor="#8a4a34" stopOpacity=".15" /><stop offset="1" stopColor="#8a4a34" stopOpacity="0" /></radialGradient>
        <radialGradient id={`${id}-ao`}><stop offset="0" stopColor="#0f0603" stopOpacity=".4" /><stop offset="1" stopColor="#0f0603" stopOpacity="0" /></radialGradient>
        <linearGradient id={`${id}-hairline`} gradientUnits="userSpaceOnUse" x1="0" y1="17" x2="0" y2="36"><stop offset="0" stopColor="#080302" stopOpacity=".6" /><stop offset="1" stopColor="#080302" stopOpacity="0" /></linearGradient>
        <radialGradient id={`${id}-nose`} cx=".38" cy=".32" r=".8"><stop offset="0" stopColor="#99664c" /><stop offset=".55" stopColor="#70463a" /><stop offset="1" stopColor="#452a1c" /></radialGradient>
        <radialGradient id={`${id}-ear`} cx=".35" cy=".4" r=".8"><stop offset="0" stopColor="#7c4e38" /><stop offset="1" stopColor="#4a2b1e" /></radialGradient>
        {/* eyes */}
        <linearGradient id={`${id}-sclera`} gradientUnits="userSpaceOnUse" x1="0" y1={EYE_Y - EYE_RY} x2="0" y2={EYE_Y + EYE_RY}><stop offset="0" stopColor="#bfb1a4" /><stop offset=".4" stopColor="#f3ece4" /><stop offset="1" stopColor="#e2d6cb" /></linearGradient>
        <radialGradient id={`${id}-iris`} cx=".42" cy=".4" r=".7"><stop offset="0" stopColor="#7a4e36" /><stop offset=".6" stopColor="#2e1a11" /><stop offset="1" stopColor="#150b07" /></radialGradient>
        {/* hair: lit upper left on every curl, core shadow lower right */}
        <radialGradient id={`${id}-curl`} cx=".34" cy=".28" r=".66"><stop offset="0" stopColor="#8a6a54" stopOpacity=".42" /><stop offset="1" stopColor="#8a6a54" stopOpacity="0" /></radialGradient>
        <linearGradient id={`${id}-bcore`} gradientUnits="userSpaceOnUse" x1="10" y1="56" x2="76" y2="112"><stop offset="0" stopColor="#a88568" stopOpacity=".34" /><stop offset=".42" stopColor="#000" stopOpacity="0" /><stop offset="1" stopColor="#000" stopOpacity=".62" /></linearGradient>
        <linearGradient id={`${id}-bdrop`} gradientUnits="userSpaceOnUse" x1="0" y1="96" x2="0" y2="112"><stop offset="0" stopColor="#000" stopOpacity="0" /><stop offset="1" stopColor="#000" stopOpacity=".5" /></linearGradient>
        <linearGradient id={`${id}-caphl`} gradientUnits="userSpaceOnUse" x1="0" y1="4" x2="0" y2="20"><stop offset="0" stopColor="#a88568" stopOpacity=".42" /><stop offset="1" stopColor="#a88568" stopOpacity="0" /></linearGradient>
        <linearGradient id={`${id}-shirt`} gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="80" y2="0"><stop offset="0" stopColor="#fff" stopOpacity=".22" /><stop offset=".5" stopColor="#000" stopOpacity="0" /><stop offset="1" stopColor="#000" stopOpacity=".4" /></linearGradient>
        <radialGradient id={`${id}-neck`}><stop offset="0" stopColor="#000" stopOpacity=".55" /><stop offset="1" stopColor="#000" stopOpacity="0" /></radialGradient>
      </defs>
      <g className="emti-body">
        <path d={SHIRT} className="emti-shirt" /><path d={SHIRT} fill={u('shirt')} />
        <ellipse cx="40" cy="108" rx="34" ry="10" fill={u('neck')} />
        <g className="emti-ears">
          <ellipse cx="6.2" cy="45" rx="4.4" ry="7.2" fill={u('ear')} /><ellipse cx="6.9" cy="45.5" rx="2" ry="4.2" className="emti-ear-in" />
          <ellipse cx="73.8" cy="45" rx="4.4" ry="7.2" fill={u('ear')} /><ellipse cx="73.1" cy="45.5" rx="2" ry="4.2" className="emti-ear-in" />
        </g>
        <path d={HEAD} className="emti-skin" />
        <g className="emti-eyes">{eye(EYES[0], LIDS[shown][0])}{eye(EYES[1], LIDS[shown][1])}</g>
        <g clipPath={u('head')} className="emti-light">
          <rect x="5" y="2" width="70" height="66" fill={u('core')} />
          <rect x="5" y="2" width="70" height="66" fill={u('hl')} />
          <ellipse cx="21" cy="56" rx="9" ry="6" fill={u('cheek')} /><ellipse cx="59" cy="56" rx="9" ry="6" fill={u('cheek')} />
          <rect x="5" y="17" width="70" height="19" fill={u('hairline')} />
          <ellipse cx="27.5" cy="35" rx="12" ry="4.6" fill={u('ao')} /><ellipse cx="52.5" cy="35" rx="12" ry="4.6" fill={u('ao')} />
          <ellipse cx="27.5" cy="52" rx="9" ry="3" fill={u('ao')} opacity=".5" /><ellipse cx="52.5" cy="52" rx="9" ry="3" fill={u('ao')} opacity=".5" />
          <ellipse cx="40" cy="46" rx="4.4" ry="7" fill={u('ao')} opacity=".5" />
          <ellipse cx="26" cy="20.5" rx="7" ry="2.4" transform="rotate(-14 26 20.5)" className="emti-shine" />
        </g>
        <g className="emti-nose">
          <path d="M40 38.5 C37 44 35.4 50 33.2 55 C31.4 59.4 33.6 62.6 40 62.6 C46.4 62.6 48.6 59.4 46.8 55 C44.6 50 43 44 40 38.5 Z" fill={u('nose')} />
          <ellipse cx="36.3" cy="59.3" rx="1.9" ry="1.1" className="emti-nostril" /><ellipse cx="43.7" cy="59.3" rx="1.9" ry="1.1" className="emti-nostril" />
          <ellipse cx="38.6" cy="48" rx="1.1" ry="5.4" className="emti-nose-hi" /><ellipse cx="38" cy="56.2" rx="2.7" ry="1.5" className="emti-nose-hi" />
        </g>
        <g className="emti-cap">{hair('emti-rim', true)}{hair('emti-hair', true)}<g clipPath={u('cap')}><rect x="8" y="2" width="64" height="20" fill={u('caphl')} /></g><path d={CAP_CURLS} className="emti-curl" /></g>
        <g className="emti-brows"><path d={left} className="emti-brow" /><path d={right} className="emti-brow" /></g>
        <g className="emti-beard">
          {hair('emti-rim', false)}{hair('emti-hair', false)}
          <g clipPath={u('beard')}>
            <rect x="0" y="44" width="80" height="70" fill={u('bcore')} />
            <rect x="0" y="94" width="80" height="20" fill={u('bdrop')} />
            {SCALLOPS.map(([cx, cy, r]) => <circle key={`${cx}-${cy}`} cx={cx} cy={cy} r={r} fill={u('curl')} />)}
          </g>
          <path d={CURLS} className="emti-curl-sh" transform="translate(.4 1.3)" /><path d={CURLS} className="emti-curl" /><path d={CURLS_DARK} className="emti-curl emti-curl-dk" />
          <g transform="translate(0 2)">{MOUTHS[shown]}</g>
          <path d="M25 66 Q33 58.5 40 63.5 Q47 58.5 55 66 Q47 72.5 40 69 Q33 72.5 25 66 Z" className="emti-moustache" />
          <path d="M27.5 64.6 Q33 60.4 38.5 63.4" className="emti-curl emti-mhi" />
        </g>
        {shown === 'thinking' && <g className="emti-dots"><circle cx="69" cy="10" r="2.6" /><circle cx="75" cy="3" r="1.9" /><circle cx="79.5" cy="-3" r="1.3" /></g>}
        {shown === 'sleeping' && <g className="emti-zz"><path d="M65 11 h7 l-7 7 h7" /><path d="M73 1 h5 l-5 5 h5" /></g>}
        {shown === 'alert' && <g className="emti-spark"><path d="M72 -4 v8" /><circle cx="72" cy="9.5" r="2" /></g>}
        {shown === 'confused' && <g className="emti-why"><path d="M65.5 4 a4.5 4.5 0 1 1 6 4.2 q-2.5 1.2 -2.5 4" /><circle cx="69" cy="16.5" r="1.9" /></g>}
        {shown === 'reporting' && <g className="emti-note"><rect x="49" y="77" width="24" height="29" rx="3" /><path d="M54 85h14M54 90h14M54 95h9" className="emti-note-lines" /></g>}
      </g>
    </svg>
  </span>;
}
