// The sketch editor's keyboard: one handler on the window (capture), for keydown and keyup. Moved out of SketchEditor.jsx unchanged
// (audit SK-046, 2026-12-09): the editor passes what the keys act on (its state, setters and commands) as `ctx`, made again each render.
import { isTextEntry } from '../keybindings.js';
import { getValues } from '../settings.js';
import { opensTyped, typedFields } from './sketchTyped.js';
import { sketchKeyCommand, sketchKeymap } from './sketchKeys.js';
import { enterAction } from './sketchInput.js';
import { allKeys, invertKeys } from './sketchSelect.js';
import { edgesOf, pointsOf, removeSelected } from './sketchModel.js';
import { dimensionBack } from './sketchDimKinds.js';
import { DIMENSION_FIRST } from './sketchHints.js';
import { lockPlacing, lockablePlacing } from './sketchDimBox.js';
import { inSmallWindow } from '../dialogEscape.js';

export function sketchKeyHandler(ctx) {
  const { menuNow, setMenu, prompt, setPrompt, setProblem, confirmCancel, setConfirmCancel, orbitNow, setOrbit, live, promptBox, tool, typedIntoNothing, typed, setTyped, variants, draft, shownRef, cursorStore, finish, undo, redo, command, previousSelection, setSelection, setInferred, selection, zoomArea, marquee, setBox, lastEscape, finishSpline, setDraft, askDimension, promptClosed, recentTools, setTool, toggleTangentArc, previousView, fit, zoomToSelection, commit } = ctx;
  return event => {
    // a text box keeps every key; a checkbox, select or button keeps its own keys (Space, Enter, arrows) but a tool letter is still a tool (item 51)
    const typing = isTextEntry(event.target) || Boolean(event.target.closest?.('[contenteditable="true"]'));
    if ((event.key === ' ' || event.key === 'Enter' || event.key.startsWith('Arrow')) && event.target.closest?.('button, select, input')) return;     // a focused button (Discard, Keep editing...) is pressed, not the pan or Finish keys
    if (event.key === 'Escape' && event.type === 'keydown' && menuNow.current) { setMenu(null); event.preventDefault(); event.stopImmediatePropagation(); return; }
    if (event.key === 'Escape' && event.type === 'keydown' && prompt?.pick) { setPrompt(row => ({ ...row, pick: null })); setProblem(''); event.preventDefault(); event.stopImmediatePropagation(); return; }      // back out of a pick, not the whole box
    if (event.key === 'Escape' && event.type === 'keydown' && confirmCancel) { setConfirmCancel(false); event.preventDefault(); event.stopImmediatePropagation(); return; }
    if (orbitNow.current && event.type === 'keydown' && !typing && !inSmallWindow(event.target)) {   // SK-019 orbiting: Esc goes back to drawing (it does not cancel the sketch); tool letters wait, Ctrl keys (Finish, undo) still work
      if (event.key === 'Escape') { setOrbit(false); event.preventDefault(); event.stopImmediatePropagation(); return; }
      if (!event.ctrlKey && !event.metaKey) return;
    }
    if (event.key === ' ' && event.type === 'keyup') live.current.space = false;   // let go anywhere (even in a text box) ends the Space pan
    if (event.key === ' ' && !typing && !inSmallWindow(event.target)) { live.current.space = event.type === 'keydown'; event.preventDefault(); event.stopImmediatePropagation(); return; }
    if (event.type !== 'keydown' || typing || inSmallWindow(event.target)) return;
    // The value box is open but the keyboard focus is not in it yet (it is taken on the next frames: a key pressed straight after the click
    // that opened it, or one the browser's own mouse-down sent to the drawing): the key goes into the box, not to the tools. Typing "40"
    // + Enter right after placing a dimension picked tools and left the box open (sketch pass 3).
    if (prompt && promptBox.current && (event.ctrlKey || event.metaKey) && !event.altKey && !event.shiftKey && event.key.toLowerCase() === 'a') {      // selects the value, not the whole sketch
      event.preventDefault(); event.stopImmediatePropagation(); promptBox.current.focus(); promptBox.current.select(); return;
    }
    if (prompt && promptBox.current && !event.ctrlKey && !event.metaKey && !event.altKey && (event.key.length === 1 || event.key === 'Enter' || event.key === 'Backspace')) {
      event.preventDefault(); event.stopImmediatePropagation();
      const box = promptBox.current, fresh = box.selectionStart === 0 && box.selectionEnd === box.value.length;
      box.focus();
      if (event.key === 'Enter') box.form?.requestSubmit();
      else setPrompt(row => row && ({ ...row, text: event.key === 'Backspace' ? (fresh ? '' : row.text.slice(0, -1)) : (fresh ? '' : row.text) + event.key }));
      return;
    }
    // A value typed while Dimension waits for a pick (the click missed, so no box opened) must not run as shortcuts: "5 mm" + Enter used
    // to pick Midpoint ("m") and then finish the sketch (B34). The first digit says what to do; the rest of the typing is held back.
    if (tool === 'dimension' && !prompt && !event.ctrlKey && !event.metaKey && /^[0-9.,-]$/.test(event.key)) {
      typedIntoNothing.current = Date.now(); setProblem(DIMENSION_FIRST); event.preventDefault(); event.stopImmediatePropagation(); return;
    }
    if (typedIntoNothing.current && event.key === 'Enter') { setProblem(DIMENSION_FIRST); event.preventDefault(); event.stopImmediatePropagation(); return; }   // until the next click or Esc
    if (Date.now() - typedIntoNothing.current < 2000 && event.key.length === 1) { typedIntoNothing.current = Date.now(); event.preventDefault(); event.stopImmediatePropagation(); return; }
    if (event.key === 'Escape') typedIntoNothing.current = 0;
    if (!prompt && !typed && !event.ctrlKey && !event.metaKey && !event.altKey && opensTyped(event.key, typedFields(tool, variants, draft, shownRef.current))) {
      setTyped({ fields: typedFields(tool, variants, draft).map((_, index) => index === 0 ? event.key : ''), at: (spot => spot && { x: spot.x, y: spot.y })(cursorStore.get()) }); event.preventDefault(); event.stopImmediatePropagation(); return;   // a number typed while drawing is the size: Tab for the next box, Enter to place it
    }
    const ctrl = event.ctrlKey || event.metaKey, lower = event.key.toLowerCase();
    const sketchKey = !ctrl && !event.altKey ? sketchKeyCommand(event, sketchKeymap(getValues()['shortcuts.bindings'])) : null;   // sketchKeys.js
    let handled = true;
    if (ctrl && event.key === 'Enter') { if (enterAction({ tool, draft, prompt, typed, ctrl: true, repeat: event.repeat }) === 'finish') finish(); }     // the explicit finish key
    else if (ctrl && lower === 'z') { if (event.shiftKey) redo(); else undo(event.repeat); }
    else if (ctrl && lower === 'y') redo();
    else if (ctrl && (lower === 'c' || lower === 'x' || lower === 'v')) command({ c: 'copy', x: 'cut', v: 'paste' }[lower]);
    else if (ctrl && !event.altKey && lower === 'a' && event.shiftKey) {      // Previous Selection: the selection that was just left comes back
      if (previousSelection.current?.size) { setSelection(new Set(previousSelection.current)); setInferred('Previous selection restored.'); } else setProblem('There is no earlier selection to bring back.');
    }
    else if (ctrl && !event.altKey && lower === 'a') { const keys = allKeys(pointsOf(live.current.model), edgesOf(live.current.model)); setSelection(keys); setInferred(`Selected all: ${keys.size} item${keys.size === 1 ? '' : 's'}. Delete removes them, Ctrl+Shift+A brings the earlier selection back.`); }   // Select All
    else if (ctrl && !event.altKey && !event.shiftKey && lower === 'i') { setSelection(invertKeys(allKeys(pointsOf(live.current.model), edgesOf(live.current.model)), selection)); setInferred('Selection inverted.'); }      // Invert Selection
    else if (ctrl) handled = false;
    else if (event.key === 'Escape' && zoomArea.current) { zoomArea.current = false; marquee.current = null; setBox(null); setInferred(''); }
    else if (event.key === 'Escape') { if (!draft && tool === 'select' && !selection.size && getValues()['sketch.escapeTwiceFinishes'] && Date.now() - lastEscape.current < 700) { lastEscape.current = 0; finish(); handled = true; } else lastEscape.current = (!draft && tool === 'select' && !selection.size) ? Date.now() : 0; /* an Esc that dropped a tool or a selection is not the first of the two */ if (draft?.points?.length >= 2) finishSpline(false); else if (tool === 'dimension' && draft?.placing) setDraft(null); else if (tool === 'dimension' && (draft?.place || draft?.placeAngle)) { const back = dimensionBack(null, draft); setDraft(back.draft); const line = back.reopenLine && edgesOf(live.current.model).find(row => row.name === back.reopenLine); if (line) askDimension({ a: line.a, b: line.b, line: line.name }, { x: cursorStore.get()?.x ?? 120, y: cursorStore.get()?.y ?? 120 }); }     // Dimension: Esc takes back the last pick (as in SolidWorks), the second point here
      else if (draft) setDraft(null); else if (tool !== 'select') setTool('select'); else setSelection(new Set()); }
    else if (event.key === 'Enter') {      // Enter ends a spline or a line chain; it finishes the sketch only under Select, with nothing open (B35)
      const action = enterAction({ tool, draft, prompt, typed, repeat: event.repeat, sincePromptClosed: Date.now() - promptClosed.current, repeatTool: getValues()['sketch.enterRepeats'] ? recentTools.current[0] : null });
      if (action === 'spline') finishSpline(false); else if (action === 'end-chain') setDraft(null); else if (action === 'finish') finish(); else if (action === 'repeat-tool') setTool(recentTools.current[0]);
    }
    else if (lower === 'a' && !event.altKey && tool === 'line' && draft?.start?.name) toggleTangentArc();
    else if (event.shiftKey && lower === 'z') { zoomArea.current = true; setInferred('Zoom to area: drag a box on the sketch. Esc cancels.'); }
    else if (event.shiftKey && lower === 'f') previousView();
    else if (event.key === 'Home' || event.key === 'F6' || lower === 'f') fit();
    else if (lower === 'z') zoomToSelection();
    else if (event.key === 'Delete' || event.key === 'Backspace') { if (selection.size) { commit(removeSelected(live.current.model, selection)); setSelection(new Set()); } }
    else if (sketchKey === 'lock-kind') {      // audit SK-056: the key that holds the kind while a dimension is placed, as right-click does
      const world = cursorStore.get()?.world;
      if (tool === 'dimension' && lockablePlacing(draft?.placing) && world) setDraft(old => old?.placing ? { ...old, placing: lockPlacing(live.current.model, old.placing, world) } : old);
    }
    else if (sketchKey) command(sketchKey);   // the magnifier is Shift+G and Select over geometry Shift+T (SolidWorks keys: G and T, audit SK-083)
    // Any other plain letter or digit is the sketch's: the 3D view's shortcuts (F for Fillet Edges, 1-4 for the views ...) must not fire
    // under a sketch. ? (the shortcuts list) still goes through.
    else if (!event.altKey && /^[a-z0-9]$/i.test(event.key)) { /* swallowed */ }
    else handled = false;
    if (handled) { event.preventDefault(); event.stopImmediatePropagation(); }
  };
}
