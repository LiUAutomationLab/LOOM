import React, { useEffect, useMemo, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, CheckCircle2, ChevronRight, Clock, GitBranch, GraduationCap, Lightbulb, RotateCcw, X } from 'lucide-react';
import { api } from '../model.js';
import { nextTutorial, readProgress, shelves, suggestTutorial, tutorialEyebrow, resetTutorial, saveProgress, toggleStep, tutorialProgress } from './learnModel.js';
import { CHECKPOINTS, OVERVIEW, SERIES, TUTORIALS } from './tutorials.js';
import GitPage from './GitPage.jsx';
import './learn.css';
import { t } from '../i18n/index.js';
import { reveal } from '../reveal.js';

// The Learn panel: the tutorials next to the model they are about. It stays open while you work in any view, and it
// works before a model is open. A tutorial page is plain HTML (learn/content); this file adds what a handout cannot do:
// steps you tick off, code you copy with one click, buttons that open a model or a view, and checkpoints that load themselves.
//   <button data-act="open" data-path="User Library/…mt">      open a model
//   <button data-act="view" data-view="three|recipe|source|knowledge|split">   switch the view
//   <button data-act="checkpoint" data-id="t1">                 load that tutorial's finished files
//   <button data-act="all-modules">                              open the All modules drawer beside Search
//   <button data-act="new-project"> / <button data-act="new-file"> / <button data-act="tutorial" data-id="t2"> / <button data-act="git">

const VIEW_NAMES = { three: '3D', recipe: 'Nodes', source: 'Code', knowledge: 'Graph', split: 'Split' };

export default function LearnPanel({ page, step, openPath = '', onPage, onClose, onOpen, onView, onNewProject, onNewFile, libraryPaths = [], notify, problems }) {
  const [progress, setProgress] = useState(() => readProgress(globalThis.localStorage));
  const change = next => { setProgress(next); saveProgress(globalThis.localStorage, next); };
  const tutorial = TUTORIALS.find(item => item.id === page && !item.soon);
  const body = useRef(null);
  useEffect(() => { if (body.current) body.current.scrollTop = 0; }, [page]);
  useEffect(() => {   // opened at a step (from the helper): scroll to it and flash it, so the reader sees which part answers the question
    if (!step || !body.current) return undefined;
    const timer = window.setTimeout(() => {
      const target = body.current?.querySelector(`ol.steps > li[id="${step.id}"]`);
      if (!target) return;
      body.current.scrollTop = target.getBoundingClientRect().top - body.current.getBoundingClientRect().top + body.current.scrollTop - 8;
      target.classList.add('learn-flash'); window.setTimeout(() => target.classList.remove('learn-flash'), 2400);
    }, 80);
    return () => window.clearTimeout(timer);
  }, [step?.n, page]);
  useEffect(() => { if (tutorial && progress.last !== tutorial.id) change({ ...progress, last: tutorial.id }); }, [tutorial?.id]);

  const loadCheckpoint = async id => {
    const checkpoint = CHECKPOINTS[id];
    if (!checkpoint) return;
    const { projects, entries } = await api('/api/library');
    const present = new Set((entries || []).map(row => row.source_path));
    if (!(projects || []).includes(checkpoint.project)) await api('/api/library/projects', { method: 'POST', body: JSON.stringify({ name: checkpoint.project }) });
    for (const file of checkpoint.files) {   // in the order given: a class before the classes that use it
      const path = `User Library/${checkpoint.project}/${file.name}`;
      const existing = present.has(path) ? await api('/api/library/source?path=' + encodeURIComponent(path)) : null;
      if (existing) { if (existing.source !== file.source) await api('/api/library/save', { method: 'POST', body: JSON.stringify({ source_path: path, source: file.source, content_hash: existing.content_hash }) }); }
      else await api('/api/library/create', { method: 'POST', body: JSON.stringify({ source_path: path, source: file.source }) });
    }
    window.dispatchEvent(new CustomEvent('mt-library-changed', { detail: { created_project: checkpoint.project } }));
    const main = `User Library/${checkpoint.project}/${checkpoint.open || checkpoint.files[0].name}`;
    onOpen(main, 'three');
    window.setTimeout(() => window.dispatchEvent(new CustomEvent('mt-file-action', { detail: { action: 'reload' } })), 400);   // an already open tab shows the files just written
    notify(`Loaded the checkpoint into User Library/${checkpoint.project}. Files you had changed are backed up in output/backups.`);
  };

  const act = async button => {
    const { act: kind, path, view, id } = button.dataset;
    try {
      if (kind === 'open') { if (libraryPaths.includes(path)) onOpen(path, view || 'three'); else problems([`${path} is not in the Model Library.`]); }
      else if (kind === 'view') onView(view);
      else if (kind === 'all-modules') window.dispatchEvent(new Event('mt-open-all-modules'));
      else if (kind === 'new-project') onNewProject();
      else if (kind === 'new-file') onNewFile();
      else if (kind === 'tutorial') onPage(id);
      else if (kind === 'git') onPage('git');
      else if (kind === 'checkpoint') {
        if (button.dataset.armed !== 'yes') { button.dataset.armed = 'yes'; button.dataset.label = button.textContent; button.textContent = 'Replace my files with the checkpoint?'; window.setTimeout(() => { if (button.isConnected && button.dataset.armed === 'yes') { button.dataset.armed = ''; button.textContent = button.dataset.label; } }, 5000); return; }
        button.dataset.armed = ''; button.disabled = true; button.textContent = 'Loading…';
        try { await loadCheckpoint(id); } finally { button.disabled = false; button.textContent = button.dataset.label; }
      }
    } catch (failure) { problems(failure.problems || [failure.message]); }
  };

  return <aside className="learn-panel" aria-label={t('Learn')}>
    <header className="learn-head">
      <GraduationCap size={16} />
      <strong>{t('Learn')}</strong>
      <nav className="learn-tabs" aria-label={t('Learn pages')}>
        <button type="button" className={page !== 'git' ? 'active' : ''} aria-pressed={page !== 'git'} onClick={() => onPage(page === 'git' ? (progress.last || 'home') : 'home')}>{t('Tutorials')}</button>
        <button type="button" className={page === 'git' ? 'active' : ''} aria-pressed={page === 'git'} onClick={() => onPage('git')}><GitBranch size={13} />{t('GitHub')}</button>
      </nav>
      <button type="button" className="icon-button" title={t('Close Learn')} aria-label={t('Close Learn')} onClick={onClose}><X size={15} /></button>
    </header>
    <div className="learn-body" ref={body}>
      {page === 'git' ? <GitPage progress={progress} onProgress={change} notify={notify} />
        : tutorial ? <Reader key={tutorial.id} tutorial={tutorial} progress={progress} onProgress={change} onPage={onPage} onAct={act} />
        : <Home progress={progress} onPage={onPage} onAct={act} openPath={openPath} />}
    </div>
  </aside>;
}

function Home({ progress, onPage, onAct, openPath }) {
  const next = nextTutorial(progress, TUTORIALS);
  const anyDone = TUTORIALS.some(item => tutorialProgress(progress, item.id, item.steps).started);
  const [source, setSource] = useState('');
  useEffect(() => {   // the open model's MT text, to offer the workshop that teaches what it uses
    let alive = true;
    setSource('');
    if (openPath) api('/api/library/source?path=' + encodeURIComponent(openPath)).then(reply => { if (alive) setSource(reply?.source || ''); }).catch(() => {});
    return () => { alive = false; };
  }, [openPath]);
  const suggested = suggestTutorial(source, TUTORIALS, progress);
  const row = item => {
    const state = tutorialProgress(progress, item.id, item.steps);
    return <li key={item.id}><button type="button" disabled={item.soon} className={state.complete ? 'complete' : ''} onClick={() => onPage(item.id)}>
      <span className="learn-list-mark">{state.complete ? <CheckCircle2 size={18} /> : <span>{item.number}</span>}</span>
      <span className="learn-list-text"><b>{item.title}{item.topic && <span className="learn-topic">{item.topic}</span>}</b><small>{item.summary}</small>
        <small className="learn-list-meta"><Clock size={11} />{item.time}{item.soon ? ' · coming soon' : state.total ? ` · ${state.done} of ${state.total} steps` : ''}</small>
        {!item.soon && state.total > 0 && <span className="learn-bar" aria-hidden="true"><i style={{ width: `${100 * state.done / state.total}%` }} /></span>}</span>
      {!item.soon && <ChevronRight size={15} className="learn-list-go" />}</button></li>;
  };
  return <div className="learn-home">
    <p className="learn-eyebrow">{SERIES.eyebrow}</p>
    <h2>{SERIES.title}</h2>
    <p className="learn-lede">{SERIES.lede}</p>
    {suggested && <button type="button" className="learn-suggest" onClick={() => onPage(suggested.id)}><Lightbulb size={15} /><span><small>{t('For the model you have open')}</small><b>{suggested.number} {suggested.title}</b></span><ArrowRight size={14} /></button>}
    {next && next.id !== suggested?.id && <button type="button" className="button primary learn-continue" onClick={() => onPage(next.id)}>{anyDone ? t('Continue') : t('Start')}: {next.number} {next.title}<ArrowRight size={15} /></button>}
    {shelves(TUTORIALS).map(shelf => <section key={shelf.id} className="learn-shelf" aria-label={shelf.title}>
      <h3>{shelf.title}</h3><p className="learn-shelf-note">{shelf.note}</p>
      <ol className="learn-list">{shelf.items.map(row)}</ol>
    </section>)}
    <Page html={OVERVIEW} onAct={onAct} />
  </div>;
}

function Reader({ tutorial, progress, onProgress, onPage, onAct }) {
  const state = tutorialProgress(progress, tutorial.id, tutorial.steps);
  const index = TUTORIALS.indexOf(tutorial), before = TUTORIALS[index - 1], after = TUTORIALS[index + 1];
  return <article className="learn-reader">
    <div className="learn-reader-bar">
      <button type="button" className="learn-back" onClick={() => onPage('home')}><ArrowLeft size={14} />{t('All tutorials')}</button>
      <span className="learn-count" title={t('Steps ticked off')}>{state.done} / {state.total}</span>
      <span className="learn-bar" role="progressbar" aria-valuemin={0} aria-valuemax={state.total} aria-valuenow={state.done} aria-label={t('Steps done')}><i style={{ width: `${state.total ? 100 * state.done / state.total : 0}%` }} /></span>
      {state.started && <button type="button" className="learn-reset" title={t('Untick every step of this tutorial')} aria-label={t('Untick every step')} onClick={() => onProgress(resetTutorial(progress, tutorial.id))}><RotateCcw size={13} /></button>}
    </div>
    <p className="learn-eyebrow">{tutorialEyebrow(tutorial, TUTORIALS)}</p>
    <h2>{tutorial.title}</h2>
    <Page html={tutorial.html} done={progress.done[tutorial.id] || []} onStep={step => onProgress(toggleStep(progress, tutorial.id, step))} onAct={onAct} />
    <footer className="learn-reader-foot">
      {before && !before.soon ? <button type="button" className="button" onClick={() => onPage(before.id)}><ArrowLeft size={14} />{before.number} {before.title}</button> : <span />}
      {after && !after.soon ? <button type="button" className={`button ${state.complete ? 'primary' : ''}`} onClick={() => onPage(after.id)}>{after.number} {after.title}<ArrowRight size={14} /></button>
        : after ? <span className="learn-soon">{t('Next: {number} {title} (coming soon)', { number: after.number, title: after.title })}</span> : <span />}
    </footer>
  </article>;
}

// One tutorial page. The HTML is written once; ticks, copy buttons and figure numbers are then applied to the DOM, so
// ticking a step does not close the boxes you opened or move the page.
function Page({ html, done, onStep, onAct }) {
  const host = useRef(null);
  const markup = useMemo(() => ({ __html: html }), [html]);
  useEffect(() => {
    const root = host.current;
    root.querySelectorAll('pre').forEach(block => {
      if (block.querySelector('.learn-copy')) return;
      const button = document.createElement('button');
      button.type = 'button'; button.className = 'learn-copy'; button.textContent = 'Copy'; button.title = 'Copy this to the clipboard';
      block.append(button);
    });
    root.querySelectorAll('ol.steps > li[id]').forEach((item, index) => {
      if (item.querySelector(':scope > .learn-tick')) return;
      const tick = document.createElement('button');
      tick.type = 'button'; tick.className = 'learn-tick'; tick.dataset.step = item.id;
      tick.innerHTML = `<span>${index + 1}</span>`;
      item.prepend(tick);
      if (onStep) { const end = document.createElement('button'); end.type = 'button'; end.className = 'learn-done'; end.dataset.step = item.id; item.querySelector(':scope > div')?.append(end); }
    });
    root.querySelectorAll('button[data-act="view"]').forEach(button => { if (!button.title) button.title = `Switch to the ${VIEW_NAMES[button.dataset.view] || button.dataset.view} view`; });
    root.querySelectorAll('button[data-act="all-modules"]').forEach(button => { if (!button.title) button.title = 'Open the All modules drawer'; });
  }, [html]);
  useEffect(() => {
    host.current.querySelectorAll('ol.steps > li[id]').forEach(item => {
      const ticked = Boolean(done?.includes(item.id));
      item.classList.toggle('done', ticked);
      const tick = item.querySelector(':scope > .learn-tick'), end = item.querySelector('.learn-done');
      if (tick) { tick.setAttribute('aria-pressed', String(ticked)); tick.title = ticked ? 'Done. Click to untick' : 'Tick this step off'; tick.setAttribute('aria-label', `Step ${tick.textContent.trim()}: ${ticked ? 'done' : 'not done'}`); }
      if (end) end.textContent = ticked ? '✓ Step done' : 'Mark step done';
    });
  }, [html, done]);
  const click = event => {
    const target = event.target.closest('button, a');
    if (!target || !host.current.contains(target)) return;
    if (target.classList.contains('learn-copy')) {
      const code = target.parentElement.querySelector('code')?.textContent ?? '';
      navigator.clipboard.writeText(code).then(() => { target.textContent = 'Copied'; window.setTimeout(() => { target.textContent = 'Copy'; }, 1400); }).catch(() => { target.textContent = 'Select and copy by hand'; });
    } else if (target.dataset.step && onStep) onStep(target.dataset.step);
    else if (target.dataset.act) onAct(target);
    else if (target.tagName === 'A' && target.getAttribute('href')?.startsWith('#')) { event.preventDefault(); reveal(host.current.querySelector(target.getAttribute('href')), { block: 'start' }); }
  };
  return <div className="learn-doc" ref={host} onClick={click} dangerouslySetInnerHTML={markup} />;
}
