import { StateEffect } from '@codemirror/state';
import { Decoration, ViewPlugin, WidgetType } from '@codemirror/view';
import { letValues, omittedDefaults } from './mtValues.js';

// The code editor's half of mtValues.js: the faint `= 0.274 m` after a let and the defaults a module leaves out.

export class HintWidget extends WidgetType {
  constructor(text, className = 'cm-mt-value-hint', title = '') { super(); this.text = text; this.className = className; this.title = title; }
  eq(other) { return other.text === this.text && other.className === this.className; }
  toDOM() {
    const span = document.createElement('span');
    span.className = this.className; if (this.title) span.title = this.title; span.textContent = this.text; span.setAttribute('aria-hidden', 'true');
    return span;
  }
  // A click on the hint is a click on its line: let the editor place the caret there (beside the hint), as on plain
  // text. Ignoring the mousedown left the caret where it was, so the caret->3D link never saw the statement chosen.
  ignoreEvent(event) { return event.type !== 'mousedown'; }
}

// `indexOf(state)` gives the symbol index the rest of the editor keeps up to date.
export const valueHints = indexOf => ViewPlugin.fromClass(class {
  constructor(view) { this.decorations = this.build(view); }
  update(update) { if (update.docChanged) this.decorations = this.build(update.view); }
  build(view) {
    try {
      return Decoration.set(letValues(indexOf(view.state)).map(hint => Decoration.widget({ widget: new HintWidget(hint.text), side: 1 }).range(hint.at)));
    } catch { return Decoration.none; }
  }
}, { decorations: plugin => plugin.decorations });

export const refreshDefaults = StateEffect.define();
const SHOWN = 3;


export const defaultHints = (indexOf, classesOf, enabledOf) => ViewPlugin.fromClass(class {
  constructor(view) { this.decorations = this.build(view); }
  update(update) {
    if (update.docChanged || update.transactions.some(transaction => transaction.effects.some(effect => effect.is(refreshDefaults)))) this.decorations = this.build(update.view);
  }
  build(view) {
    try {
      if (!enabledOf()) return Decoration.none;
      const text = view.state.doc.toString();
      return Decoration.set(omittedDefaults(text, indexOf(view.state), classesOf()).map(hint => {
        const shown = hint.items.slice(0, SHOWN).join(', '), extra = hint.items.length - SHOWN;
        return Decoration.widget({ widget: new HintWidget(`defaults: ${shown}${extra > 0 ? ` +${extra} more` : ''}`, 'cm-mt-defaults-hint', `Not written, so the class default applies: ${hint.items.join('; ')}`), side: 1 }).range(hint.at);
      }), true);
    } catch { return Decoration.none; }
  }
}, { decorations: plugin => plugin.decorations });

