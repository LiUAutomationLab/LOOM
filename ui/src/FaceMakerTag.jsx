// A (face makers): resting the pointer on a face in the Faces or All pick mode shows which step made it, beside the pointer. The 3D view sends
// `mt-face-hover` ({ meshId, face, x, y } or null) as the pointer moves; the tag waits for the pointer to rest, asks for the body's makers
// once (faceMakers.js) and shows the step: its module, the call inside it, the sketch entity the face was swept from.
// Also the legend of Colour by feature (D): `mt-feature-legend` ({ rows: [{ module, colour }] } or null) from the 3D view.
import React, { useEffect, useRef, useState } from 'react';
import { makersOf, makerOfFace, makerText } from './faceMakers.js';
import './faceMakers.css';
import { t } from './i18n/index.js';

const REST_MS = 350;

export default function FaceMakerTag() {
  const [tag, setTag] = useState(null);
  const timer = useRef(0), last = useRef(null);
  useEffect(() => {
    const heard = event => {
      const at = event.detail;
      window.clearTimeout(timer.current);
      if (!at) { last.current = null; setTag(null); return; }
      const same = last.current && last.current.meshId === at.meshId && last.current.face === at.face;
      last.current = at;
      if (same) return;      // the same face: the tag stays where it came up
      setTag(null);
      timer.current = window.setTimeout(() => {
        const wanted = last.current;
        makersOf(wanted.meshId).then(() => {
          if (last.current !== wanted) return;
          const step = makerOfFace(wanted.meshId, wanted.face);
          setTag(step ? { ...makerText(step), x: wanted.x, y: wanted.y } : null);
        });
      }, REST_MS);
    };
    const gone = () => { window.clearTimeout(timer.current); last.current = null; setTag(null); };
    window.addEventListener('mt-face-hover', heard);
    window.addEventListener('pointerdown', gone, true);
    window.addEventListener('wheel', gone, true);
    return () => { window.clearTimeout(timer.current); window.removeEventListener('mt-face-hover', heard); window.removeEventListener('pointerdown', gone, true); window.removeEventListener('wheel', gone, true); };
  }, []);
  if (!tag) return null;
  const left = Math.min(tag.x + 16, window.innerWidth - 260), top = Math.min(tag.y + 18, window.innerHeight - 70);
  return <div className="face-maker-tag" role="tooltip" style={{ left, top }}>
    <strong>{tag.title}</strong>
    {tag.detail && <span>{tag.detail}</span>}
  </div>;
}

export function FeatureLegend() {
  const [rows, setRows] = useState(null), [byPart, setByPart] = useState(false);
  useEffect(() => {
    const heard = event => { setRows(event.detail?.rows?.length ? event.detail.rows : null); setByPart(event.detail?.by === 'part'); };
    window.addEventListener('mt-feature-legend', heard);
    return () => window.removeEventListener('mt-feature-legend', heard);
  }, []);
  if (!rows) return null;
  const hex = colour => `#${colour.toString(16).padStart(6, '0')}`;
  return <div className="feature-legend" aria-label={t(byPart ? 'Colour by part' : 'Colour by feature')}>
    {rows.map(row => <button type="button" key={row.module} title={t('{module}: select it in the Browser', { module: row.module })}
      onClick={() => window.dispatchEvent(new CustomEvent('mt-scene-select', { detail: { modules: row.modules || [row.module] } }))}>
      <i style={{ background: hex(row.colour) }} />{row.module}</button>)}
  </div>;
}
