// Rewind across saves (mtstudio/studio/studio_rewind.py): a Chat change that was saved since can no longer be taken back in the draft
// (/undo, Go back to here refuse), so its card offers "Restore the version before this change". The card keeps the file's newest version
// when the change was applied (`versionBefore`) and the time (`appliedAt`); the Studio finds that version, says what restoring it would
// undo, and on confirm gives its text back as a new draft. The thread keeps every turn; the card only says "restored".

// Whether the card offers it: an applied change to this file (not a new file) in a User Library project, that the draft can no longer take back.
export function offersRestore({ applied, kind, project, canUndo, canRewind, state } = {}) {
  if (state && state.step !== 'idle') return true;   // once asked, the card keeps its answer
  return Boolean(applied && kind !== 'file' && project && !canUndo && !canRewind);
}

// The project and the file a card's source path names ('User Library/<project>/<file>'), or null outside a project.
export function projectFile(sourcePath = '') {
  const parts = String(sourcePath || '').replace(/\\/g, '/').split('/');
  return parts[0] === 'User Library' && parts.length >= 3 ? { project: parts[1], path: parts.slice(2).join('/') } : null;
}

// The body sent to /api/versions/before-change: a preview first, then confirm.
export function restoreRequest({ project, path, versionBefore, appliedAt }, confirm = false) {
  return { project, path, ...(versionBefore ? { version: versionBefore } : {}), ...(appliedAt ? { appliedAt } : {}), confirm };
}

// The card's states: idle → checking → preview (found) | none (nothing to restore, with the Studio's reason) → restoring → restored;
// error from checking or restoring; cancel goes back to idle from a preview or a message.
export function restoreStep(state = { step: 'idle' }, event = {}) {
  switch (event.type) {
    case 'check': return state.step === 'restoring' || state.step === 'restored' ? state : { step: 'checking' };
    case 'answer': {
      const answer = event.answer || {};
      if (!answer.found) return { step: 'none', message: answer.message || 'There is no saved version to restore.' };
      return { step: 'preview', version: answer.version, ago: answer.ago || '', subject: answer.subject || '', undoes: answer.undoes || [],
        summary: answer.model?.summary || '', savedSince: answer.saved_since ?? 0 };
    }
    case 'confirm': return state.step === 'preview' ? { ...state, step: 'restoring' } : state;
    case 'restored': return { step: 'restored', version: state.version };
    case 'fail': return { step: 'error', message: event.message || 'Could not reach the Studio.', back: state.step === 'restoring' ? { ...state, step: 'preview' } : null };
    case 'cancel': return state.step === 'restoring' || state.step === 'restored' ? state : { step: 'idle' };
    default: return state;
  }
}

// The label the restored draft goes in under (the editor's change note and the thread).
export const restoredLabel = (version, label) => `Version ${version} (before “${label || 'the change'}”)`;
