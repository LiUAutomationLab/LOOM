import React, { useEffect, useRef, useState } from 'react';
import SceneMenu, { fitMenu } from './SceneMenu.jsx';
import { historyMenu } from './sceneContext.js';
import { historyMarker, moduleClipboard, rollTo } from './historyMarker.js';
import { REPLAY_SPEEDS } from './featureReplay.js';
import { barAfterChip, featureAtPointer, markerFor, sketchPairs } from './historyStrip.js';
import { iconFor } from './moduleIcons.js';
import { ICONS } from './Ribbon.jsx';
import { moduleBuildStatus } from './mtBuildStatus.js';
import { DEFINED_MARKS, sketchStatesOf } from './browserColours.js';
import './featureReplay.css';
import { Box, Pause, Play, SkipBack, SkipForward, StepBack, StepForward } from 'lucide-react';
import { useMadeBy } from './faceMakers.js';
import { t } from './i18n/index.js';
import { reveal } from './reveal.js';

// The History strip. With the file's features known (`replay`, featureReplay.js) the chips ARE the timeline: one bar sits after a chip.
// Dragging the bar (or the arrow keys on it, or Previous / Next) rolls the History marker there: later features are not built and new
// features go in there; at the end everything builds. Play replays the build feature by feature up to the bar, then shows the bar's
// model again. Right-click Play for its speed. Each chip carries its command's icon and its build status (failed, warning, slow). Without them (a model with no MT modules) it steps through the model's outputs in
// evaluation order. Either way only the 3D view changes; the MT source is never touched.
export default function HistoryTimeline({ steps, position, onChange, modules = [], path = '', replay = null, evaluation = null, source = '' }) {
  const [playing, setPlaying] = useState(false), [menu, setMenu] = useState(null), [, bump] = useState(0);
  const madeBy = useMadeBy();   // the step that made the face picked in the 3D view: its chip is marked
  const [drag, setDrag] = useState(null), [speedMenu, setSpeedMenu] = useState(null), stripRef = useRef(null), barRef = useRef(null);
  useEffect(() => { const again = () => bump(value => value + 1); window.addEventListener('mt-history-marker', again); return () => window.removeEventListener('mt-history-marker', again); }, []);
  const positionRef = useRef(position), barAtRef = useRef(null);
  useEffect(() => { if (madeBy?.module) reveal(stripRef.current?.querySelector(`[data-chip="${CSS.escape(madeBy.module)}"]`), { block: 'nearest', inline: 'nearest' }); }, [madeBy?.module]);
  positionRef.current = position;
  const total = steps.length, byFeature = Boolean(replay && replay.count > 0);
  useEffect(() => {
    if (!playing) return undefined;
    const timer = window.setInterval(() => {
      if (positionRef.current >= total) { setPlaying(false); return; }
      onChange(positionRef.current + 1);
    }, 650);
    return () => window.clearInterval(timer);
  }, [playing, total, onChange]);
  useEffect(() => { if (position >= total) setPlaying(false); }, [position, total]);
  useEffect(() => { if (replay?.active) { setPlaying(false); onChange(null); } }, [replay?.active, onChange]);   // the replay shows whole builds: no output cut-off on top
  useEffect(() => {   // Inspect > History > Play history: replay the build from the first feature (or the first output step)
    const play = () => { if (byFeature) { replay.dispatch({ type: 'start', end: barAtRef.current }); return; }   /* up to the bar, as the Play button */ if (total < 2) return; onChange(0); setPlaying(true); };
    window.addEventListener('mt-history-play', play);
    return () => window.removeEventListener('mt-history-play', play);
  }, [total, onChange, byFeature, replay?.dispatch]);   // eslint-disable-line react-hooks/exhaustive-deps
  const marker = historyMarker(path);
  const runItem = item => {   // a chip's menu: Browser actions by event, the marker here
    const run = item.run || {};
    setMenu(null);
    if (run.type === 'marker') rollTo(path, run.name);
    else if (run.type === 'replay') replay?.dispatch({ type: 'goto', index: run.index });
    else if (run.type === 'module') window.dispatchEvent(new CustomEvent('mt-module-act', { detail: run }));
  };
  const replayIndex = name => (replay?.features || []).findIndex(row => row.name === name) + 1;   // 0: not a replay step
  const chipState = module => {
    if (!replay?.active) return replay?.rolledTo && replayIndex(module.name) > replay.rolledTo.index ? ' rolled-back' : '';
    const at = replayIndex(module.name);
    return at === replay.index ? ' replaying' : at > replay.index ? ' rolled-back' : '';
  };
  const features = replay?.features || [], count = features.length;
  const barAt = replay?.active ? replay.index : replay?.rolledTo ? replay.rolledTo.index : count;   // the bar: replaying, rolled back, or at the end
  const shownAt = barAt;
  barAtRef.current = barAt;
  const afterChip = byFeature ? barAfterChip(modules, features, barAt) : -1;
  const dropChip = byFeature && drag && drag.at !== barAt ? barAfterChip(modules, features, drag.at) : -1;   // where a drag would put the bar
  const pairs = sketchPairs(modules, source);   // a sketch and the feature built from it read as one pair
  const statuses = byFeature ? moduleBuildStatus({ modules: modules.map(row => ({ name: row.name, suppressed: row.suppressed })), evaluation, sourcePath: path, source }) : new Map();
  const defined = sketchStatesOf(evaluation?.wireframe);   // (-) under-defined, (+) over-defined sketches, as the Browser tree marks them
  const moveBar = at => { if (!byFeature) return; if (replay.active) replay.dispatch('stop'); rollTo(path, markerFor(features, Math.min(Math.max(at, 1), count))); };
  // A drag keeps the bar where it is and lights up the chip it would land after; on release the marker moves (the bar with it).
  // The listeners are on the window: the bar is re-placed in the list when the marker moves, which would drop a captured pointer.
  const startDrag = event => {
    if (!byFeature || event.button !== 0) return;
    event.preventDefault();
    const rects = () => [...stripRef.current.querySelectorAll('[data-chip]')].map(el => { const r = el.getBoundingClientRect(); return { name: el.dataset.chip, left: r.left, width: r.width }; });
    const move = moving => setDrag({ at: featureAtPointer(rects(), features, moving.clientX) });
    const up = ending => {
      window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); window.removeEventListener('pointercancel', cancel);
      const at = featureAtPointer(rects(), features, ending.clientX); setDrag(null); if (at !== barAt) moveBar(at);
    };
    const cancel = () => { window.removeEventListener('pointermove', move); window.removeEventListener('pointerup', up); window.removeEventListener('pointercancel', cancel); setDrag(null); };
    window.addEventListener('pointermove', move); window.addEventListener('pointerup', up); window.addEventListener('pointercancel', cancel);
    setDrag({ at: barAt });
  };
  const barKeys = event => {
    const to = { ArrowLeft: barAt - 1, ArrowRight: barAt + 1, Home: 1, End: count }[event.key];
    if (to === undefined) return;
    event.preventDefault(); moveBar(to);
  };
  useEffect(() => { reveal(barRef.current, { block: 'nearest', inline: 'nearest' }); }, [shownAt, count]);
  const bar = byFeature && <span ref={barRef} key="@bar" className={`history-bar${drag ? ' dragging' : ''}${replay.active ? ' replaying' : ''}`} role="slider" tabIndex={0}
    aria-label={t('History bar')} aria-valuemin={1} aria-valuemax={count} aria-valuenow={drag ? drag.at : barAt}
    aria-valuetext={shownAt >= count ? 'Whole model' : `After ${features[shownAt - 1]?.name}: later features are not built`}
    title={shownAt >= count ? t('Drag back to roll the model back to a feature (new features then go in there). Arrow keys move it.') : t('Rolled back after {name}. Drag to the end (or End) to build everything.', { name: features[shownAt - 1]?.name })}
    onPointerDown={startDrag} onKeyDown={barKeys} />;
  const chips = modules.length ? <div className={`history-chips${byFeature ? ' with-bar' : ''}`} ref={stripRef} role="list" aria-label={t('Features')}
    onWheel={event => { if (event.deltaY && stripRef.current) stripRef.current.scrollLeft += event.deltaY; }}>{modules.map((module, index) => { const dropHere = index === dropChip, joined = pairs.has(module.name) && index !== afterChip, joinedAfter = index > 0 && pairs.get(modules[index - 1].name) === module.name && index - 1 !== afterChip, status = statuses.get(module.name), mark = DEFINED_MARKS[defined.get(module.name)], Icon = ICONS[iconFor(module.class)] || Box; return <React.Fragment key={module.name}>
    <button type="button" role="listitem" data-chip={module.name} className={`history-chip${joined ? ' pair-sketch' : ''}${joinedAfter ? ' pair-feature' : ''}${dropHere ? ' drop-after' : ''}${module.suppressed ? ' suppressed' : ''}${madeBy?.module === module.name ? ' made-by' : ''}${chipState(module)}${status ? ` status-${status.state}${status.slow ? ' slow' : ''}` : ''}`} aria-current={replay?.active && replayIndex(module.name) === replay.index ? 'step' : undefined}
      title={`${module.name} (${String(module.class || '').split('.').pop()})${module.suppressed ? ' · suppressed' : ''}${status && status.state !== 'built' ? ` · ${status.title}` : status?.slow ? ` · ${status.title}` : ''}${mark ? ` · ${mark[1]}` : ''}. Click to find it, double-click to edit, right-click for its commands.`}
      onDoubleClick={() => window.dispatchEvent(new CustomEvent('mt-module-act', { detail: { action: 'edit', name: module.name } }))}
      onClick={() => { window.dispatchEvent(new CustomEvent('mt-module-act', { detail: { action: 'find', name: module.name } })); window.dispatchEvent(new CustomEvent('mt-select-feature', { detail: { name: module.name } })); }}
      onMouseEnter={() => window.dispatchEvent(new CustomEvent('mt-tree-hover', { detail: { modules: [module.name] } }))}
      onMouseLeave={() => window.dispatchEvent(new CustomEvent('mt-tree-hover', { detail: { modules: [] } }))}
      onContextMenu={event => { event.preventDefault(); setMenu({ x: event.clientX, y: event.clientY, module }); }}><Icon size={13} aria-hidden="true" />{mark && <span className={`history-defined ${defined.get(module.name)}`}>{mark[0]}</span>}<span>{module.name}</span></button>
    {byFeature ? index === afterChip && bar : marker === module.name && <span className="history-marker" title={t('New features go in here')} aria-label={t('History marker')} />}</React.Fragment>; })}</div> : null;
  const chipItems = module => {
    const items = historyMenu(module, { marker, canPaste: Boolean(moduleClipboard.value) }), at = replayIndex(module.name);
    return at ? [{ id: 'replay-here', label: 'Show the Model at This Feature', icon: 'History', run: { type: 'replay', index: at } }, { rule: true }, ...items] : items;
  };
  const chipMenu = menu && <><div className="scene-context-shield" onPointerDown={() => setMenu(null)} onContextMenu={event => { event.preventDefault(); setMenu(null); }} />
    <div ref={fitMenu} className="scene-context-menu" role="menu" aria-label={t('{name} actions', { name: menu.module.name })} style={{ left: Math.max(4, Math.min(menu.x, window.innerWidth - 230)), top: Math.max(4, Math.min(menu.y - 330, window.innerHeight - 340)) }}>
      <SceneMenu items={chipItems(menu.module)} onRun={runItem} /></div></>;
  if (byFeature) {
    const { active, index, feature } = replay;
    const step = delta => { if (active) replay.dispatch(delta < 0 ? 'prev' : 'next'); else moveBar(barAt + delta); };
    return <div className={`history-timeline history-strip${active ? ' replaying' : ''}`} role="group" aria-label={t('Model history')}>
      <div className="history-controls">
        <button type="button" className="icon-button" title={active ? t('Previous feature') : t('Roll back one feature')} aria-label={t('Previous feature')} disabled={(active ? index : barAt) <= 1} onClick={() => step(-1)}><StepBack size={15} /></button>
        <button type="button" className="icon-button history-play" title={`${replay.playing ? 'Pause' : 'Play the build feature by feature'} (right-click: speed)`} aria-label={replay.playing ? t('Pause') : t('Play the build')}
          onClick={() => replay.dispatch({ type: 'toggle', end: barAt })} onContextMenu={event => { event.preventDefault(); setSpeedMenu({ x: event.clientX, y: event.clientY }); }}>{replay.playing ? <Pause size={15} /> : <Play size={15} />}</button>
        <button type="button" className="icon-button" title={active ? t('Next feature') : t('Roll forward one feature')} aria-label={t('Next feature')} disabled={!active && barAt >= count} onClick={() => step(1)}><StepForward size={15} /></button>
      </div>
      {chips}{chipMenu}
      {(active || replay.rolledTo || replay.error) && <div className="history-readout" role="status">
        {replay.error ? <span className="history-error">{replay.error}</span>
          : active ? <><strong>{t('{index} of {count}', { index: index, count: count })}</strong><span>{feature?.name}{replay.ready ? '' : ' · building…'}</span></>
          : <><strong>{t('Rolled back')}</strong><span>{t('{index} of {count}', { index: replay.rolledTo.index, count: count })}</span></>}
      </div>}
      {!active && replay.rolledTo && <button type="button" className="button history-roll-end" title={t('Build every feature again (the bar goes to the end)')} onClick={() => rollTo(path, null)}>{t('Roll to end')}</button>}
      {speedMenu && <><div className="scene-context-shield" onPointerDown={() => setSpeedMenu(null)} onContextMenu={event => { event.preventDefault(); setSpeedMenu(null); }} />
        <div className="scene-context-menu" role="menu" aria-label={t('Replay speed')} style={{ left: Math.min(speedMenu.x, window.innerWidth - 230), top: Math.max(4, speedMenu.y - 130) }}>
          {REPLAY_SPEEDS.map(([id, label]) => <button key={id} type="button" role="menuitemradio" aria-checked={replay.speed === id} onClick={() => { replay.setSpeed(id); setSpeedMenu(null); }}>{replay.speed === id ? '● ' : '○ '}{label} replay</button>)}
        </div></>}
    </div>;
  }
  if (total < 2) return chips ? <div className="history-timeline history-only-chips">{chips}{chipMenu}</div> : null;
  const go = next => onChange(Math.min(total, Math.max(0, next)));
  const togglePlay = () => {
    if (playing) { setPlaying(false); return; }
    if (position >= total) go(0);
    setPlaying(true);
  };
  const current = position > 0 ? steps[position - 1] : null;
  return <div className="history-timeline" role="group" aria-label={t('Model history')}>
    {chips}{chipMenu}
    <div className="history-controls">
      <button type="button" className="icon-button" title={t('First step')} aria-label={t('First step')} disabled={position === 0} onClick={() => { setPlaying(false); go(0); }}><SkipBack size={15} /></button>
      <button type="button" className="icon-button" title={t('Previous step')} aria-label={t('Previous step')} disabled={position === 0} onClick={() => { setPlaying(false); go(position - 1); }}><StepBack size={15} /></button>
      <button type="button" className="icon-button history-play" title={playing ? t('Pause') : t('Play the build')} aria-label={playing ? t('Pause') : t('Play the build')} onClick={togglePlay}>{playing ? <Pause size={15} /> : <Play size={15} />}</button>
      <button type="button" className="icon-button" title={t('Next step')} aria-label={t('Next step')} disabled={position >= total} onClick={() => { setPlaying(false); go(position + 1); }}><StepForward size={15} /></button>
      <button type="button" className="icon-button" title={t('Show the whole model')} aria-label={t('Show the whole model')} disabled={position >= total} onClick={() => { setPlaying(false); go(total); }}><SkipForward size={15} /></button>
    </div>
    <input type="range" className="history-slider" aria-label={t('Build step')} min={0} max={total} step={1} value={position}
      onChange={event => { setPlaying(false); go(Number(event.target.value)); }} />
    <div className="history-readout" role="status">
      <strong>{position >= total ? t('Complete model') : t('Step {position} of {total}', { position: position, total: total })}</strong>
      <span>{current ? `${current.label} · ${current.count} item${current.count === 1 ? '' : 's'}` : t('Nothing built yet')}</span>
    </div>
  </div>;
}
