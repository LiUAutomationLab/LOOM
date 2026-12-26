import React, { useEffect, useState } from 'react';
import { Check, CloudUpload, Copy, ExternalLink, GitBranch, Link2, RefreshCw, Save, TriangleAlert } from 'lucide-react';
import InfoTip from '../InfoTip.jsx';
import { api } from '../model.js';
import { gitCommands, gitProblems, newProjectUrl, remoteIsOwn, remoteUrl } from './learnModel.js';
import { t } from '../i18n/index.js';

// "Before you log out": keep your work by pushing this folder to your own GitHub repository. Three buttons do the three
// steps (point the folder at your repository, save a commit, push); the same commands are listed underneath to copy into
// a terminal. Signing in is left to Git's own window: no password or token is typed into LOOM.
export default function GitPage({ progress, onProgress, notify }) {
  const form = progress.git;
  const setForm = change => onProgress({ ...progress, git: { ...form, ...change } });
  const [state, setState] = useState(null), [busy, setBusy] = useState(''), [error, setError] = useState(''), [message, setMessage] = useState('My modifications'), [copied, setCopied] = useState('');
  const refresh = () => api('/api/git/status').then(setState).catch(failure => setState({ available: false, repository: false, message: failure.message }));
  useEffect(() => { refresh(); }, []);
  const problems = gitProblems(form), url = problems.length ? '' : remoteUrl(form);
  const own = state?.repository && remoteIsOwn(state.remote, form);
  const run = async (id, path, body) => {
    setBusy(id); setError('');
    try { const result = await api(path, { method: 'POST', body: JSON.stringify(body || {}) }); setState(result); if (result.done) notify(result.done); }
    catch (failure) { setError(failure.message); refresh(); }
    finally { setBusy(''); }
  };
  const copy = (id, text) => navigator.clipboard.writeText(text).then(() => { setCopied(id); window.setTimeout(() => setCopied(''), 1400); }).catch(() => setError('Could not copy. Select the command and copy it by hand.'));
  const ready = state?.repository;

  return <div className="learn-git">
    <p className="learn-eyebrow">{t('Before you log out')}</p>
    <h2>{t('Keep your work on GitHub')}</h2>
    <p className="learn-lede">{t('Push your models to your own GitHub, so a lab computer cannot lose them.')} <InfoTip about="why">{t('You cloned LOOM onto this computer. On a lab computer that folder can be gone when you log out. From your own GitHub you can clone it again anywhere.')}</InfoTip></p>

    <section className="learn-git-status" aria-live="polite">
      <header><GitBranch size={14} /><b>{t('This folder')}</b><button type="button" className="learn-icon" title={t('Check again')} aria-label={t('Check again')} onClick={refresh}><RefreshCw size={13} /></button></header>
      {!state ? <p>{t('Checking…')}</p> : !ready ? <p className="learn-git-warn"><TriangleAlert size={14} />{state.message}</p> : <dl>
        <dt>{t('Pushes to')}</dt><dd className={own ? 'ok' : state.remote ? 'warn' : ''}>{state.remote || t('nowhere yet')}{state.remote && !own && form.user ? <small>{t('not your repository yet')}</small> : null}{own ? <small>{t('your repository')}</small> : null}</dd>
        <dt>{t('Branch')}</dt><dd>{state.branch || 'none'}</dd>
        <dt>{t('Unsaved work')}</dt><dd>{state.changed ? `${state.changed} changed file${state.changed === 1 ? '' : 's'} not committed` : t('everything is committed')}</dd>
        <dt>{t('Not pushed')}</dt><dd>{state.unpushed === null ? t('never pushed from this branch') : state.unpushed ? `${state.unpushed} commit${state.unpushed === 1 ? '' : 's'} waiting` : t('nothing waiting')}</dd>
      </dl>}
    </section>

    <ol className="learn-git-steps">
      <li><h3>{t('Create an empty repository on GitHub')}</h3>
        <ul><li>{t('Log in to GitHub and choose')} <b className="ui">{t('New repository')}</b>.</li>
          <li>{t('Give it a name, for example')} <code>my-MT</code>{t(', and set visibility to Private or Public.')}</li>
          <li>{t('Leave')} <em>{t('Add README')}</em> <strong>{t('off')}</strong>{t(': you already have files, and a README there makes the first push fail.')}</li>
          <li>{t('Click')} <b className="ui">{t('Create repository')}</b>.</li></ul>
        <a className="button" href={newProjectUrl(form.host)} target="_blank" rel="noreferrer"><ExternalLink size={14} />{t('Open GitHub: new repository')}</a></li>

      <li><h3>{t('Point this folder at your repository')}</h3>
        <div className="learn-git-form">
          <label><span>{t('Your GitHub user name')}</span><input value={form.user} placeholder="your-name" spellCheck={false} autoComplete="off" onChange={event => setForm({ user: event.target.value.trim() })} /></label>
          <label><span>{t('Repository name')}</span><input value={form.project} placeholder="my-MT" spellCheck={false} autoComplete="off" onChange={event => setForm({ project: event.target.value })} /></label>
        </div>
        {form.user && problems.length ? <p className="learn-git-warn"><TriangleAlert size={14} />{problems[0]}</p> : null}
        <p className="learn-git-url">{url || 'https://github.com/YOUR_USERNAME/my-MT.git'}</p>
        <button type="button" className={`button ${own ? '' : 'primary'}`} disabled={!ready || !url || Boolean(busy) || own} onClick={() => run('remote', '/api/git/remote', { url })}>
          {own ? <><Check size={14} />{t('Already set')}</> : <><Link2 size={14} />{busy === 'remote' ? t('Setting…') : t('Use my repository')}</>}</button></li>

      <li><h3>{t('Save your changes as a commit')}</h3>
        <p>{t('First save the models you have open in LOOM (Ctrl+S). Then describe what you did:')}</p>
        <div className="learn-git-form"><label className="wide"><span>{t('Commit message')}</span><input value={message} maxLength={200} onChange={event => setMessage(event.target.value)} /></label></div>
        {ready && state.changed > 0 && <details className="learn-git-files"><summary>{state.changed} {t('changed file')}{state.changed === 1 ? '' : 's'}</summary><ul>{state.changed_files.map(name => <li key={name}><code>{name}</code></li>)}{state.changed > state.changed_files.length ? <li>and {state.changed - state.changed_files.length} more</li> : null}</ul></details>}
        <button type="button" className={`button ${ready && state.changed ? 'primary' : ''}`} disabled={!ready || Boolean(busy) || !state.changed} onClick={() => run('commit', '/api/git/commit', { message })}>
          <Save size={14} />{busy === 'commit' ? t('Committing…') : ready && !state.changed ? t('Nothing to commit') : t('Commit my changes')}</button></li>

      <li><h3>{t('Push to GitHub')} <InfoTip about={t('the push')}>{t('The first time, Git opens its own window and asks you to sign in to GitHub. Your branch is pushed as')} <code>main</code>.</InfoTip></h3>
        <button type="button" className={`button ${own && !state.changed ? 'primary' : ''}`} disabled={!ready || Boolean(busy) || !own} title={own ? '' : t('Point the folder at your own repository first (step 2)')} onClick={() => run('push', '/api/git/push')}>
          <CloudUpload size={14} />{busy === 'push' ? t('Pushing…') : t('Push')}</button>
        {ready && !own && <p className="learn-git-note">{t('Push unlocks when the folder points at your own repository, so nothing is ever pushed to the repository you cloned from by mistake.')}</p>}</li>
    </ol>
    {error && <pre className="learn-git-error" role="alert">{error}</pre>}

    <section className="learn-git-commands">
      <h3>{t('The same thing in a terminal')}</h3>
      <p>{t('The same steps in PowerShell.')} <InfoTip about={t('the commands')}>{t('Open PowerShell in your LOOM folder and run them in order. The buttons above do exactly this, except that they push your branch as')} <code>main</code> {t('without renaming it. After')} <code>{t('git remote -v')}</code> {t('you will probably first see the repository you cloned from, for example')} <code>https://github.com/LiUAutomationLab/LOOM</code>. After step 2 it shows your own.</InfoTip></p>
      <ol>{gitCommands(problems.length ? { ...form, user: form.user || 'YOUR_USERNAME', project: form.project || 'my-MT' } : form, message).map(row => <li key={row.id}>
        <span>{row.title}</span>
        <div className="learn-git-command"><code>{row.command}</code><button type="button" className="learn-icon" title={t('Copy')} aria-label={t('Copy: {command}', { command: row.command })} onClick={() => copy(row.id, row.command)}>{copied === row.id ? <Check size={13} /> : <Copy size={13} />}</button></div></li>)}</ol>
    </section>
  </div>;
}
