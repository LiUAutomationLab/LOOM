import React, { useEffect, useState } from 'react';
import { MOODS, Symbols } from './Mascot3D.jsx';
import { personaOf } from './personas.js';
import './mascot3d.css';
import { t } from '../i18n/index.js';

// The flat drawing of Aref, Mehdi and Hamideh, used where WebGL is not available (Oscar has his own in Mascot2D.jsx). The same faces as the 3D
// ones, drawn from the same data (personas.js): skin, hair and beard colours, how the hair is cut, how full the beard is, the shirt. The eyes blink
// and the brows and mouth change with the mood; the mood symbols are the ones the 3D mascot shows.
const hex = value => `#${Number(value).toString(16).padStart(6, '0')}`;
const shade = (value, amount) => {   // a colour made lighter (amount > 0) or darker (< 0)
  const channel = shift => Math.max(0, Math.min(255, Math.round(((value >> shift) & 255) * (1 + amount))));
  return `#${[16, 8, 0].map(shift => channel(shift).toString(16).padStart(2, '0')).join('')}`;
};
const BROWS = {   // [left, right] vertical offsets of the outer end, middle and inner end, in drawing units (negative lifts)
  idle: [[0, 0, 0], [0, 0, 0]], thinking: [[0, 0, 0], [-2, -3, -2]], talking: [[0, -.5, 0], [0, -.5, 0]], happy: [[-1, -2, -1], [-1, -2, -1]],
  confused: [[1, 1.5, 1], [-3, -4, -3]], alert: [[-3, -4, -3], [-3, -4, -3]], reporting: [[1, 1, 1], [1, 1, 1]], sleeping: [[1.5, 1.5, 1], [1.5, 1.5, 1]],
};
const CLOSED = { happy: 'smile', sleeping: 'rest' };
const LID = { idle: 1.2, thinking: .6, talking: 1, happy: 0, confused: 1.6, alert: -.6, reporting: 1.3, sleeping: 0 };   // how much of the eye the upper lid covers, in drawing units

function mouth(mood, lip, inside) {
  const fill = { fill: lip };
  switch (mood) {
    case 'talking': return <ellipse cx="40" cy="57" rx="3.6" ry="2.7" fill={inside} stroke={lip} strokeWidth="1.1" />;
    case 'happy': return <path d="M34.5 55 Q40 62 45.5 55 Q40 57 34.5 55 Z" fill={lip} stroke={lip} strokeWidth="1" strokeLinejoin="round" />;
    case 'thinking': case 'alert': return <circle cx="40" cy="57" r="2.3" fill={inside} stroke={lip} strokeWidth="1.2" />;
    case 'confused': return <path d="M35 57 q2.5 -2.4 5 0 t5 0" fill="none" stroke={lip} strokeWidth="1.7" strokeLinecap="round" />;
    default: return <path d="M35.5 56.2 Q40 59.6 44.5 56.2 Q40 55 35.5 56.2 Z" {...fill} stroke={lip} strokeWidth="1.2" strokeLinejoin="round" />;
  }
}

export default function MascotFlat({ mood = 'idle', size = 56, label, className = '', persona: personaId = 'oscar', follow = true }) {
  const persona = personaOf(personaId), look = persona.look, colors = persona.colors || {};
  const near = { nodding: 'happy', greet: 'happy', annoyed: 'confused' }[mood] || mood;   // (the reactions the 3D look has)
  const shown = MOODS.includes(near) ? near : 'idle';
  const [blink, setBlink] = useState(false);
  const [gaze, setGaze] = useState({ x: 0, y: 0 });
  useEffect(() => {   // blink now and then, never on a fixed beat
    if (CLOSED[shown]) return undefined;
    let timer, closing;
    const next = () => { timer = window.setTimeout(() => { setBlink(true); closing = window.setTimeout(() => { setBlink(false); next(); }, 130); }, 1800 + Math.random() * 4200); };
    next();
    return () => { window.clearTimeout(timer); window.clearTimeout(closing); };
  }, [shown]);
  const root = React.useRef(null);
  useEffect(() => {   // the eyes look toward the pointer
    if (!follow || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return undefined;
    let frame = 0;
    const move = event => {
      if (frame) return;
      frame = window.requestAnimationFrame(() => {
        frame = 0;
        const box = root.current?.getBoundingClientRect();
        if (!box) return;
        const dx = event.clientX - (box.left + box.width / 2), dy = event.clientY - (box.top + box.height * 0.4), distance = Math.hypot(dx, dy) || 1, reach = Math.min(1, distance / 240);
        setGaze({ x: (dx / distance) * 1.5 * reach, y: (dy / distance) * 1 * reach });
      });
    };
    window.addEventListener('pointermove', move);
    return () => { window.removeEventListener('pointermove', move); if (frame) window.cancelAnimationFrame(frame); };
  }, [follow]);

  const skin = hex(colors.skin ?? 0x7a4a38), skinDark = shade(colors.skin ?? 0x7a4a38, -0.18), hair = hex(colors.hair ?? 0x1e1612), hairHi = shade(colors.hair ?? 0x1e1612, 0.55);
  const beard = hex(colors.beard ?? colors.hair ?? 0x1e1612), lip = hex(colors.lip ?? 0x9a5a50), inside = hex(colors.mouth ?? 0x2c1316), iris = hex(colors.iris ?? 0x2c1a11);
  const longHair = look.hair === 'long', longFace = Boolean(look.longFace), shirt = persona.shirt || '#34a56f';
  const brow = (side, [outer, middle, inner]) => {   // side -1 left, 1 right; the outer end is further from the nose
    const x = 40 + side * 9, y = 32.5, ox = x + side * 6, ix = x - side * 5.5;
    return <path d={`M${ox} ${y + 1 + outer} Q${x} ${y - 3 + middle} ${ix} ${y + inner * .4}`} fill="none" stroke={look.hair === 'long' ? shade(colors.hair ?? 0, 0.3) : hair} strokeWidth={Math.max(1.8, look.brow * 55)} strokeLinecap="round" />;
  };
  const eye = (side, lid) => {
    const x = 40 + side * 9.5, y = 38.5, closed = CLOSED[shown] || blink;
    if (closed) return <path d={shown === 'happy' ? `M${x - 4.6} ${y + 1} Q${x} ${y - 4} ${x + 4.6} ${y + 1}` : `M${x - 4.4} ${y} Q${x} ${y + 2.6} ${x + 4.4} ${y}`} fill="none" stroke="#130a07" strokeWidth="1.6" strokeLinecap="round" />;
    return <g>
      <ellipse cx={x} cy={y} rx="4.7" ry="3.5" fill="#f3ece4" />
      <circle cx={x + gaze.x} cy={y + 0.2 + gaze.y} r="2.5" fill={iris} /><circle cx={x + gaze.x} cy={y + 0.2 + gaze.y} r="1.2" fill="#050202" /><circle cx={x + gaze.x + 0.9} cy={y - 0.8 + gaze.y} r=".6" fill="#fff" />
      {lid > 0 && <path d={`M${x - 5.2} ${y - 3.6} L${x + 5.2} ${y - 3.6} L${x + 5.2} ${y - 3.5 + lid * 1.6} Q${x} ${y - 3 + lid * 2.2} ${x - 5.2} ${y - 3.5 + lid * 1.6} Z`} fill={skin} stroke="#130a07" strokeWidth=".9" />}
      <path d={`M${x - 5} ${y - 3.4 + Math.max(0, lid) * 1.4} Q${x} ${y - 4.6 + Math.max(0, lid) * 1.6} ${x + 5} ${y - 3.4 + Math.max(0, lid) * 1.4}`} fill="none" stroke="#130a07" strokeWidth={longHair ? 1.7 : 1.2} strokeLinecap="round" />
    </g>;
  };
  const [leftBrow, rightBrow] = BROWS[shown];
  const lid = LID[shown] * (look.lidScale ?? 1);
  const headRy = longFace ? 27.5 : 25.5;

  // hair: behind the head (long hair), and on top of it
  const behind = longHair && <path d="M15 36 Q13 7 40 6 Q67 7 65 36 L69 88 L11 88 Z" fill={hair} />;
  const top = {
    curlcap: <g fill={hair}><path d="M19 32 Q17 11 40 10 Q63 11 61 32 Q52 22 40 22 Q28 22 19 32 Z" />{[[22, 20], [29, 14.5], [37, 12], [45, 12], [53, 14.5], [59, 20]].map(([cx, cy]) => <circle key={cx} cx={cx} cy={cy} r="4.4" />)}</g>,
    curlytop: <g fill={hair}><path d="M18 33 Q15 9 40 8 Q65 9 62 33 Q54 20 40 20 Q26 20 18 33 Z" />{[[19, 24], [22, 16], [28, 10.5], [35, 8], [42, 7.5], [49, 9], [55, 12], [60, 17.5], [62, 25]].map(([cx, cy]) => <circle key={cx} cx={cx} cy={cy} r="5.2" />)}{[[31, 14], [40, 12], [50, 14]].map(([cx, cy]) => <circle key={cx} cx={cx} cy={cy} r="3.6" fill={hairHi} opacity=".35" />)}</g>,
    short: <g fill={hair}><path d="M19 33 Q16 10 40 9 Q64 10 61 33 Q53 24 40 24 Q27 24 19 33 Z" /><path d="M27 12 Q40 3 54 12 Q40 11 27 12 Z" /><ellipse cx="40" cy="12" rx="12" ry="3.2" fill={hairHi} opacity=".3" /></g>,
    long: <g fill={hair}><path d="M17 40 Q14 9 40 8 Q66 9 63 40 Q61 24 55 20 Q48 16 41.5 15 L40 15 Q40 20 38.5 15 Q32 16 25 20 Q19 24 17 40 Z" /><path d="M40 8 L40 15" stroke={hairHi} strokeWidth=".9" opacity=".6" fill="none" /></g>,
  }[look.hair] || null;
  const front = longHair && [-1, 1].map(side => <path key={side} d={`M${40 + side * 22} 32 Q${40 + side * 26} 56 ${40 + side * 25} 90 L${40 + side * 17} 90 Q${40 + side * 19} 60 ${40 + side * 18} 36 Z`} fill={hair} />);
  const facial = {
    trim: <path d="M20.5 40 Q20 63 40 64.5 Q60 63 59.5 40 Q58 50 50 53 Q40 50.2 30 53 Q22 50 20.5 40 Z" fill={beard} />,
    full: <path d="M18 37 Q15 71 40 75 Q65 71 62 37 Q61 52 52 56 Q40 51 28 56 Q19 52 18 37 Z" fill={beard} />,
    big: <path d="M17 38 Q14 76 40 80 Q66 76 63 38 Q62 54 52 57 Q40 52 28 57 Q18 54 17 38 Z" fill={beard} />,
  }[look.beard] || null;

  return <span ref={root} className={`e3 e3-flat e3-${shown} e3-${persona.id} ${className}`} style={{ width: size, height: size * 1.2 }} role="img" aria-label={label || t('{name}, one of the LOOM helpers', { name: persona.name })}>
    <svg viewBox="0 0 80 96" width={size} height={size * 1.2} aria-hidden="true" style={{ overflow: 'visible', display: 'block' }}>
      {behind}
      <path d="M4 96 Q4 76 24 72 L56 72 Q76 76 76 96 Z" fill={shirt} />
      <rect x="33" y="60" width="14" height="15" rx="4" fill={skinDark} />
      {!longHair && [-1, 1].map(side => <ellipse key={side} cx={40 + side * 20.2} cy="40" rx="2.8" ry="4.6" fill={skin} />)}
      <ellipse cx="40" cy={longFace ? 38 : 38.5} rx="20.5" ry={headRy} fill={skin} />
      {facial}
      <ellipse cx="40" cy="47.5" rx="2.6" ry="2.4" fill={skinDark} opacity={look.beard === 'none' ? '.55' : '.8'} />
      {eye(-1, lid)}{eye(1, lid)}
      {brow(-1, leftBrow)}{brow(1, rightBrow)}
      {mouth(shown, lip, inside)}
      {top}
      {front}
      <Symbols mood={shown} />
    </svg>
  </span>;
}
