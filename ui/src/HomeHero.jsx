import React, { useEffect, useRef, useState } from 'react';
import { Box, Check, ChevronDown, CircleDot, FileCode2, Pause, PenLine, Play, SkipBack, SlidersHorizontal } from 'lucide-react';
import Logo from './Logo.jsx';
import { t } from './i18n/index.js';
import HeroFilm from './HeroFilm.jsx';
import PackFilm from './PackFilm.jsx';
import { away } from './stillness.js';
import { CHAPTERS, PACK, PACK_SECONDS, chapterAt, loopRange } from './packFilm.js';
import { FILM_SECONDS, assembleStart, filmCode } from './homeFilm.js';
import { FRAME_SECONDS, LOOP, STEPS, clamp01, iso, isoCircle, polygon, progressOf, sceneAt, showcaseLength, showcaseState } from './homeHero.js';

// The animated preview at the top of the Start screen: a plate is sketched, extruded, drilled and widened, while the
// MT text on the left and the history bar underneath follow along. It is drawn, not recorded, so it stays sharp at
// any size, follows the light or dark theme, and costs no video file. Clicking a step on the history bar jumps to it.
const ICONS = { sketch: PenLine, extrude: Box, hole: CircleDot, parameter: SlidersHorizontal };
const reducedMotion = () => { try { return window.matchMedia('(prefers-reduced-motion: reduce)').matches; } catch { return false; } };

// One line of MT text with its words coloured: comments, numbers, keywords and class names (Geometry.Points.PointXYZ).
const KEYWORDS = new Set(['module', 'parameter', 'let', 'append', 'to', 'if', 'else', 'for', 'each', 'in', 'output', 'source']);
function Code({ text }) {
  return <>{text.split(/(\/\/.*$|"[^"]*"|\b\d+(?:\.\d+)?\b|\b[A-Z]\w*(?:\.\w+)*|\b[a-z]+\b)/).map((part, index) => {
    if (index % 2 === 0 || !part) return part;
    const kind = part.startsWith('//') ? 'com' : part.startsWith('"') ? 'str' : /^\d/.test(part) ? 'num' : /^[A-Z]/.test(part) ? 'cls' : KEYWORDS.has(part) ? 'kw' : part === 'inputs' ? 'type' : null;
    return kind ? <span key={index} className={`hc-${kind}`}>{part}</span> : part;
  })}</>;
}

const at = ([x, y]) => `${x.toFixed(1)} ${y.toFixed(1)}`;

function Plate({ scene }) {
  const { width, depth, height, holeRadius } = scene, cos = Math.cos(Math.PI / 6), sin = Math.sin(Math.PI / 6), scale = 2.1;
  const frame = { scale, originX: 320 - (width - depth) * cos * scale / 2, originY: 196 - (width + depth) * sin * scale / 2 };
  const p = (x, y, z) => iso(x, y, z, frame);
  const base = [p(0, 0, 0), p(width, 0, 0), p(width, depth, 0), p(0, depth, 0)];
  const left = [p(0, depth, 0), p(width, depth, 0), p(width, depth, height), p(0, depth, height)];
  const right = [p(width, 0, 0), p(width, depth, 0), p(width, depth, height), p(width, 0, height)];
  const top = [p(0, 0, height), p(width, 0, height), p(width, depth, height), p(0, depth, height)];
  const mouth = isoCircle(width / 2, depth / 2, height, holeRadius, frame), floor = isoCircle(width / 2, depth / 2, 0, holeRadius, frame);
  const grid = [];
  for (let k = -60; k <= 180; k += 20) { grid.push([p(k, -60, 0), p(k, 180, 0)], [p(-60, k, 0), p(180, k, 0)]); }
  return <svg className="hero-svg" viewBox="0 0 640 360" aria-hidden="true">
    <defs>
      <radialGradient id="hero-fade" cx="50%" cy="52%" r="52%"><stop offset="0" stopColor="#fff" /><stop offset="1" stopColor="#fff" stopOpacity="0" /></radialGradient>
      <mask id="hero-grid-mask"><rect width="640" height="360" fill="url(#hero-fade)" /></mask>
      <filter id="hero-blur" x="-30%" y="-30%" width="160%" height="160%"><feGaussianBlur stdDeviation="9" /></filter>
      {mouth && <clipPath id="hero-hole-clip"><path d={mouth} /></clipPath>}
    </defs>
    <g mask="url(#hero-grid-mask)" className="hero-grid">{grid.map(([a, b], index) => <line key={index} x1={a[0]} y1={a[1]} x2={b[0]} y2={b[1]} />)}</g>
    <path className="hero-shadow" d={polygon(base.map(([x, y]) => [x + 10, y + 12]))} opacity={0.5 * scene.extrude} filter="url(#hero-blur)" />
    <path className="hero-sketch-fill" d={polygon(base)} opacity={scene.sketch * (1 - 0.7 * scene.extrude)} />
    {height > 0.05 && <>
      <path className="hero-face hero-face-left" d={polygon(left)} />
      <path className="hero-face hero-face-right" d={polygon(right)} />
      <path className="hero-face hero-face-top" d={polygon(top)} />
      <path className="hero-edge" d={polygon(top)} fill="none" />
      <path className="hero-edge hero-edge-soft" d={`M${at(left[0])}L${at(left[3])}M${at(left[1])}L${at(left[2])}M${at(right[0])}L${at(right[3])}`} fill="none" />
    </>}
    {mouth && <g>
      <path className="hero-hole-wall" d={mouth} />
      <g clipPath="url(#hero-hole-clip)"><path className="hero-hole-floor" d={floor} /></g>
      <path className="hero-edge" d={mouth} fill="none" />
    </g>}
    <path className="hero-outline" d={polygon(base)} fill="none" pathLength="1" strokeDasharray="1" strokeDashoffset={1 - scene.sketch} opacity={1 - 0.75 * scene.extrude} />
    {scene.sketch > 0 && scene.extrude === 0 && base.map(([x, y], index) => <circle key={index} className="hero-corner" cx={x} cy={y} r="3.2" opacity={clamp01(scene.sketch * 4 - index * 0.8)} />)}
  </svg>;
}


// Showcase entries are baked pictures of a real model being built step by step (see ui/public/showcase), each step with the
// real MT code that makes it. The code is typed out first and the picture fades in as the last line lands, so the text
// visibly becomes the solid. The drawn plate is one of the choices only when index.json says so, and it is the whole show
// when no pictures are shipped. When a loop ends, another entry is picked at random.
const VISIBLE_LINES = 13;
const PLATE = { id: 'plate', title: 'Standoff', plate: true };
const lengthOf = entry => (entry.plate ? LOOP : entry.kind === 'pack' ? PACK_SECONDS : entry.film ? FILM_SECONDS : showcaseLength(entry));
// What the film picker chose: { id, chapter } to keep playing one film (or one chapter of a chaptered film), or null to play them all in turn.
const CHOICE_KEY = 'mt-hero-film';
// The first time (nothing chosen yet) the ToolBox film plays; "Play all" is remembered as its own choice, so it is not mistaken for a first visit.
const FIRST_CHOICE = { id: 'ToolBox' };
const readChoice = () => {
  try {
    const stored = localStorage.getItem(CHOICE_KEY);
    if (stored === null) return FIRST_CHOICE;
    const value = JSON.parse(stored);
    return value && typeof value.id === 'string' ? value : null;
  } catch { return FIRST_CHOICE; }
};
const saveChoice = value => { try { localStorage.setItem(CHOICE_KEY, JSON.stringify(value)); } catch { /* not remembered */ } };   // null ("Play all") is stored too
const rangeOf = (entry, choice) => (entry?.kind === 'pack' && choice?.id === entry.id ? loopRange(choice.chapter) : [0, lengthOf(entry || PLATE)]);
const stillAt = entry => (entry.plate ? 8.4 : entry.kind === 'pack' ? PACK.openTo + 0.6 : entry.film ? 17 : showcaseLength(entry) - 0.6);   // reduced motion: one still frame of the finished work

// The file chip of the film window is a menu: pick a film (or one chapter of the ToolBox film), or play them all in turn.
function FilmPicker({ entries, current, choice, onPick }) {
  const [open, setOpen] = useState(false), root = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const away = event => { if (event.type === 'keydown' ? event.key === 'Escape' : !root.current?.contains(event.target)) setOpen(false); };
    window.addEventListener('pointerdown', away); window.addEventListener('keydown', away);
    return () => { window.removeEventListener('pointerdown', away); window.removeEventListener('keydown', away); };
  }, [open]);
  const pick = value => { setOpen(false); onPick(value); };
  const name = current.path ? current.path.split('/').pop() : `${(current.title || 'Model').replace(/\s/g, '')}.mt`;   // the model's own file name
  const mark = on => <span className="hw-pick-check">{on && <Check size={12} />}</span>;
  return <span className="hw-picker" ref={root} onClick={event => event.stopPropagation()}>
    <button type="button" className="hw-tab hw-tab-button" aria-haspopup="menu" aria-expanded={open} title={t('Choose a film')} onClick={() => setOpen(value => !value)}>{name}<ChevronDown size={11} /></button>
    {open && <div className="hw-pick-menu" role="menu" aria-label={t('Films')}>
      {entries.filter(entry => !entry.plate).map(entry => <React.Fragment key={entry.id}>
        <button type="button" role="menuitemradio" aria-checked={choice?.id === entry.id && !Number.isInteger(choice.chapter)} onClick={() => pick({ id: entry.id })}>
          {mark(choice?.id === entry.id && !Number.isInteger(choice.chapter))}<span>{entry.title}{entry.chapters ? t(': all three') : ''}</span><small>{entry.kind === 'pack' ? `${Math.round(PACK_SECONDS)} s` : entry.film ? `${Math.round(FILM_SECONDS)} s` : 'pictures'}</small></button>
        {(entry.chapters || []).map((chapter, index) => <button type="button" key={chapter} role="menuitemradio" className="hw-pick-sub" aria-checked={choice?.id === entry.id && choice.chapter === index}
          onClick={() => pick({ id: entry.id, chapter: index })}>{mark(choice?.id === entry.id && choice.chapter === index)}<span>{chapter}</span><small>{Math.round(CHAPTERS[index].to - CHAPTERS[index].from)} s</small></button>)}
      </React.Fragment>)}
      <span className="hw-pick-rule" />
      <button type="button" role="menuitemradio" aria-checked={!choice} onClick={() => pick(null)}>{mark(!choice)}<span>{t('Play all, one after another')}</span></button>
    </div>}
  </span>;
}
const pickNext = (entries, current) => {
  const others = entries.filter(entry => entry.id !== current?.id);
  return others.length ? others[Math.floor(Math.random() * others.length)] : current || PLATE;
};

function Showcase({ entry, time }) {
  const { step, picture } = showcaseState(entry, time), length = showcaseLength(entry);
  const fade = time > length - 0.5 ? Math.max(0, (length - time) / 0.5) : 1;
  return <div className="hw-view hw-showcase" style={{ opacity: fade }}>
    <div className="hw-frames" style={{ transform: `scale(${1 + 0.025 * time / length})` }}>
      {entry.frames.map((frame, i) => <img key={frame.src} src={frame.src} alt="" className={i === picture ? 'on' : ''} draggable="false" />)}
    </div>
    <div className="hero-caption" key={`${step}-${picture >= step}`}>{picture >= step ? entry.frames[step].label : t('Writing {label}…', { label: entry.frames[step].label })}</div>
  </div>;
}

export default function HomeHero({ onNewFile }) {
  const [entries, setEntries] = useState([]);
  const [entry, setEntry] = useState(null), [ready, setReady] = useState(false), [films, setFilms] = useState({});
  const [time, setTime] = useState(() => (reducedMotion() ? 8.4 : 0));
  const [playing, setPlaying] = useState(() => !reducedMotion());
  const [choice, setChoice] = useState(readChoice);
  const clock = useRef({ t: time, last: 0, visible: true, playing, entries: [], entry: PLATE, choice }), host = useRef(null);
  clock.current.playing = playing; clock.current.entry = entry || PLATE; clock.current.entries = entries; clock.current.choice = choice;
  useEffect(() => {
    let alive = true;
    // index.json is a list of models, or { plate: false, models: [...] } to leave the drawn demo out of the rotation.
    fetch('showcase/index.json').then(reply => (reply.ok ? reply.json() : [])).catch(() => []).then(rows => {
      if (!alive) return;
      const list = Array.isArray(rows) ? rows : Array.isArray(rows?.models) ? rows.models : [];
      const usable = list.filter(row => row?.id && Array.isArray(row.frames) && row.frames.length > 1);
      const all = usable.length ? usable : [PLATE];   // the drawn plate is only the fallback when no pictures are shipped: it is not part of the show
      const chosen = clock.current.choice && all.find(row => row.id === clock.current.choice.id);
      const first = chosen || all[Math.floor(Math.random() * all.length)];
      clock.current.loaded = true; setEntries(all); clock.current.entries = all;
      if (clock.current.started) return;   // the drawn demo is already playing (the server was slow): the show joins at the next loop
      clock.current.entry = first;
      clock.current.t = reducedMotion() ? stillAt(first) : rangeOf(first, clock.current.choice)[0];
      setEntry(first); setTime(clock.current.t); setReady(true);
    });
    // The pictures come from the same server that evaluates models, which can be busy: the stage waits for them rather than showing the drawn plate.
    return () => { alive = false; };
  }, []);
  useEffect(() => {
    if (reducedMotion()) return undefined;
    let frame = 0;
    const watcher = typeof IntersectionObserver === 'function' ? new IntersectionObserver(([row]) => { clock.current.visible = row.isIntersecting; }) : null;
    if (watcher && host.current) watcher.observe(host.current);
    const tick = now => {
      const state = clock.current, dt = state.last ? Math.min(0.1, (now - state.last) / 1000) : 0;
      state.last = now;
      if (state.playing && state.visible && !document.hidden && !away()) {
        state.t += dt;
        const [from, to] = rangeOf(state.entry, state.choice);
        if (state.t >= to) {
          state.t = from;
          if (!state.choice && state.entries.length) { const next = pickNext(state.entries, state.entry); if (next.id !== state.entry.id) { state.entry = next; setEntry(next); } }   // a picked film keeps playing
        }
        setTime(state.t);
      }
      frame = window.requestAnimationFrame(tick);
    };
    frame = window.requestAnimationFrame(tick);
    return () => { window.cancelAnimationFrame(frame); watcher?.disconnect(); };
  }, []);
  useEffect(() => {   // a film's triangles are fetched when it comes up, and joined with the code of each step
    if (!entry?.film || films[entry.id]) return undefined;
    let alive = true;
    fetch(entry.film).then(reply => reply.json()).then(data => {
      if (!alive) return;
      if (entry.kind === 'pack') { setFilms(known => ({ ...known, [entry.id]: data })); return; }   // the ToolBox film carries its own code and chapters
      const steps = data.steps.map((step, index) => ({ ...step, code: entry.frames[index]?.code || [] }));
      setFilms(known => ({ ...known, [entry.id]: { title: entry.title, header: entry.header || [], steps } }));
    }).catch(() => {});
    return () => { alive = false; };
  }, [entry]);
  const seek = seconds => { clock.current.t = seconds; setTime(seconds); setPlaying(true); };
  const pickFilm = value => {   // from the picker: play that film (or chapter) from its start, or go back to playing them all
    setChoice(value); saveChoice(value); clock.current.choice = value;
    const target = value ? entries.find(row => row.id === value.id) : clock.current.entry;
    if (!target) return;
    const start = reducedMotion() ? stillAt(target) : rangeOf(target, value)[0];
    clock.current.entry = target; clock.current.t = start; setEntry(target); setTime(start); setPlaying(!reducedMotion());
  };
  const current = entry || PLATE, isFilm = Boolean(current.film), showcase = !current.plate && !isFilm;
  const scene = sceneAt(time), active = STEPS[scene.activeIndex], live = showcase ? showcaseState(current, time) : null;
  const count = showcase ? current.frames.length : STEPS.length;
  const frameIndex = showcase ? live.step : scene.activeIndex;
  const local = showcase ? clamp01(live.local) : active ? progressOf(active, scene.t) : 0;
  const fill = showcase ? (frameIndex + 0.5 + local * (frameIndex < count - 1 ? 1 : 0.5)) / count
    : scene.activeIndex < 0 ? (0.5 / count) * clamp01(scene.t / STEPS[0].from) : (scene.activeIndex + 0.5 + local * (scene.activeIndex < count - 1 ? 1 : 0.5)) / count;
  const lines = [
    { text: `parameter Length width = ${Math.round(scene.width)} mm;`, shown: true, hot: active?.id === 'parameter' },
    { text: 'parameter Length depth = 56 mm;', shown: true },
    ...STEPS.slice(0, 3).map((step, index) => ({ text: step.code, shown: scene.activeIndex >= index, hot: scene.activeIndex === index })),
  ];
  const typed = showcase ? live.lines.slice(-VISIBLE_LINES) : [];
  return <section className={`home-hero ${ready ? 'ready' : ''}`} ref={host} aria-label={t('LOOM')}>
    <div className="hero-copy">
      <h1>{t('Give your AI agent')} <span>{t('a CAD workshop.')}</span></h1>
      <p>{t('Say what you need in the Chat and an agent builds it, with your own local LLM if you like. Every step is a line you can read and change.')}</p>
      <div className="hero-actions">
        <button type="button" className="hero-button primary" onClick={onNewFile} title={t('Make a new file; the Chat opens beside it')}>{t('Build a part with the Chat')}</button>
      </div>
    </div>
    <div className="hero-stage">
      {isFilm ? <div className="hero-window hero-window-film">
        <div className="hw-bar"><Logo size={14} /><b>{t('LOOM')}</b><FilmPicker entries={entries} current={current} choice={choice} onPick={pickFilm} />
          <span className="hw-lens" aria-hidden="true">{['Nodes', '3D', 'Code', 'Graph', 'Split'].map(name => <i key={name} className={name === '3D' ? 'on' : ''}>{name}</i>)}</span></div>
        {current.kind === 'pack' ? <PackFilm film={films[current.id]} time={time} paused={!playing} onToggle={() => setPlaying(value => !value)} />
          : <HeroFilm film={films[current.id]} time={time} paused={!playing} onToggle={() => setPlaying(value => !value)} />}
        {current.kind === 'pack' ? <div className="hw-history hw-chapters">
          <span className="hw-history-label">{t('History')}</span>
          <button type="button" className="hw-transport" aria-label={t('Restart the film')} onClick={() => seek(rangeOf(current, choice)[0])}><SkipBack size={12} /></button>
          <button type="button" className="hw-transport" aria-label={playing ? t('Pause the film') : t('Play the film')} onClick={() => setPlaying(value => !value)}>{playing ? <Pause size={12} /> : <Play size={12} />}</button>
          <div className="hw-chapter-row">{CHAPTERS.map((chapter, index) => { const now = chapterAt(time) === index, fill = clamp01((time - chapter.from) / (chapter.to - chapter.from));
            return <button type="button" key={chapter.name} className={`hw-chapter${now ? ' now' : ''}`} aria-label={t('Jump to: {name}', { name: chapter.name })} aria-current={now ? 'step' : undefined}
              onClick={() => (choice?.id === current.id && Number.isInteger(choice.chapter) ? pickFilm({ id: current.id, chapter: index }) : seek(chapter.from + 0.05))}>
              <span className="hw-chapter-bar"><i style={{ width: `${fill * 100}%` }} /></span><small>{chapter.name}</small></button>; })}</div>
        </div> : <div className="hw-history" style={{ '--steps': current.frames.length }}>
          <span className="hw-history-label">{t('History')}</span>
          <button type="button" className="hw-transport" aria-label={t('Restart the film')} onClick={() => seek(0)}><SkipBack size={12} /></button>
          <button type="button" className="hw-transport" aria-label={playing ? t('Pause the film') : t('Play the film')} onClick={() => setPlaying(value => !value)}>{playing ? <Pause size={12} /> : <Play size={12} />}</button>
          <div className="hw-steps hw-steps-many">
            <span className="hw-rail"><i style={{ width: `${Math.min(100, time / FILM_SECONDS * 100)}%` }} /></span>
            {current.frames.map((frame, index) => { const stage = films[current.id] ? filmCode(films[current.id], time).active : -1, reached = time >= assembleStart(index, current.frames.length);
              return <button type="button" key={frame.label + index} title={frame.label} aria-label={t('Jump to: {label}', { label: frame.label })} className={`hw-step hw-dot hw-mini ${reached ? 'done' : ''} ${stage === index ? 'now' : ''}`}
                style={{ left: `${(index + 0.5) / current.frames.length * 100}%` }} onClick={() => seek(assembleStart(index, current.frames.length) + 0.1)} />; })}
          </div>
        </div>}
      </div> : <div className="hero-window" role="img" aria-label={t('An animated preview: the MT code of {title} is typed out step by step and the model appears as each step lands.', { title: current.title })}>
        <div className="hw-bar"><Logo size={14} /><b>{t('LOOM')}</b>{entries.some(row => !row.plate) ? <FilmPicker entries={entries} current={current} choice={choice} onPick={pickFilm} /> : <span className="hw-tab">{current.title}.mt</span>}</div>
        {!showcase && <div className="hw-ribbon">{STEPS.map((step, index) => { const Icon = ICONS[step.id]; return <span key={step.id} className={`hw-tool ${scene.activeIndex === index ? 'on' : ''}`}><Icon size={14} /><small>{step.label}</small></span>; })}</div>}
        <div className="hw-body">
          <aside className={`hw-code ${showcase ? 'typed' : ''}`} aria-hidden="true">
            <div className="hw-code-head"><FileCode2 size={12} />{current.title}.mt</div>
            {showcase ? typed.map((line, index) => <div key={line.number} className="hw-line shown" style={{ opacity: 0.45 + 0.55 * (index + 1) / typed.length }}><i>{line.number}</i><code><Code text={line.text} />{index === typed.length - 1 && <b className="hw-cursor" />}</code></div>)
              : lines.map((line, index) => <div key={index} className={`hw-line ${line.shown ? 'shown' : ''} ${line.hot ? 'hot' : ''}`}><i>{index + 1}</i><code><Code text={line.text} /></code></div>)}
          </aside>
          {showcase ? <Showcase entry={current} time={time} /> : <div className="hw-view" style={{ opacity: scene.fade }}>
            <Plate scene={scene} />
            {active && <div className="hero-caption" key={active.id}>{active.caption}</div>}
            <div className={`hw-param ${scene.activeIndex === 3 ? 'on' : ''}`}><small>width</small><b>{Math.round(scene.width)} mm</b>
              <span className="hw-track"><i style={{ width: `${scene.parameter * 100}%` }} /><em style={{ left: `${scene.parameter * 100}%` }} /></span></div>
          </div>}
        </div>
        <div className="hw-history" style={{ '--steps': count }}>
          <span className="hw-history-label">{t('History')}</span>
          <button type="button" className="hw-transport" aria-label={t('Restart the preview')} onClick={() => seek(0)}><SkipBack size={12} /></button>
          <button type="button" className="hw-transport" aria-label={playing ? t('Pause the preview') : t('Play the preview')} onClick={() => setPlaying(value => !value)}>{playing ? <Pause size={12} /> : <Play size={12} />}</button>
          <div className="hw-steps">
            <span className="hw-rail"><i style={{ width: `${fill * 100}%` }} /></span>
            {showcase ? current.frames.map((frame, index) => <button type="button" key={frame.src} title={frame.label} aria-label={t('Jump to: {label}', { label: frame.label })}
              className={`hw-step hw-dot ${frameIndex >= index ? 'done' : ''} ${frameIndex === index ? 'now' : ''}`} style={{ left: `${(index + 0.5) / count * 100}%` }} onClick={() => seek(index * FRAME_SECONDS + 0.02)}>{index + 1}</button>)
              : STEPS.map((step, index) => { const Icon = ICONS[step.id]; return <button type="button" key={step.id} title={step.caption} aria-label={t('Jump to: {caption}', { caption: step.caption })}
                className={`hw-step ${scene.activeIndex >= index ? 'done' : ''} ${scene.activeIndex === index ? 'now' : ''}`} style={{ left: `${(index + 0.5) / count * 100}%` }} onClick={() => seek(step.from + 0.02)}><Icon size={13} /></button>; })}
          </div>
        </div>
      </div>}
    </div>
  </section>;
}
