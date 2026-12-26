import React, { useMemo, useState } from 'react';
import HomeHero from './HomeHero.jsx';
import FeaturedStrip from './FeaturedStrip.jsx';
import Walkthrough from './Walkthrough.jsx';
import { FileCode2, FileInput, FilePlus2, FolderPlus, Info, X } from 'lucide-react';
import { clearDraft, forgetRecent, listDrafts, readRecent } from './workspaceMemory.js';
import { RECENT_SHOWN, projectOf, workRows } from './startWork.js';
import { shownName } from './blankFile.js';
import { t, useLanguage } from './i18n/index.js';

// Friendly names for supplied examples when they appear in Recent.
export const SAMPLES = [
  ['User Library/Table/TableAssembly.mt', 'Table', 'A top, four legs, a box and a cup. Start here.'],
  ['User Library/RoadBike/RoadBike.mt', 'Road bike', 'A road bike built from its real parts, placed by joints.'],
  ['User Library/Smartphone/Smartphone.mt', 'Smartphone', 'A phone built up from its enclosure to its fasteners.'],
  ['User Library/CADToolsExample/CADToolsExample.mt', 'Controller stand', 'A welded stand with a sheet-metal tray, a machined plate and a moulded housing: each kind of part tool once.'],
  ['User Library/CADToolsExample/Parts/Made/SheetMetalBracket.mt', 'Sheet-metal bracket', 'Base leg, true bend and upright flange, with two mounting holes.'],
  ['User Library/CADToolsExample/Parts/Made/WeldedStand.mt', 'Welded stand', 'Square tube, mitred corners, foot plates, gussets and welds.'],
];

// Pinned on the start screen for every visitor (Recent is per browser): the models that show the Studio at its best.
export const FEATURED = [
  // [path, title, tag, one line, accent colour, facts shown on hover (counted from the MT file)]
  ['User Library/Table/TableAssembly.mt', 'Table', 'First model', 'A top, four legs, a box and a cup. Start here.', '#a3e635', '6 parameters · 4 linked MT files'],
  ['User Library/Robotics/UR10e.mt', 'UR10e', 'Robotics', 'Jog, plan and program a six-joint arm.', '#4f8cff', '23 parameters · 394 lines of MT'],
  ['User Library/Smartphone/Smartphone.mt', 'Smartphone', 'Product', 'Enclosure to fasteners, four finishes.', '#d0566c', '3 parameters · 1,005 lines of MT'],
  ['User Library/RoadBike/RoadBike.mt', 'Road bike', 'Assembly', 'Real parts placed by joints.', '#e0a43a', '21 parameters · 821 lines of MT'],
  ['User Library/GamingSet/GamingSetup.mt', 'Gaming setup', 'Furniture', 'Desk, chair and cabinet as one setup.', '#ff6b4a', '9 parameters · 3 linked MT files'],
  ['User Library/CADToolsExample/CADToolsExample.mt', 'Controller stand', 'Part tools', 'Weldment, sheet metal, machining, moulding.', '#94a3b8', '3 parameters · 8 linked MT files'],
  ['User Library/CADToolsExample/Parts/Made/WeldedStand.mt', 'Welded stand', 'Structure', 'Square tube, foot plates, gussets, welds.', '#fbbf24', '6 parameters · 116 lines of MT'],
];

const nameOf = shownName;
const ago = time => {
  const minutes = Math.max(0, Math.round((Date.now() - time) / 60000));
  return minutes < 1 ? t('just now') : minutes < 60 ? t('{n} min ago', { n: minutes }) : minutes < 1440 ? t('{n} h ago', { n: Math.round(minutes / 60) }) : t('{n} d ago', { n: Math.round(minutes / 1440) });
};

// The thumbnails shipped with the app (ui/public/thumbs), named after the model file; a model's own cached picture is the fallback.
export const thumbName = path => path.split('/').pop().replace(/\.mt$/, '').replace(/[^A-Za-z0-9_-]/g, '');

// The name a model is shown by: its sample or featured title where it has one, else its file name.
const TITLES = Object.fromEntries([...FEATURED, ...SAMPLES].map(([path, title]) => [path, title]));
const titleOf = path => TITLES[path] || nameOf(path);

// Recent and unsaved work in one list: models with unsaved edits in this browser first (with Restore and Discard), then the
// models opened most recently. One quiet line each, in two columns, so the page's pictures stay with Featured.
function WorkList({ recent, drafts, onOpen, onRestore, onChanged }) {
  useLanguage();
  const [all, setAll] = useState(false), [asking, setAsking] = useState('');
  const rows = useMemo(() => workRows(recent, drafts), [recent, drafts]);
  if (!rows.length) return <p className="start-note">{t('Models you open appear here.')}</p>;
  return <>
    <ul className="start-work" aria-label={t('Recent models')}>{(all ? rows : rows.slice(0, RECENT_SHOWN)).map(row => {
      const title = titleOf(row.path), project = projectOf(row.path);
      return <li key={row.path} className={row.draft ? 'unsaved' : ''}>
        <FileCode2 size={14} aria-hidden="true" />
        <button type="button" className="start-work-open" onClick={() => onOpen(row.path)}
          title={`${row.path}\n${row.draft ? t('Edited {when}, not saved: {n} characters kept in this browser', { when: ago(row.at), n: row.draft.characters.toLocaleString() }) : t('Opened {when}', { when: ago(row.at) })}`}>
          <strong>{title}</strong>{project && <span className="start-work-project">{project}</span>}
          {row.draft && <span className="start-work-badge">{t('unsaved edits')}</span>}
        </button>
        {row.draft ? (asking === row.path
          ? <span className="start-work-actions" role="group" aria-label={t('Discard the unsaved edits to {title}?', { title })}><span>{t('Discard edits?')}</span>
            <button type="button" className="danger" onClick={() => { clearDraft(row.path); setAsking(''); onChanged(); }}>{t('Yes')}</button>
            <button type="button" onClick={() => setAsking('')}>{t('No')}</button></span>
          : <span className="start-work-actions">
            <button type="button" className="go" title={t('Open the model with these edits')} onClick={() => onRestore(row.path)}>{t('Restore')}</button>
            <button type="button" aria-label={t('Discard unsaved edits to {title}', { title })} onClick={() => setAsking(row.path)}>{t('Discard')}</button></span>)
          : <><span className="start-work-time">{ago(row.at)}</span>
            <button type="button" className="start-work-forget" title={t('Remove from recent')} aria-label={t('Remove {title} from recent', { title })} onClick={() => { forgetRecent(row.path); onChanged(); }}><X size={13} /></button></>}
      </li>;
    })}</ul>
    {rows.length > RECENT_SHOWN && <div className="start-work-foot"><button type="button" onClick={() => setAll(value => !value)}>{all ? t('Show fewer') : t('Show all ({n})', { n: rows.length })}</button></div>}
  </>;
}

export default function StartScreen({ walkthrough = null, onLearn, onOpen, onRestore, onNewFile, onNewProject, onImportStep, onAbout, onClose, library = [] }) {
  useLanguage();   // a switch of the interface language shows at once
  const [version, setVersion] = useState(0);
  const known = useMemo(() => new Set(library), [library]);
  const exists = path => !library.length || known.has(path);
  const recent = useMemo(() => readRecent().filter(row => exists(row.path)), [version, known]);
  const drafts = useMemo(() => listDrafts(), [version]);
  const featured = FEATURED.filter(([path]) => exists(path));
  return <main className="start-screen" aria-label={t('Start')}>
    {onAbout && <button type="button" className={`icon-button start-about ${onClose ? 'with-close' : ''}`} title={t('About LOOM: what it is, who makes it, the research behind it')} aria-label={t('About LOOM')} onClick={onAbout}><Info size={16} /></button>}
    {onClose && <button type="button" className="icon-button start-close" title={t('Back to the model (Esc)')} aria-label={t('Back to the model')} onClick={onClose}><X size={16} /></button>}
    <Walkthrough walk={walkthrough} onLearn={onLearn} />
    <HomeHero onNewFile={onNewFile} />
    <h2>{t('New')}</h2>
    <div className="start-actions">
      <button type="button" className="start-action primary" onClick={onNewFile}><FilePlus2 size={22} /><span><strong>{t('New MT file')}</strong><small>{t('A blank file: build, then say what it is')}</small></span></button>
      <button type="button" className="start-action" onClick={onNewProject}><FolderPlus size={22} /><span><strong>{t('New project')}</strong><small>{t('A folder for your coursework')}</small></span></button>
      <button type="button" className="start-action" onClick={onImportStep}><FileInput size={22} /><span><strong>{t('Import STEP')}</strong><small>{t('A part or assembly from CATIA, SolidWorks, NX')}</small></span></button>
    </div>
    {featured.length > 0 && <><h2>{t('Featured')}</h2><FeaturedStrip items={featured} onOpen={onOpen} /></>}
    <h2>{t('Recent')}</h2>
    <WorkList recent={recent} drafts={drafts} onOpen={onOpen} onRestore={onRestore} onChanged={() => setVersion(v => v + 1)} />
  </main>;
}
