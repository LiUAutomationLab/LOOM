import React, { useMemo, useState } from 'react';
import HomeHero from './HomeHero.jsx';
import FeaturedStrip from './FeaturedStrip.jsx';
import Walkthrough from './Walkthrough.jsx';
import { FileCode2, FileInput, FilePlus2, FolderPlus, Info, X } from 'lucide-react';
import { clearDraft, forgetRecent, listDrafts, readRecent } from './workspaceMemory.js';
import { RECENT_SHOWN, projectOf, workRows } from './startWork.js';

// Friendly names for supplied examples when they appear in Recent.
export const SAMPLES = [
  ['User Library/Table/SimpleTable.mt', 'Table', 'The smallest parametric solid: a top and four legs.'],
  ['User Library/B2SimpleTruss/B2SimpleTruss.mt', 'B2 Simple truss', 'Line division, alternating joints, beams. Start here.'],
  ['User Library/B3SlopedRoof/B3SlopedRoof.mt', 'B3 Sloped roof', 'Repeated trusses with parameter variation.'],
  ['User Library/B4DiagonalPanels/B4DiagonalPanels.mt', 'B4 Diagonal panels', 'Grid topology and native planar faces.'],
  ['User Library/B5WovenCurves/B5WovenCurves.mt', 'B5 Woven curves', 'Surface sampling, normals and woven curves.'],
  ['User Library/GrasshopperBenchmarks/B1VariableThicknessPipe.mt', 'B1 Variable pipe', 'Circular stations and a native ruled loft.'],
  ['User Library/KernelShowcase/KernelShowcase.mt', 'Kernel showcase', 'Every native operation: booleans, fillets, sweeps, revolves.'],
  ['User Library/Bicycle/Bicycle.mt', 'Bicycle', 'A parametric road bike of about 930 solids.'],
  ['User Library/IPhone18Pro/IPhone18Pro.mt', 'iPhone 18 Pro', 'A phone built up from its enclosure to its fasteners.'],
  ['User Library/CadTools/ShellTrayDemo.mt', 'Shell tray', 'A block shelled open at the top, with filleted corners and a drilled hole.'],
  ['User Library/CadTools/SheetMetalBracketDemo.mt', 'Sheet-metal bracket', 'Base leg, true bend and upright flange, with a mounting hole.'],
  ['User Library/CadTools/WeldedFrameDemo.mt', 'Welded frame', 'Hollow rectangular tubes fused into one frame body.'],
];

// Pinned on the start screen for every visitor (Recent is per browser): the models that show the Studio at its best.
export const FEATURED = [
  // [path, title, tag, one line, accent colour, facts shown on hover (counted from the MT file)]
  ['User Library/Robotics/UR10e.mt', 'UR10e', 'Robotics', 'Pose and simulate a six-joint arm.', '#4f8cff', '15 parameters · 484 lines of MT'],
  ['User Library/IPhone18Pro/IPhone18Pro.mt', 'iPhone 18 Pro', 'Product', 'Enclosure to fasteners, four finishes.', '#d0566c', '3 parameters · 1,005 lines of MT'],
  ['User Library/Bicycle/Bicycle.mt', 'Bicycle', 'Assembly', 'About 930 parametric solids.', '#e0a43a', '18 parameters · 233 lines of MT'],
  ['User Library/CokeBottle/CokeBottle.mt', 'Coke bottle', 'Assembly', 'Four revolved parts from a few numbers.', '#3fb58a', '5 parameters · 5 linked MT files'],
  ['User Library/DielessFolding/DielessFolding.mt', 'Dieless folding', 'Forming', 'A flat sheet folded step by step.', '#9b7bff', '5 parameters · 124 lines of MT'],
  ['User Library/GamingSet/GamingSetup.mt', 'Gaming setup', 'Furniture', 'Desk, chair and cabinet as one setup.', '#ff6b4a', '9 parameters · 3 linked MT files'],
  ['User Library/KernelShowcase/KernelShowcase.mt', 'Kernel showcase', 'Kernel', 'Booleans, fillets, sweeps, revolves.', '#38bdf8', '41 operations · 141 lines of MT'],
  ['User Library/B5WovenCurves/B5WovenCurves.mt', 'Woven curves', 'Generative', 'Curves woven over a sampled surface.', '#f472b6', '9 parameters · 49 lines of MT'],
  ['User Library/B3SlopedRoof/B3SlopedRoof.mt', 'Sloped roof', 'Architecture', 'Repeated trusses with varying pitch.', '#a3e635', '7 parameters · 45 lines of MT'],
  ['User Library/CadTools/SheetMetalBracketDemo.mt', 'Sheet-metal bracket', 'Sheet metal', 'A true bend with a flange and hole.', '#94a3b8', '6 parameters · 26 lines of MT'],
  ['User Library/CadTools/WeldedFrameDemo.mt', 'Welded frame', 'Structure', 'Hollow tubes fused into one frame.', '#fbbf24', '6 parameters · 58 lines of MT'],
  ['User Library/B4DiagonalPanels/B4DiagonalPanels.mt', 'Diagonal panels', 'Facade', 'Grid topology and planar faces.', '#2dd4bf', '5 parameters · 37 lines of MT'],
];

const nameOf = path => path.split('/').pop().replace(/\.mt$/, '');
const ago = time => {
  const minutes = Math.max(0, Math.round((Date.now() - time) / 60000));
  return minutes < 1 ? 'just now' : minutes < 60 ? `${minutes} min ago` : minutes < 1440 ? `${Math.round(minutes / 60)} h ago` : `${Math.round(minutes / 1440)} d ago`;
};

// The thumbnails shipped with the app (ui/public/thumbs), named after the model file; a model's own cached picture is the fallback.
export const thumbName = path => path.split('/').pop().replace(/\.mt$/, '').replace(/[^A-Za-z0-9_-]/g, '');

// The name a model is shown by: its sample or featured title where it has one, else its file name.
const TITLES = Object.fromEntries([...FEATURED, ...SAMPLES].map(([path, title]) => [path, title]));
const titleOf = path => TITLES[path] || nameOf(path);

// Recent and unsaved work in one list: models with unsaved edits in this browser first (with Restore and Discard), then the
// models opened most recently. One quiet line each, in two columns, so the page's pictures stay with Featured.
function WorkList({ recent, drafts, onOpen, onRestore, onChanged }) {
  const [all, setAll] = useState(false), [asking, setAsking] = useState('');
  const rows = useMemo(() => workRows(recent, drafts), [recent, drafts]);
  if (!rows.length) return <p className="start-note">Models you open appear here.</p>;
  return <>
    <ul className="start-work" aria-label="Recent models">{(all ? rows : rows.slice(0, RECENT_SHOWN)).map(row => {
      const title = titleOf(row.path), project = projectOf(row.path);
      return <li key={row.path} className={row.draft ? 'unsaved' : ''}>
        <FileCode2 size={14} aria-hidden="true" />
        <button type="button" className="start-work-open" onClick={() => onOpen(row.path)}
          title={`${row.path}\n${row.draft ? `Edited ${ago(row.at)}, not saved: ${row.draft.characters.toLocaleString()} characters kept in this browser` : `Opened ${ago(row.at)}`}`}>
          <strong>{title}</strong>{project && <span className="start-work-project">{project}</span>}
          {row.draft && <span className="start-work-badge">unsaved edits</span>}
        </button>
        {row.draft ? (asking === row.path
          ? <span className="start-work-actions" role="group" aria-label={`Discard the unsaved edits to ${title}?`}><span>Discard edits?</span>
            <button type="button" className="danger" onClick={() => { clearDraft(row.path); setAsking(''); onChanged(); }}>Yes</button>
            <button type="button" onClick={() => setAsking('')}>No</button></span>
          : <span className="start-work-actions">
            <button type="button" className="go" title="Open the model with these edits" onClick={() => onRestore(row.path)}>Restore</button>
            <button type="button" aria-label={`Discard unsaved edits to ${title}`} onClick={() => setAsking(row.path)}>Discard</button></span>)
          : <><span className="start-work-time">{ago(row.at)}</span>
            <button type="button" className="start-work-forget" title="Remove from recent" aria-label={`Remove ${title} from recent`} onClick={() => { forgetRecent(row.path); onChanged(); }}><X size={13} /></button></>}
      </li>;
    })}</ul>
    {rows.length > RECENT_SHOWN && <div className="start-work-foot"><button type="button" onClick={() => setAll(value => !value)}>{all ? 'Show fewer' : `Show all (${rows.length})`}</button></div>}
  </>;
}

export default function StartScreen({ walkthrough = null, onLearn, onOpen, onRestore, onNewFile, onNewProject, onImportStep, onAbout, onClose, library = [] }) {
  const [version, setVersion] = useState(0);
  const known = useMemo(() => new Set(library), [library]);
  const exists = path => !library.length || known.has(path);
  const recent = useMemo(() => readRecent().filter(row => exists(row.path)), [version, known]);
  const drafts = useMemo(() => listDrafts(), [version]);
  const featured = FEATURED.filter(([path]) => exists(path));
  return <main className="start-screen" aria-label="Start">
    {onAbout && <button type="button" className={`icon-button start-about ${onClose ? 'with-close' : ''}`} title="About MT Studio: what it is, who makes it, the research behind it" aria-label="About MT Studio" onClick={onAbout}><Info size={16} /></button>}
    {onClose && <button type="button" className="icon-button start-close" title="Back to the model (Esc)" aria-label="Back to the model" onClick={onClose}><X size={16} /></button>}
    <Walkthrough walk={walkthrough} onLearn={onLearn} />
    <HomeHero onNewFile={onNewFile} />
    <h2>New</h2>
    <div className="start-actions">
      <button type="button" className="start-action primary" onClick={onNewFile}><FilePlus2 size={22} /><span><strong>New MT file</strong><small>Start from a template in a project</small></span></button>
      <button type="button" className="start-action" onClick={onNewProject}><FolderPlus size={22} /><span><strong>New project</strong><small>A folder for your coursework</small></span></button>
      <button type="button" className="start-action" onClick={onImportStep}><FileInput size={22} /><span><strong>Import STEP</strong><small>A part or assembly from CATIA, SolidWorks, NX</small></span></button>
    </div>
    {featured.length > 0 && <><h2>Featured</h2><FeaturedStrip items={featured} onOpen={onOpen} /></>}
    <h2>Recent</h2>
    <WorkList recent={recent} drafts={drafts} onOpen={onOpen} onRestore={onRestore} onChanged={() => setVersion(v => v + 1)} />
  </main>;
}
