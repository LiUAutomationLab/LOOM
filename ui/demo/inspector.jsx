import React, { useState } from 'react';
import ReactDOM from 'react-dom/client';
import '../src/styles.css';
import { installSettings } from '../src/applySettings.js';
import TypedConfiguration from '../src/TypedConfiguration.jsx';

installSettings();
// A fixed set of parameters so every row state can be tried: a plain length with a range, a formula-driven one, an integer, a true/false,
// one without a range, and one that fails when edited.
const start = [
  { name: 'tableLength', type: 'Length', editor: 'number', number: 1.6, unit: 'm', minimum: 0.1, maximum: 10, expression: '1.6 m', binding_label: 'configuration.tableLength' },
  { name: 'tableWidth', type: 'Length', editor: 'number', number: 0.8, unit: 'm', minimum: 0.1, maximum: 10, expression: 'tableLength / 2', binding_label: 'configuration.tableWidth' },
  { name: 'legCount', type: 'Integer', editor: 'number', number: 4, minimum: 1, maximum: 12, expression: '4', binding_label: 'configuration.legCount' },
  { name: 'rounded', type: 'Boolean', editor: 'boolean', boolean: true, expression: 'true', binding_label: 'configuration.rounded' },
  { name: 'inset', type: 'Length', editor: 'number', number: 0.08, unit: 'm', expression: '0.08 m', binding_label: 'configuration.inset' },
  { name: 'veryLongParameterNameForTheNarrowPanel', type: 'Length', editor: 'number', number: 0.5, unit: 'm', minimum: 0, maximum: 1, expression: '0.5 m' },
];
function Demo() {
  const [params, setParams] = useState(start);
  const edit = async (parameter, { expression }) => {
    await new Promise(r => setTimeout(r, 600));
    if (parameter.name === 'inset' && /^0?\.?0*1/.test(expression)) throw new Error('Could not update MT: inset 0.1 m leaves no room for the apron.');
    setParams(list => list.map(item => {
      if (item.name !== parameter.name) return item;
      const literal = /^\s*(-?[\d.]+)\s*([A-Za-z]*)\s*$/.exec(expression);
      return literal ? { ...item, expression, number: Number(literal[1]), boolean: expression === 'true' ? true : expression === 'false' ? false : item.boolean } : { ...item, expression };
    }));
  };
  return <div style={{ maxWidth: 340, margin: '24px auto', background: 'var(--sc-panel)', border: '1px solid var(--sc-border)', borderRadius: 10, padding: 12 }} className="three-parameters">
    <TypedConfiguration parameters={params} onEdit={edit} />
  </div>;
}
ReactDOM.createRoot(document.getElementById('root')).render(<Demo />);
