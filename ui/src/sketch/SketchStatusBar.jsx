// The sketch editor's status: the chip at the top (the sketch, its plane and its state), the Cancel / Save version / Finish bar in the
// corner, and the status line at the bottom (the tool's hint, its '?' and the pointer's coordinates). Moved out of SketchEditor.jsx
// unchanged (audit SK-046, 2026-12-09); the words come from sketchStatus.js and sketchHints.js.
import React from 'react';
import { Check, History, Lock, X } from 'lucide-react';
import { PointerLayer } from './pointerStore.jsx';
import { danglingPart } from './sketchStatus.js';
import { DIM_WORDS, lockNote } from './sketchDimBox.js';
import { sketchKeyOf } from './sketchKeys.js';
import { getValues } from '../settings.js';
import { lengthNumber, lengthValue } from '../format.js';
import './sketchStatus.css';
import { t } from '../i18n/index.js';

// The chip: "Sketch · name", the plane, the state (`tone` colours it), what is open, the dangling relations and the selection filter.
export function SketchStatusChip({ session, title, status, statusTone, openNow, dangling, picks }) {
  return <div className="sk-chip" role="status" title={title}>
    <strong>{t('Sketch · {title}', { title: session.title })}</strong>{session.planeLabel?.name && <span className="sk-plane" title={`The sketch's plane: ${session.planeLabel.name}${session.planeLabel.text ? ` (${session.planeLabel.text})` : ''}`}>on <b>{session.planeLabel.name}</b>{session.planeLabel.text && <small> · {session.planeLabel.text}</small>}</span>}<span className={`sk-state ${statusTone}`}>{status}</span>
    {openNow && <span className="sk-state warn">{openNow}</span>}{dangling > 0 && <span className="sk-state dangling" title={t('Relations that name a point or shape no longer in the sketch: Relations list, Dangling')}>{danglingPart(dangling)}</span>}{picks && <span className="sk-state sk-filter" title="The selection filter (Sketch > Select): some kinds cannot be picked">{picks}</span>}
  </div>;
}

export function SketchCorner({ busy, onCancel, onFinish }) {
  return <div className="sk-corner">
    <button type="button" className="sk-pill" onClick={onCancel} disabled={busy} aria-label={t('Cancel sketch')} title={t('Cancel the sketch')}><X size={15} />{t('Cancel')}<kbd>{t('Esc')}</kbd></button>
    <button type="button" className="sk-pill" title={t('Save a version of the project; keep editing')} aria-label={t('Save version')} onClick={() => window.dispatchEvent(new CustomEvent('mt-action', { detail: { action: 'manage:checkpoint' } }))}><History size={15} />{t('Save version')}</button>{/* audit SK-085: it saves a project version (Manage > Checkpoint), not the sketch */}
    <button type="button" className="sk-pill done" onClick={onFinish} disabled={busy} aria-label={t('Finish')} title={busy ? t('Saving') : t('Finish the sketch and keep it in the model (Ctrl+Enter)')}><Check size={15} />{busy ? t('Saving…') : t('Finish')}<kbd>{t('Ctrl ↵')}</kbd></button>
  </div>;
}

// The lock badge at the pointer while a dimension's kind is held (audit SK-056): `placing` is the Dimension tool's draft.placing.
export function DimLockBadge({ placing, cursorStore }) {
  if (!placing?.locked) return null;
  return <PointerLayer store={cursorStore} render={cursor => cursor && <span className="sk-lock-badge" style={{ left: cursor.x, top: cursor.y }}><Lock size={11} aria-hidden="true" /> {DIM_WORDS[placing.kind]}</span>} />;
}

// `hint`: { text, title } (sketchHints.statusHint); `placing`: the Dimension tool's draft.placing, else null; `onMore`: the '?' says the
// title in the note; the coordinates follow the pointer (`cursorStore`), in the document's units, with the grid step.
export function SketchStatusLine({ hint, placing, onMore, cursorStore, displayUnits, grid }) {
  const shownHint = hint;
  return <div className="sk-status-line" role="status"><span className="sk-hint" title={shownHint.title}>{shownHint.text}{lockNote(placing, sketchKeyOf('lock-kind', getValues()['shortcuts.bindings']))}{shownHint.title !== shownHint.text && <button type="button" className="sk-hint-more" aria-label={t('More about this step')} title={shownHint.title} onPointerDown={event => event.stopPropagation()} onPointerUp={event => event.stopPropagation()} onClick={() => onMore(shownHint.title.replace(/\n/g, ' '))}>?</button>}</span><PointerLayer store={cursorStore} render={cursor => cursor && <span className="sk-coords">{`${lengthNumber(cursor.world[0], displayUnits)}, ${lengthValue(cursor.world[1], displayUnits)}`} {t('· grid')} {lengthValue(grid, { ...displayUnits, decimals: Math.max(3, displayUnits.decimals ?? 3) })}</span>} /></div>;
}
