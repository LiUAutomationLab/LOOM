import React, { useEffect, useState } from 'react';
import { X } from 'lucide-react';
import Logo from './Logo.jsx';
import { api } from './model.js';
import { DEVELOPED_AT, GROUP_RESEARCH, NEXT, PRODUCT_REALISATION, RESEARCH, whereIs } from './aboutContent.js';
import './aboutDialog.css';

// About MT Studio, the research behind it and how to contribute: one dialog, three tabs, reached from the Start screen, the File menu and the command palette.
// The text mirrors CONTRIBUTING.md in the repository; change both together.
const REPOSITORY = 'https://gitlab.liu.se/mehta77/cadagent';
const PEOPLE = ['Mehdi Tarkian', 'Oscar Ikechukwu', 'Aref Aghaee Hakkak', 'Hamideh Pourrasoul Ouzi'];
const BUILT_WITH = [
  ['Open CASCADE', 'through OCP (cadquery-ocp): the solid modelling kernel'],
  ['three.js', 'the 3D view'],
  ['React', 'the interface, with React Flow for the node modeller'],
  ['CodeMirror', 'the MT code editor'],
  ['Lucide', 'icons'],
  ['SolidCraft', 'ribbon colour tokens (MIT or Apache-2.0)'],
];

function About({ info, onResearch }) {
  const build = info ? [info.version && `Version ${info.version}`, info.commit && `build ${info.commit}${info.commit_date ? ` (${info.commit_date})` : ''}`].filter(Boolean).join(', ') : 'Reading the build…';
  return <div className="about-pane">
    <div className="about-hero"><Logo size={44} /><div><h3><b className="brand-mt">MT</b> Studio</h3><p>{build}</p></div></div>
    <p>A local modelling studio where the model is text. Every edit made in the 3D view, the node modeller, a sketch or a
      parameter panel is written back as MT source; the geometry is rebuilt from it by a native solid kernel.</p>
    <p>{DEVELOPED_AT} It is a teaching and research tool; <button type="button" className="about-link" onClick={onResearch}>see the research behind it</button>.</p>
    <dl className="about-facts">
      <dt>Kernel</dt><dd>{!info ? '…' : info.kernel ? `Open CASCADE (OCP ${info.kernel_version || 'installed'})` : 'Not installed: only points and lines evaluate. Run setup again.'}</dd>
      <dt>Python</dt><dd>{info?.python || '…'}</dd>
      {info?.branch && info.branch !== 'HEAD' && <><dt>Branch</dt><dd>{info.branch}</dd></>}
      <dt>People</dt><dd>{PEOPLE.join(', ')}</dd>
      <dt>Research group</dt><dd>{[...new Set(GROUP_RESEARCH.flatMap(item => item.people.split(/, | and /)))].join(', ')}: digital twins, computer vision, optimisation, agentic documentation and lighting. <button type="button" className="about-link" onClick={onResearch}>Read about their work</button>.</dd>
      <dt>Source</dt><dd><a href={REPOSITORY} target="_blank" rel="noreferrer">{REPOSITORY.replace('https://', '')}</a></dd>
      <dt>Licence</dt><dd>No licence has been published yet. Ask the maintainers before reusing the code outside the course.</dd>
    </dl>
    <h4>Built with</h4>
    <ul className="about-credits">{BUILT_WITH.map(([name, text]) => <li key={name}><b>{name}</b> {text}</li>)}</ul>
  </div>;
}

function Research({ onOpen }) {
  return <div className="about-pane">
    <h4>Product realisation</h4>
    {PRODUCT_REALISATION.map(text => <p key={text}>{text}</p>)}
    <h4>Research that shaped the app</h4>
    {RESEARCH.map(item => <section className="about-study" key={item.id} aria-label={item.title}>
      <h5>{item.title}</h5>
      <p className="about-source">{item.source}</p>
      <p>{item.study}</p>
      <p><b>In MT Studio.</b> {item.inApp}</p>
      <p className="about-where">{whereIs(item.tab) && <span>{whereIs(item.tab)}</span>}{item.model && <button type="button" className="about-link" onClick={() => onOpen(item.model)}>Open {item.model.split('/').pop().replace(/\.mt$/, '')}</button>}</p>
    </section>)}
    {GROUP_RESEARCH.map(item => <section className="about-study" key={item.id} aria-label={item.title}>
      <h5>{item.title}</h5>
      <p className="about-source"><b>{item.people}</b>{item.source && ` · ${item.source}`}</p>
      <p>{item.study}</p>
      {item.doi && <p className="about-where"><a className="about-link" href={`https://doi.org/${item.doi}`} target="_blank" rel="noreferrer">doi.org/{item.doi}</a></p>}
    </section>)}
    <p className="dialog-hint">{NEXT}</p>
  </div>;
}

function Contributing() {
  return <div className="about-pane">
    <p className="about-rule"><b>The .mt files are the model.</b> Anything you add must end up as MT source; geometry, meshes and
      indexes are derived and may be thrown away.</p>
    <h4>Workflow</h4>
    <ol>
      <li>Get access to the GitLab project, clone it and run <code>setup.ps1</code> once.</li>
      <li>Make a branch for one change. Do not commit to <code>main</code> directly.</li>
      <li>Keep the supplied examples working; experiment in your own User Library project.</li>
      <li>Run the checks below, then push the branch and open a merge request that says what you tested by hand.</li>
    </ol>
    <h4>Checks</h4>
    <pre>.\.venv\Scripts\python.exe -B -m unittest discover -s tests -t .{'\n'}cd ui; node --test; npm.cmd run build</pre>
    <p>Some UI tests depend on the machine: compare with a run on <code>main</code>. Open the models you touched and look at them.</p>
    <h4>Where things go</h4>
    <ul>
      <li><b>Reusable classes</b> in <code>model_library/Standard Library</code>, with a method signature and a summary.</li>
      <li><b>Example models</b> in their own <code>User Library</code> folder, listed in the README.</li>
      <li><b>Kernel operations</b> in <code>mtstudio/kernel/geometry_kernel.py</code>, with an MT class and a test.</li>
      <li><b>Ribbon commands</b> in <code>ui/src/commandMap.js</code>, with a tip.</li>
    </ul>
    <h4>Reporting a problem</h4>
    <p>Open an issue or tell your teacher: the build shown under About, the model, the steps, and the error from the terminal
      or browser console. A small MT file that shows it helps most. Never include credentials or API keys.</p>
    <p className="dialog-hint">The full guide is <code>CONTRIBUTING.md</code> in the repository.</p>
  </div>;
}

const TABS = [['about', 'About'], ['research', 'Research'], ['contributing', 'Contributing']];
const TITLES = { about: 'About MT Studio', research: 'Research behind MT Studio', contributing: 'Contributing' };

export default function AboutDialog({ tab: startTab = 'about', onClose, onOpenModel }) {
  const [tab, setTab] = useState(startTab), [info, setInfo] = useState(null);
  useEffect(() => { api('/api/about').then(setInfo).catch(() => setInfo({})); }, []);
  useEffect(() => { const key = event => { if (event.key === 'Escape') onClose(); }; window.addEventListener('keydown', key); return () => window.removeEventListener('keydown', key); }, [onClose]);
  return <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="modal about-dialog" role="dialog" aria-modal="true" aria-labelledby="about-title">
      <div className="modal-heading"><h2 id="about-title">{TITLES[tab]}</h2>
        <button type="button" className="icon-button" title="Close" aria-label="Close" onClick={onClose}><X size={16} /></button></div>
      <div className="dialog-tabs" role="tablist">{TABS.map(([id, label]) =>
        <button key={id} type="button" role="tab" aria-selected={tab === id} className={tab === id ? 'active' : ''} onClick={() => setTab(id)}>{label}</button>)}</div>
      <div className="modal-body">{tab === 'about' ? <About info={info} onResearch={() => setTab('research')} /> : tab === 'research' ? <Research onOpen={path => { onClose(); onOpenModel?.(path); }} /> : <Contributing />}</div>
    </div>
  </div>;
}
