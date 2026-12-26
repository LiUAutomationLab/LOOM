import { Decoration, ViewPlugin, WidgetType } from '@codemirror/view';
import { assemblyPartsPort, partsPortText } from './assemblyPartsPort.js';

// The Code view's dim line for an assembly's generated `parts` port (assemblyPartsPort.js). Apart, so only the code editor loads CodeMirror.

class PortWidget extends WidgetType {
  constructor(text) { super(); this.text = text; }
  eq(other) { return other.text === this.text; }
  toDOM() {
    const span = document.createElement('span');
    span.className = 'cm-mt-defaults-hint cm-mt-parts-port';
    span.title = 'Not written: an assembly offers its parts as one port, `parts`, which a parent assembly inserts and moves as one unit. Write your own `output ... parts` to replace it.';
    span.textContent = this.text; span.setAttribute('aria-hidden', 'true');
    return span;
  }
  ignoreEvent(event) { return event.type !== 'mousedown'; }
}

export const partsPortHint = ViewPlugin.fromClass(class {
  constructor(view) { this.decorations = this.build(view); }
  update(update) { if (update.docChanged) this.decorations = this.build(update.view); }
  build(view) {
    try {
      const port = assemblyPartsPort(view.state.doc.toString());
      return port ? Decoration.set([Decoration.widget({ widget: new PortWidget(partsPortText(port.members)), side: 1 }).range(port.at)]) : Decoration.none;
    } catch { return Decoration.none; }
  }
}, { decorations: plugin => plugin.decorations });
