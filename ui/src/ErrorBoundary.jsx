import React, { Component } from 'react';
import { t } from './i18n/index.js';
import { isStaleBuild, staleWords } from './staleBuild.js';

// Keeps an error while a part of the window draws inside that part. Without it React unmounts the whole app and leaves a blank page
// (an open sketch of several chains did that through the sketch editor). Shows what went wrong and a way out (`onClose`), and logs the error.
export default class ErrorBoundary extends Component {
  constructor(props) { super(props); this.state = { error: null }; }
  static getDerivedStateFromError(error) { return { error }; }
  componentDidCatch(error, info) { console.error(`${this.props.label || 'Panel'} failed while drawing:`, error, info?.componentStack || ''); }
  render() {
    const { error } = this.state;
    if (!error) return this.props.children;
    const { label = 'This panel', closeText = 'Close', onClose } = this.props;
    return <div className="mt-error-boundary" role="alert" style={{ position: 'absolute', top: 56, left: '50%', transform: 'translateX(-50%)', zIndex: 50, maxWidth: 520, padding: '12px 16px', borderRadius: 8, background: 'var(--panel-bg, #fff)', color: 'var(--text, #222)', border: '1px solid var(--danger, #c0392b)', boxShadow: '0 4px 16px rgba(0,0,0,.18)', font: '13px/1.4 system-ui, sans-serif' }}>
      <strong>{t('{label} stopped because of an error.', { label: label })}</strong>
      <div style={{ margin: '6px 0 10px', opacity: 0.8, wordBreak: 'break-word' }}>{isStaleBuild(error) ? staleWords() : String(error?.message || error)}</div>
      {isStaleBuild(error) ? <button type="button" style={{ marginRight: 8 }} onClick={() => window.location.reload()}>{t('Reload')}</button> : null}
      {onClose ? <button type="button" onClick={() => { this.setState({ error: null }); onClose(); }}>{closeText}</button> : null}
    </div>;
  }
}
