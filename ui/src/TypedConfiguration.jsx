import React, { useEffect, useRef, useState } from 'react';

function Field({value,label,disabled,onCommit,number=false,min,max,integer=false}) {
  const [draft,setDraft]=useState(String(value ?? ''));
  const cancelled=useRef(false);
  useEffect(()=>setDraft(String(value ?? '')),[value]);
  const commit=()=>{if(draft!==String(value ?? '')) onCommit(draft);};
  return <input aria-label={label} value={draft} type={number?'number':'text'} min={min} max={max} step={integer?1:'any'} disabled={disabled}
    onChange={e=>setDraft(e.target.value)} onBlur={()=>{if(cancelled.current){cancelled.current=false;return;}commit();}} onKeyDown={e=>{if(e.key==='Enter') e.currentTarget.blur(); if(e.key==='Escape'){cancelled.current=true;setDraft(String(value ?? ''));e.currentTarget.blur();}}} />;
}

function ChoiceField({choices,value,label,disabled,onChange}) {
  return <select aria-label={label} value={value || ''} disabled={disabled} onChange={e=>onChange(e.target.value)}>
    {(!value || !choices.some(choice=>choice.value===value)) && <option value={value || ''} disabled>{value || 'Choose…'}</option>}
    {choices.map(choice=><option key={choice.value} value={choice.value}>{choice.label}</option>)}
  </select>;
}

export function ParameterControl({parameter,onEdit,locked=false,compact=false,focusRow=null}) {
  const [expression,setExpression]=useState(parameter.expression || ''),[error,setError]=useState(''),[busy,setBusy]=useState(false),[newRow,setNewRow]=useState('');
  const [newFields,setNewFields]=useState({});
  useEffect(()=>{setExpression(parameter.expression || '');setError('');setNewFields({});},[parameter.expression,parameter.name]);
  const apply=async (expression,extra={})=>{
    if(busy)return;
    setBusy(true);setError('');
    try{await onEdit(parameter,{expression,...extra});setNewRow('');setNewFields({});}
    catch(failure){setError(failure.message);}
    finally{setBusy(false);}
  };
  const disabled=locked || busy || parameter.symbolic || parameter.readonly || !onEdit;
  const label=parameter.name, rows=parameter.rows || [], record=parameter.editor==='record';
  const addFields=parameter.fields?.some(field=>field.choices) ? parameter.fields : null;
  const addValues=addFields?.map(field=>[field,newFields[field.name] ?? (field.choices ? '' : rows.at(-1)?.[field.name] || '')]);
  return <section className={'typed-configuration-parameter nodrag nopan'+(compact?' parameter-compact':'')}>
    <div className="parameter-heading"><strong>{label}</strong><code>{parameter.type}</code></div>
    {parameter.binding_label && <small className="parameter-origin">Source: {parameter.binding_label}</small>}
    {parameter.symbolic ? <p>Bind type arguments at an MT instance to configure this input.</p> : parameter.readonly ? <p>Driven by an upstream connection or expression. Edit its source binding.</p> : <>
      {parameter.required && <small>Required caller binding</small>}
      {parameter.optional && !parameter.expression && <small>Optional caller binding · no default</small>}
      {parameter.editor==='boolean' && !parameter.required ? <select aria-label={'Parameter '+label} value={String(parameter.boolean)} disabled={disabled} onChange={e=>apply(e.target.value)}><option value="true">True</option><option value="false">False</option></select> : parameter.editor==='number' && !parameter.required && parameter.number !== undefined ? <div className="parameter-number">
        <Field label={'Parameter '+label} value={parameter.number} number integer={parameter.type==='Integer'} min={parameter.minimum} max={parameter.maximum} disabled={disabled}
          onCommit={value=>apply(value+(parameter.unit?' '+parameter.unit:''))} /><span>{parameter.unit}</span>
        {parameter.minimum!==undefined && <small>{parameter.minimum} … {parameter.maximum} {parameter.unit}</small>}
      </div> : ['method','choice'].includes(parameter.editor) ? <select aria-label={'Configuration '+label} value={expression} disabled={disabled} onChange={e=>apply(e.target.value)}>
        <option value="">Required caller binding</option>{parameter.options.map(option=><option value={option.value} key={option.value}>{option.label}</option>)}
      </select> : ['record','records'].includes(parameter.editor) ? <>
        <div className="parameter-table-scroll"><table className="parameter-record-table"><caption>{record?'Record':rows.length+' ordered records'}{focusRow!==null?' · selected row '+focusRow:''}</caption>
          <thead><tr>{!record&&<th>Row</th>}{parameter.fields.map(field=><th key={field.name}>{field.name}<small>{field.type}</small></th>)}{!record&&<th>Order</th>}</tr></thead>
          <tbody>{rows.map((row,index)=>focusRow!==null&&focusRow!==index?null:<tr key={index} className={focusRow===index?'parameter-selected-row':''}>
            {!record&&<th>Row {index}</th>}{parameter.fields.map(field=>{
              const fieldLabel=label+' row '+index+' '+field.name;
              const driven=parameter.driven_fields?.[index]?.includes(field.name);
              const edit=value=>apply(value,{path:record?[field.name]:[index,field.name]});
              return <td key={field.name}><span className="parameter-cell-label">{field.name} · {field.type}</span>
                {driven&&<small>Driven expression</small>}
                {field.choices && !driven
                  ? <ChoiceField choices={field.choices} label={fieldLabel} value={row[field.name]} disabled={disabled} onChange={edit}/>
                  : <Field label={fieldLabel} value={row[field.name]} disabled={disabled||driven} onCommit={edit}/>}
              </td>;
            })}
            {!record&&<td className="parameter-row-actions"><button type="button" aria-label={'Move '+label+' row '+index+' up'} disabled={disabled||index===0} onClick={()=>apply('',{path:[index],action:'up'})}>↑</button><button type="button" aria-label={'Move '+label+' row '+index+' down'} disabled={disabled||index===rows.length-1} onClick={()=>apply('',{path:[index],action:'down'})}>↓</button><button type="button" aria-label={'Remove '+label+' row '+index} disabled={disabled} onClick={()=>apply('',{path:[index],action:'remove'})}>Remove</button></td>}
          </tr>)}</tbody></table></div>
        {!record&&<details><summary>Add record</summary>{addValues ? <>
          {addValues.map(([field,value])=>{
            const fieldLabel='New '+label+' '+field.name;
            const edit=next=>setNewFields(previous=>({...previous,[field.name]:next}));
            return <label className="parameter-new-field" key={field.name}><span>{field.name} · {field.type}</span>
              {field.choices ? <ChoiceField choices={field.choices}
                label={fieldLabel} value={value} disabled={disabled} onChange={edit}/>
                : <input aria-label={fieldLabel} value={value} disabled={disabled} onChange={e=>edit(e.target.value)}/>}
            </label>;
          })}
          <button type="button" disabled={disabled||addValues.some(([,value])=>!value.trim())}
            onClick={()=>apply('{'+addValues.map(([field,value])=>field.name+': '+value).join(', ')+'}',{path:[],action:'append'})}>Add record to {label}</button>
        </> : <>
          <textarea aria-label={'New '+label+' record'} placeholder="One explicit MT record, including units" value={newRow} onChange={e=>setNewRow(e.target.value)} disabled={disabled}/>
          <button type="button" disabled={disabled||!newRow.trim()} onClick={()=>apply(newRow,{path:[],action:'append'})}>Add record to {label}</button>
        </>}</details>}
      </> : null}
      <details className="parameter-advanced" open={parameter.editor==='expression'||parameter.required?true:undefined}><summary>MT expression and binding</summary>
        <textarea aria-label={'Configuration '+label} value={expression} onChange={e=>setExpression(e.target.value)} disabled={disabled} spellCheck={false} />
        <button type="button" disabled={disabled||expression===parameter.expression} onClick={()=>apply(expression)}>Apply {label} to MT draft</button>
        {!parameter.required && !parameter.node_id && <button type="button" disabled={disabled} onClick={()=>apply('')}>{parameter.optional ? 'Remove configured default for' : 'Require caller binding for'} {label}</button>}
      </details>
    </>}
    {busy&&<small role="status">Updating MT…</small>}{error&&<p role="alert">{error}</p>}
  </section>;
}

export default function TypedConfiguration({parameters,onEdit,locked=false,focusRows={}}) {
  const grouped=parameters.some(p=>p.group);
  const groups=[...new Set(parameters.map(p=>p.group || 'Parameters'))];
  const control=parameter=><ParameterControl key={parameter.name} {...{parameter,onEdit,locked}} focusRow={focusRows[parameter.name] ?? null}/>;
  return <div className="typed-configuration" aria-label="Typed MT configuration">
    <p>Changes update the MT draft. Save the MT file to keep them.</p>
    {grouped ? groups.map((group,index)=><details className="configuration-group" key={group} open={index===0?true:undefined}>
      <summary>{group}</summary>{parameters.filter(p=>(p.group || 'Parameters')===group).map(control)}
    </details>) : parameters.map(control)}
  </div>;
}
