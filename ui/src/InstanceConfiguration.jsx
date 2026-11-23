import React, { useId, useState } from 'react';

export function InspectorConfigurationTabs({active, onChange, parameters, instances}) {
  const id = useId();
  return <>
    <div className="instance-tabs" role="tablist" aria-label="Inspector configuration">
      {[['parameters', 'Parameters'], ['instances', 'Instances']].map(([value, label]) =>
        <button key={value} id={id + value} type="button" role="tab" aria-selected={active === value}
          aria-controls={id + 'panel'} tabIndex={active === value ? 0 : -1} onClick={() => onChange(value)}
          onKeyDown={event => {
            if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
            event.preventDefault();
            const next = event.key === 'Home' ? 'parameters' : event.key === 'End' ? 'instances'
              : value === 'parameters' ? 'instances' : 'parameters';
            onChange(next);
            event.currentTarget.parentElement.querySelector('[id="' + id + next + '"]').focus();
          }}>{label}</button>)}
    </div>
    <div id={id + 'panel'} role="tabpanel" aria-labelledby={id + active}>
      {active === 'instances' ? instances : parameters}
    </div>
  </>;
}

function displayValue(field) {
  if (field.type === 'PlanarFrame') {
    const {origin, heading} = field.value;
    return `(${origin.coordinates.map(value => Number(value.toPrecision(7))).join(', ')}) m · ${Number((heading * 180 / Math.PI).toPrecision(7))}°`;
  }
  return [Number(field.value.toPrecision(8)), field.unit].filter(value => value !== '').join(' ');
}

function EditValue({label, initial, unit, locked, onApply, onReset}) {
  const [value, setValue] = useState(initial);
  return <form className="instance-edit-value" onSubmit={event => {
    event.preventDefault();
    if (!locked && value.trim() && value.trim() !== initial) onApply(value.trim());
  }}>
    <div className="instance-edit-input">
      <input aria-label={label} value={value} onChange={event => setValue(event.target.value)} disabled={locked}/>
      {unit && <span>{unit}</span>}
    </div>
    <div className="instance-edit-actions">
      <button type="submit" disabled={locked || !value.trim() || value.trim() === initial}>Apply</button>
      {onReset && <button type="button" disabled={locked} onClick={onReset}>Reset to default</button>}
    </div>
  </form>;
}

export default function InstanceConfiguration({instances, loops, selected, onSelect, locked, onEdit}) {
  const [failure, setFailure] = useState(null);
  const byLoop = new Map();
  for (const row of instances) {
    if (!byLoop.has(row.loop_id)) byLoop.set(row.loop_id, new Map());
    const groups = byLoop.get(row.loop_id);
    if (!groups.has(row.parent)) groups.set(row.parent, []);
    groups.get(row.parent).push(row);
  }
  async function apply(instance, operation, field, expression) {
    setFailure(null);
    try {
      await onEdit({instance: instance.name, call_path: instance.call_path, operation, field, expression});
    } catch (error) {
      setFailure({name: instance.name, message: error.message});
    }
  }
  function choose(instance) {
    setFailure(null);
    onSelect(instance);
  }

  function instanceEntry(instance) {
    const open = selected === instance.id;
    const ribCount = instance.target?.fields.find(field => field.name === 'count');
    return <div className="instance-entry" key={instance.id}>
      <button className="instance-toggle" type="button" aria-label={instance.name} aria-expanded={open}
        onClick={() => choose(open ? null : instance)}>
        <span>{instance.parent ? instance.name.split('/').at(-1) : instance.name}</span>
        {ribCount && <small>{ribCount.expression} ribs</small>}
      </button>
      {open && <div className="instance-details">
      {instance.implementation && <small>{instance.implementation}</small>}
      {instance.fields.filter(field => field.editable).map(field => {
        const label = instance.name + ' ' + field.label;
        const initial = String(Number(field.value.toPrecision(10)));
        return <div className="instance-field" key={field.name}>
          <div><strong>{field.label}</strong><small>{field.overridden ? 'Instance override' : 'Default'}</small></div>
          <EditValue key={initial + field.overridden} label={label} initial={initial}
            unit={field.unit} locked={locked}
            onApply={value => apply(instance, 'set', field.name, [value, field.unit].join(' ').trim())}
            onReset={field.overridden ? () => apply(instance, 'reset', field.name) : undefined}/>
        </div>;
      })}
      {instance.target?.fields.map(field => {
        const words=field.name.replace(/([a-z])([A-Z])/g,'$1 $2').toLowerCase();
        const label = {count: 'Rib count', thickness: 'Default rib thickness'}[field.name] || words[0].toUpperCase()+words.slice(1);
        return <div className="instance-field" key={field.name}>
          <strong>{label}</strong>
          {field.choices ? <select aria-label={instance.name+' '+label} value={field.expression}
            disabled={locked||!field.editable} onChange={event=>apply(instance,'target',field.name,event.target.value)}>
            {field.choices.map(choice=><option key={choice.value} value={choice.value}>{choice.label}</option>)}
          </select> : <EditValue key={field.expression} label={instance.name + ' ' + label} initial={field.expression}
            locked={locked || !field.editable} onApply={value => apply(instance, 'target', field.name, value)}/>
          }
        </div>;
      })}
      {instance.fields.filter(field => !field.editable).map(field => {
        const driver = instances.find(row => row.name === field.driver);
        return <div className="instance-field" key={field.name}>
          <div><strong>{field.label}</strong><small>{field.driver ? 'Driven by ' + field.driver
            : field.driver === '' ? 'Assembly input' : 'Driven by MT source'}</small></div>
          <div className="instance-driven"><output>{displayValue(field)}</output>
            {driver && <button type="button" onClick={() => choose(driver)}>{driver.name}</button>}</div>
        </div>;
      })}
      {failure?.name === instance.name && <p role="alert" className="instance-error">{failure.message}</p>}
      </div>}
    </div>;
  }

  return <div className="instance-configuration">
    {loops.map(loop => {
      const groups = byLoop.get(loop.id);
      return <section className="instance-loop" key={loop.id} aria-label={loop.label}>
        <h3>{loop.label}</h3>
        {!groups ? <p className="instance-empty">No instances generated.</p> : Array.from(groups, ([parent, group]) => (
          <div className={parent ? 'instance-parent' : undefined} key={parent || 'root'}>
            {parent && <h4>{parent}</h4>}
            {group.map(instanceEntry)}
          </div>
        ))}
      </section>;
    })}
  </div>;
}
