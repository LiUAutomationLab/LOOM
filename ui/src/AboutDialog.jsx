import React, { useEffect, useState } from 'react';
import { X } from 'lucide-react';
import Logo from './Logo.jsx';
import { api } from './model.js';
import { DEVELOPED_AT, GROUP_RESEARCH, NEXT, PRODUCT_REALISATION, RESEARCH, whereIs } from './aboutContent.js';
import { OWN, OWN_NAME, PARTS } from './licences.js';
import './aboutDialog.css';
import { t } from './i18n/index.js';

// About LOOM, the research behind it and how to contribute: one dialog, four tabs, reached from the Start screen, the File menu and the command palette.
// The text mirrors CONTRIBUTING.md in the repository; change both together.
const REPOSITORY = 'https://github.com/LiUAutomationLab/LOOM';
const PEOPLE = [['Mehdi Tarkian', 'MT language'], ['Oscar Ikechukwu', 'LOOM developer']];   // [name, what they do]   // [name, what they do] (2026-12-09)

function About({ info, onResearch, onLicence }) {
  const build = info ? [info.version && `Version ${info.version}`, info.commit && `build ${info.commit}${info.commit_date ? ` (${info.commit_date})` : ''}`].filter(Boolean).join(', ') : 'Reading the build…';
  return <div className="about-pane">
    <div className="about-hero"><Logo size={44} /><div><h3><b className="brand-mt">MT</b> {t('Studio')}</h3><p>{build}</p></div></div>
    <p>{t('A local modelling studio where the model is text. Every edit made in the 3D view, the node modeller, a sketch or a parameter panel is written back as MT source; the geometry is rebuilt from it by a native solid kernel.')}</p>
    <p>{DEVELOPED_AT} {t('It is a teaching and research tool;')} <button type="button" className="about-link" onClick={onResearch}>{t('see the research behind it')}</button>.</p>
    <dl className="about-facts">
      <dt>{t('Kernel')}</dt><dd>{!info ? '…' : info.kernel ? `Open CASCADE (OCP ${info.kernel_version || 'installed'})` : t('Not installed: only points and lines evaluate. Run setup again.')}</dd>
      <dt>{t('Python')}</dt><dd>{info?.python || '…'}</dd>
      {info?.branch && info.branch !== 'HEAD' && <><dt>{t('Branch')}</dt><dd>{info.branch}</dd></>}
      <dt>{t('People')}</dt><dd>{PEOPLE.map(([name, role]) => role ? `${name} (${role})` : name).join(', ')}</dd>
      <dt>{t('Research group')}</dt><dd>{[...new Set(GROUP_RESEARCH.flatMap(item => item.people.split(/, | and /)))].join(', ')}{t(': digital twins, computer vision, optimisation, agentic documentation and lighting.')} <button type="button" className="about-link" onClick={onResearch}>{t('Read about their work')}</button>.</dd>
      <dt>{t('Source')}</dt><dd><a href={REPOSITORY} target="_blank" rel="noreferrer">{REPOSITORY.replace('https://', '')}</a></dd>
      <dt>{t('Licence')}</dt><dd>{OWN_NAME}. <button type="button" className="about-link" onClick={onLicence}>{t('What that means, and what it is built with')}</button>.</dd>
    </dl>
  </div>;
}

function Research({ onOpen }) {
  return <div className="about-pane">
    <h4>{t('Product realisation')}</h4>
    {PRODUCT_REALISATION.map(text => <p key={text}>{text}</p>)}
    <h4>{t('Research that shaped the app')}</h4>
    {RESEARCH.map(item => <section className="about-study" key={item.id} aria-label={item.title}>
      <h5>{item.title}</h5>
      <p className="about-source">{item.source}</p>
      <p>{item.study}</p>
      <p><b>{t('In LOOM.')}</b> {item.inApp}</p>
      <p className="about-where">{whereIs(item.tab) && <span>{whereIs(item.tab)}</span>}{item.model && <button type="button" className="about-link" onClick={() => onOpen(item.model)}>{t('Open')} {item.model.split('/').pop().replace(/\.mt$/, '')}</button>}</p>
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

function Licence() {
  return <div className="about-pane">
    <p className="about-rule"><b>{t('LOOM.')}</b> {OWN}</p>
    {PARTS.map(([group, note, rows]) => <section key={group} className="about-licences" aria-label={group}><h4>{group}</h4><p className="dialog-hint">{note}</p>
      <dl>{rows.map(([name, licence, what]) => <div key={name}><dt><b>{name}</b> {what}</dt><dd>{licence}</dd></div>)}</dl></section>)}
    <p className="dialog-hint">{t('The full text of each licence comes with its package. Language models you run through Ollama, OpenCode or Anthropic have terms of their own.')}</p>
  </div>;
}

function Contributing() {
  return <div className="about-pane">
    <p className="about-rule"><b>The .mt files are the model.</b> {t('Anything you add must end up as MT source; geometry, meshes and indexes are derived and may be thrown away.')}</p>
    <h4>{t('Workflow')}</h4>
    <ol>
      <li>{t('Fork the repository on GitHub, clone your fork and run')} <code>setup.ps1</code> {t('(macOS and Linux:')} <code>setup-mac.sh</code>{t(') once.')}</li>
      <li>{t('Make a branch for one change. Do not commit to')} <code>main</code> {t('directly.')}</li>
      <li>{t('Keep the supplied examples working; experiment in your own User Library project.')}</li>
      <li>{t('Run the checks below, then push the branch and open a pull request that says what you tested by hand.')}</li>
    </ol>
    <h4>{t('Checks')}</h4>
    <pre>.\.venv\Scripts\python.exe -B tools/check_models.py{'\n'}cd ui; node run-tests.mjs; npm.cmd run build</pre>
    <p>{t('Some UI tests depend on the machine: compare with a run on')} <code>main</code>. Open the models you touched and look at them.</p>
    <h4>{t('Where things go')}</h4>
    <ul>
      <li><b>{t('Reusable classes')}</b> in <code>model_library/Standard Library</code>{t(', with a method signature and a summary.')}</li>
      <li><b>{t('Example models')}</b> {t('in their own')} <code>{t('User Library')}</code> {t('folder, listed in the README.')}</li>
      <li><b>{t('Kernel operations')}</b> in <code>mtstudio/kernel/geometry_kernel.py</code>{t(', with an MT class and a test.')}</li>
      <li><b>{t('Ribbon commands')}</b> in <code>ui/src/commandMap.js</code>{t(', with a tip.')}</li>
    </ul>
    <h4>{t('Reporting a problem')}</h4>
    <p>{t('Open an issue on GitHub: the build shown under About, the model, the steps, and the error from the terminal or browser console. A small MT file that shows it helps most. Never include credentials or API keys.')}</p>
    <p className="dialog-hint">{t('The full guide is')} <code>CONTRIBUTING.md</code> {t('in the repository.')}</p>
  </div>;
}

const TABS = [['about', 'About'], ['research', 'Research'], ['licence', 'Licence'], ['contributing', 'Contributing']];
const TITLES = { about: 'About LOOM', research: 'Research behind LOOM', licence: 'Licence', contributing: 'Contributing' };

export default function AboutDialog({ tab: startTab = 'about', onClose, onOpenModel }) {
  const [tab, setTab] = useState(startTab), [info, setInfo] = useState(null);
  useEffect(() => { api('/api/about').then(setInfo).catch(() => setInfo({})); }, []);
  useEffect(() => { const key = event => { if (event.key === 'Escape') onClose(); }; window.addEventListener('keydown', key); return () => window.removeEventListener('keydown', key); }, [onClose]);
  return <div className="modal-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div className="modal about-dialog" role="dialog" aria-modal="true" aria-labelledby="about-title">
      <div className="modal-heading"><h2 id="about-title">{TITLES[tab]}</h2>
        <button type="button" className="icon-button" title={t('Close')} aria-label={t('Close')} onClick={onClose}><X size={16} /></button></div>
      <div className="dialog-tabs" role="tablist">{TABS.map(([id, label]) =>
        <button key={id} type="button" role="tab" aria-selected={tab === id} className={tab === id ? 'active' : ''} onClick={() => setTab(id)}>{label}</button>)}</div>
      <div className="modal-body">{tab === 'about' ? <About info={info} onResearch={() => setTab('research')} onLicence={() => setTab('licence')} /> : tab === 'licence' ? <Licence /> : tab === 'research' ? <Research onOpen={path => { onClose(); onOpenModel?.(path); }} /> : <Contributing />}</div>
    </div>
  </div>;
}
