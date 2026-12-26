import React, { useEffect, useRef, useState } from 'react';
import { ArrowRight, Box } from 'lucide-react';
import { readThumbnail } from './workspaceMemory.js';
import './featuredStrip.css';
import { t } from './i18n/index.js';

const thumbName = path => path.split('/').pop().replace(/\.mt$/, '').replace(/[^A-Za-z0-9_-]/g, '');
const still = () => typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
const EDGE = 0.22;        // the outer 22% of the row on each side scrolls it
const TOP_SPEED = 16;     // pixels per frame at the very edge

function FeaturedCard({ path, title, tag, text, facts, accent, index, onOpen, dragged }) {
  const [shipped, setShipped] = useState(true);
  const picture = shipped ? `thumbs/${thumbName(path)}.jpg` : readThumbnail(path);
  return <button type="button" className="fs-card" title={path} onClick={event => { if (dragged.current) { event.preventDefault(); return; } onOpen(path); }}
    style={{ '--accent': accent, '--i': index }}>
    <span className="fs-thumb">{picture ? <img src={picture} alt="" loading="lazy" draggable="false" onError={() => setShipped(false)} /> : <Box size={22} />}</span>
    <span className="fs-tag">{tag}</span>
    <strong>{title}</strong>
    <span className="fs-swap"><small>{text}</small>
      <span className="fs-more"><span>{facts}</span><span className="fs-open">{t('Open')} <ArrowRight size={12} /></span></span></span>
  </button>;
}

// Featured models in one row that holds more than fits. Bringing the mouse toward either end scrolls the row that way,
// faster the closer it gets; in the middle it holds still so a card can be picked. A soft light in each card's colour
// follows the pointer across the cards, and hovering a card reveals its facts. Wheel, trackpad, touch and drag also scroll.
export default function FeaturedStrip({ items, onOpen }) {
  const host = useRef(null), track = useRef(null), dragged = useRef(false);
  const [shown, setShown] = useState(false), [ends, setEnds] = useState({ start: true, end: true });
  useEffect(() => {
    const node = host.current, rail = track.current;
    if (!node || !rail) return undefined;
    const edges = () => setEnds({ start: rail.scrollLeft < 4, end: rail.scrollLeft > rail.scrollWidth - rail.clientWidth - 4 });
    edges();
    rail.addEventListener('scroll', edges, { passive: true });
    // Spotlight: every card gets the pointer's position in its own coordinates, so the light crosses card borders smoothly.
    const light = event => { for (const card of rail.querySelectorAll('.fs-card')) { const box = card.getBoundingClientRect(); card.style.setProperty('--mx', `${event.clientX - box.left}px`); card.style.setProperty('--my', `${event.clientY - box.top}px`); } };
    const dark = () => { for (const card of rail.querySelectorAll('.fs-card')) card.style.setProperty('--mx', '-999px'); };
    node.addEventListener('pointermove', light); node.addEventListener('pointerleave', dark);
    if (still()) { setShown(true); return () => { rail.removeEventListener('scroll', edges); node.removeEventListener('pointermove', light); node.removeEventListener('pointerleave', dark); }; }
    const seen = new IntersectionObserver(([entry]) => { if (entry.isIntersecting) setShown(true); }, { threshold: 0.15 });
    seen.observe(node);
    const fallback = setTimeout(() => setShown(true), 2500);   // never leave the cards hidden if the observer is held back
    // Edge scroll: speed grows smoothly from nothing at the inner edge of the zone to TOP_SPEED at the row's end.
    let speed = 0, frame = 0, dragging = false;
    const run = () => {
      frame = 0;
      if (!speed || dragging) return;
      const before = rail.scrollLeft;
      rail.scrollLeft += speed;
      if (rail.scrollLeft !== before) frame = requestAnimationFrame(run);
    };
    const aim = event => {
      if (event.pointerType !== 'mouse' || dragging) return;
      const box = rail.getBoundingClientRect(), at = (event.clientX - box.left) / box.width;
      const push = at < EDGE ? -(EDGE - at) / EDGE : at > 1 - EDGE ? (at - (1 - EDGE)) / EDGE : 0;
      speed = Math.sign(push) * push * push * TOP_SPEED;
      if (speed && !frame) frame = requestAnimationFrame(run);
    };
    const halt = () => { speed = 0; };
    // Drag to scroll with the mouse too; a drag is not a click on the card under it.
    let from = 0, origin = 0;
    const down = event => { if (event.pointerType !== 'mouse' || event.button !== 0) return; dragging = true; dragged.current = false; from = event.clientX; origin = rail.scrollLeft; };
    const move = event => { if (!dragging) return; const moved = event.clientX - from; if (Math.abs(moved) > 5) { dragged.current = true; rail.scrollLeft = origin - moved; } };
    const up = () => { dragging = false; setTimeout(() => { dragged.current = false; }, 0); };
    rail.addEventListener('pointermove', aim); rail.addEventListener('pointerleave', halt); rail.addEventListener('wheel', halt, { passive: true });
    rail.addEventListener('pointerdown', down); window.addEventListener('pointermove', move); window.addEventListener('pointerup', up);
    return () => {
      clearTimeout(fallback); seen.disconnect(); if (frame) cancelAnimationFrame(frame);
      rail.removeEventListener('scroll', edges); node.removeEventListener('pointermove', light); node.removeEventListener('pointerleave', dark);
      rail.removeEventListener('pointermove', aim); rail.removeEventListener('pointerleave', halt); rail.removeEventListener('wheel', halt);
      rail.removeEventListener('pointerdown', down); window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up);
    };
  }, [items.length]);
  return <div ref={host} className={`fs-strip ${shown ? 'is-in' : ''} ${ends.start ? 'at-start' : ''} ${ends.end ? 'at-end' : ''}`}>
    <div ref={track} className="fs-track" role="list" aria-label={t('Featured models')}>
      {items.map(([path, title, tag, text, accent, facts], index) => <div role="listitem" key={path}>
        <FeaturedCard path={path} title={title} tag={tag} text={text} facts={facts} accent={accent} index={index} onOpen={onOpen} dragged={dragged} /></div>)}
    </div>
  </div>;
}
