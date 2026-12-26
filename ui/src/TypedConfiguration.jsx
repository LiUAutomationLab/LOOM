import React, { useEffect, useRef, useState } from 'react';
import MtTextArea from './MtTextArea.jsx';
import { useDisplayUnits } from './documentSettings.js';
import { DEFAULT_NAME_WIDTH, ghostFits, groupParameters, isFormula, isRowParameter, readNameWidth, saveNameWidth, validateDraft, widthFromPointer } from './inspectorColumns.js';
import { t } from './i18n/index.js';
import { reveal } from './reveal.js';

function Field({value,label,disabled,holding=false,onCommit,number=false,min,max,integer=false,row=false,onDraft,invalid=false,describedBy,title,onClick}) {
  // row: the one-line Inspector box. It stays focusable while an edit is applied (read-only, not disabled), Enter applies without leaving the
  // box, and the draft is reported so the row can say what is allowed.
  const [draft,setDraft]=useState(String(value ?? ''));
  const cancelled=useRef(false);
  useEffect(()=>{if(holding)return;setDraft(String(value ?? ''));onDraft?.(String(value ?? ''));},[value,holding]);   // holding: edits are still being applied, so the box keeps what was typed instead of jumping back to an older answer
  const commit=()=>{if(draft!==String(value ?? '')) onCommit(draft);};
  const change=text=>{setDraft(text);onDraft?.(text);};
  return <input aria-label={label} value={draft} type={number?'number':'text'} min={min} max={max} step={integer?1:'any'} title={title} aria-invalid={invalid||undefined} aria-describedby={describedBy}
    disabled={row?undefined:disabled} readOnly={row?disabled:undefined} aria-busy={row&&disabled?true:undefined} onClick={onClick}
    onChange={e=>change(e.target.value)} onBlur={()=>{if(cancelled.current){cancelled.current=false;return;}if(!disabled)commit();}}
    onKeyDown={e=>{if(e.key==='Enter'&&e.shiftKey)return;if(e.key==='Enter'){if(row){e.preventDefault();if(!disabled)commit();}else e.currentTarget.blur();} if(e.key==='Escape'){cancelled.current=true;change(String(value ?? ''));e.currentTarget.blur();}}} />;
}

// A length parameter shown in the document's units (Browser > Document Settings > Units) instead of the unit its model was written in: the number, its range and
// the unit label are converted for display, and what is typed is sent back in that same unit, so the MT keeps the right value whichever unit the box shows.
const LENGTH_M={m:1,mm:0.001,cm:0.01,in:0.0254,ft:0.3048};
const nice=value=>Number(value.toPrecision(7));
export function inDisplayUnits(parameter,units){
  const from=LENGTH_M[parameter?.unit],to=LENGTH_M[units];
  if(!from||!to||parameter.unit===units||parameter.type==='Integer')return parameter;
  const k=from/to,scale=value=>typeof value==='number'?nice(value*k):value;
  return {...parameter,unit:units,number:scale(parameter.number),minimum:scale(parameter.minimum),maximum:scale(parameter.maximum)};
}

export function ParameterControl({parameter:original,onEdit:onEditOriginal,locked=false,compact=false,focusRow=null,row=false}) {
  const {units}=useDisplayUnits(),parameter=inDisplayUnits(original,units),onEdit=onEditOriginal&&((_shown,change)=>onEditOriginal(original,change));
  const [expression,setExpression]=useState(parameter.expression || ''),[error,setError]=useState(''),[busy,setBusy]=useState(false),[newRow,setNewRow]=useState(''),[more,setMore]=useState(false),[draftText,setDraftText]=useState(String(parameter.number ?? '')),[boxWidth,setBoxWidth]=useState(200);
  const inflight=useRef(0),boxRef=useRef(null),extraRef=useRef(null),focusExtra=useRef(false);
  useEffect(()=>{const box=boxRef.current;if(!box||typeof ResizeObserver==='undefined')return undefined;const watch=new ResizeObserver(()=>setBoxWidth(box.clientWidth));watch.observe(box);setBoxWidth(box.clientWidth);return ()=>watch.disconnect();},[]);
  useEffect(()=>{if(more&&focusExtra.current){focusExtra.current=false;extraRef.current?.querySelector('textarea')?.focus();}},[more]);
  useEffect(()=>{setExpression(parameter.expression || '');setError('');},[parameter.expression,parameter.name]);
  const errorRow=useRef(null);
  useEffect(()=>{if(error)reveal(errorRow.current,{block:'nearest'});},[error]);   // a card low in the panel must not leave its error under the status bar
  const apply=async (expression,extra={})=>{
    inflight.current++;setBusy(true);setError('');   // the box stays editable: a newer value replaces one still waiting, and only the newest is applied after the running one
    try{await onEdit(parameter,{expression,...extra});setNewRow('');}
    catch(failure){setError(failure.message);}
    finally{inflight.current--;if(!inflight.current)setBusy(false);}
  };
  const disabled=locked || parameter.symbolic || parameter.readonly || !onEdit;
  const label=parameter.name, rows=parameter.rows || [], record=parameter.editor==='record';
  const advanced = (<details className="parameter-advanced" open={row?true:parameter.editor==='expression'||parameter.required?true:undefined}><summary>{t('MT expression and binding')}</summary>
        <MtTextArea aria-label={'Configuration '+label} value={expression} onChange={e=>setExpression(e.target.value)} disabled={row?undefined:disabled} readOnly={row?disabled:undefined} spellCheck={false}
          onKeyDown={e=>{if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)&&!disabled&&expression!==parameter.expression){e.preventDefault();apply(expression);}else if(e.key==='Escape'&&row){e.stopPropagation();setExpression(parameter.expression || '');setMore(false);requestAnimationFrame(()=>boxRef.current?.querySelector('input')?.focus());}}} />
        <button type="button" disabled={disabled||expression===parameter.expression} onClick={()=>apply(expression)}>{t('Apply {label} to MT draft', { label: label })}</button>
        {!parameter.required && !parameter.node_id && <button type="button" disabled={disabled} onClick={()=>apply('')}>{parameter.optional ? t('Remove configured default for') : t('Require caller binding for')} {label}</button>}
      </details>);
  if (row && isRowParameter(parameter)) {   // one line: the name with its ƒx pill, a thin rule, the value; the range shows inside the box while it is hovered or typed in
    const boolean = parameter.editor==='boolean', bound = isFormula(parameter.expression), integer = parameter.type==='Integer';
    const info = validateDraft({draft:draftText,min:parameter.minimum,max:parameter.maximum,unit:parameter.unit,integer});
    const ghost = info.ghost, fits = ghostFits(boxWidth,draftText,ghost), invalid = !boolean&&!bound&&!info.ok;
    const hintId = 'tc-hint-'+label;
    const toggle = withFocus=>{focusExtra.current=Boolean(withFocus);setMore(value=>!value);};
    const fxTitle = more ? 'Close MT expression and binding' : bound ? 'Driven by expression '+parameter.expression+' · open to edit' : 'MT expression and binding (Shift+Enter)';
    return <div className={'tc-row nodrag nopan'+(more?' tc-open':'')+(bound?' tc-bound':'')+(invalid?' tc-invalid':'')+(busy?' tc-busy':'')} onKeyDown={e=>{if(e.key==='Enter'&&e.shiftKey&&e.target.tagName!=='TEXTAREA'){e.preventDefault();toggle(true);}}}>
      <div className="tc-name" title={label+' · '+parameter.type+(parameter.binding_label?' · Source: '+parameter.binding_label:'')}><span className="tc-label">{label}</span>
        <button type="button" className="tc-fx" tabIndex={-1} aria-expanded={more} aria-label={(more?'Close':'Open')+' MT expression and binding of '+label} title={fxTitle} onClick={()=>toggle(true)}>ƒx</button></div>
      <div className="tc-value">
        {boolean ? <select aria-label={'Parameter '+label} value={String(parameter.boolean)} disabled={disabled} onChange={e=>apply(e.target.value)}><option value="true">{t('True')}</option><option value="false">{t('False')}</option></select>
          : <><div className={'tc-bw'+(fits?'':' tc-tight')} ref={boxRef}>
            <Field holding={busy} row label={'Parameter '+label} value={parameter.number} number integer={integer} min={parameter.minimum} max={parameter.maximum} disabled={disabled||bound}
              invalid={invalid} describedBy={invalid&&!fits?hintId:undefined} onDraft={text=>{setDraftText(text);setError('');}} title={bound?'Driven by '+parameter.expression+' · click to edit the expression':info.msg||undefined}
              onClick={bound?()=>toggle(true):undefined}
              onCommit={value=>{const check=validateDraft({draft:value,min:parameter.minimum,max:parameter.maximum,unit:parameter.unit,integer});if(!check.ok){setError('Not applied: '+check.msg.charAt(0).toLowerCase()+check.msg.slice(1));return;}apply(value+(parameter.unit?' '+parameter.unit:''));}} />
            {!bound && ghost && <span className={'tc-ghost'+(invalid?' tc-ghost-bad':'')} aria-hidden="true">{ghost}</span>}</div>
            <span className="tc-unit">{parameter.unit}</span></>}
      </div>
      {invalid && !fits && <div className="tc-line tc-line-bad" id={hintId} role="status">{info.msg}</div>}
      {more && <div className="tc-extra" ref={extraRef}>{parameter.binding_label && <small className="parameter-origin">{t('Source: {binding_label}', { binding_label: parameter.binding_label })}</small>}
        {bound && <div className="tc-driven">{t('Driven by')} <code>{parameter.expression}</code><button type="button" disabled={disabled} onClick={()=>apply(String(parameter.number)+(parameter.unit?' '+parameter.unit:''))}>{t('Use value instead')}</button></div>}
        {advanced}</div>}
      {busy&&<small className="parameter-feedback tc-note tc-applying" role="status">{t('Applying…')}</small>}{error&&<p ref={errorRow} className="parameter-feedback parameter-error tc-note" role="alert">{error}</p>}
    </div>;
  }
  return <section className={'typed-configuration-parameter nodrag nopan'+(compact?' parameter-compact':'')}>
    <div className="parameter-heading"><strong>{label}</strong><code>{parameter.type}</code></div>
    {parameter.binding_label && <small className="parameter-origin">{t('Source: {binding_label}', { binding_label: parameter.binding_label })}</small>}
    {parameter.symbolic ? <p>{t('Bind type arguments at an MT instance to configure this input.')}</p> : parameter.readonly ? <p>{t('Driven by an upstream connection or expression. Edit its source binding.')}</p> : <>
      {parameter.required && <small>{t('Required caller binding')}</small>}
      {parameter.optional && !parameter.expression && <small>{t('Optional caller binding · no default')}</small>}
      {parameter.editor==='boolean' && !parameter.required ? <select aria-label={'Parameter '+label} value={String(parameter.boolean)} disabled={disabled} onChange={e=>apply(e.target.value)}><option value="true">{t('True')}</option><option value="false">{t('False')}</option></select> : parameter.editor==='number' && !parameter.required && parameter.number !== undefined ? <div className="parameter-number">
        <Field holding={busy} label={'Parameter '+label} value={parameter.number} number integer={parameter.type==='Integer'} min={parameter.minimum} max={parameter.maximum} disabled={disabled}
          onCommit={value=>apply(value+(parameter.unit?' '+parameter.unit:''))} title={parameter.minimum!==undefined?'allowed: '+parameter.minimum+' to '+parameter.maximum+' '+(parameter.unit||''):undefined} /><span>{parameter.unit}</span>
      </div> : parameter.editor==='method' ? <select aria-label={'Configuration '+label} value={expression} disabled={disabled} onChange={e=>apply(e.target.value)}>
        <option value="">{t('Required caller binding')}</option>{parameter.options.map(option=><option value={option.value} key={option.value}>{option.label}</option>)}
      </select> : ['record','records'].includes(parameter.editor) ? <>
        <div className="parameter-table-scroll"><table className="parameter-record-table"><caption>{record?t('Record'):rows.length+' ordered records'}{focusRow!==null?' · selected row '+focusRow:''}</caption>
          <thead><tr>{!record&&<th>{t('Row')}</th>}{parameter.fields.map(field=><th key={field.name}>{field.name}<small>{field.type}</small></th>)}{!record&&<th>{t('Order')}</th>}</tr></thead>
          <tbody>{rows.map((row,index)=>focusRow!==null&&focusRow!==index?null:<tr key={index} className={focusRow===index?'parameter-selected-row':''}>
            {!record&&<th>{t('Row {index}', { index: index })}</th>}{parameter.fields.map(field=><td key={field.name}><span className="parameter-cell-label">{field.name} · {field.type}</span>{parameter.driven_fields?.[index]?.includes(field.name)&&<small>{t('Driven expression')}</small>}<Field holding={busy} label={label+' row '+index+' '+field.name} value={row[field.name]} disabled={disabled||parameter.driven_fields?.[index]?.includes(field.name)}
              onCommit={value=>apply(value,{path:record?[field.name]:[index,field.name]})}/></td>)}
            {!record&&<td className="parameter-row-actions"><button type="button" aria-label={'Move '+label+' row '+index+' up'} disabled={disabled||index===0} onClick={()=>apply('',{path:[index],action:'up'})}>↑</button><button type="button" aria-label={'Move '+label+' row '+index+' down'} disabled={disabled||index===rows.length-1} onClick={()=>apply('',{path:[index],action:'down'})}>↓</button><button type="button" aria-label={'Remove '+label+' row '+index} disabled={disabled} onClick={()=>apply('',{path:[index],action:'remove'})}>{t('Remove')}</button></td>}
          </tr>)}</tbody></table></div>
        {!record&&<details><summary>{t('Add record')}</summary><MtTextArea aria-label={'New '+label+' record'} placeholder={t('One explicit MT record, including units')} value={newRow} onChange={e=>setNewRow(e.target.value)} disabled={disabled}/><button type="button" disabled={disabled||!newRow.trim()} onClick={()=>apply(newRow,{path:[],action:'append'})}>{t('Add record to {label}', { label: label })}</button></details>}
      </> : null}
      {advanced}
    </>}
    {busy&&<small className="parameter-feedback tc-applying" role="status">{t('Applying…')}</small>}{error&&<p ref={errorRow} className="parameter-feedback parameter-error" role="alert">{error}</p>}
  </section>;
}

export default function TypedConfiguration({parameters,onEdit,locked=false,focusRows={}}) {
  // One shared name column for every one-line parameter; the thin rule between names and values is a handle (drag it, double-click to reset).
  const [nameWidth,setNameWidth]=useState(()=>readNameWidth(globalThis.localStorage));
  const drag=useRef(null);
  const move=event=>{if(!drag.current)return;const box=drag.current.getBoundingClientRect();setNameWidth(widthFromPointer(event.clientX,box.left,box.width));};
  const stop=()=>{if(!drag.current)return;drag.current.classList.remove('tc-dragging');drag.current=null;setNameWidth(width=>{saveNameWidth(globalThis.localStorage,width);return width;});};
  const groups=groupParameters(parameters);
  return <div className="typed-configuration" aria-label={t('Typed MT configuration')} style={{'--tc-name':nameWidth+'%'}}>
    {groups.map((group,index)=>group.rows
      ? <div className="tc-group" key={'g'+index}>
        {group.rows.map(parameter=><ParameterControl key={parameter.name} {...{parameter,onEdit,locked}} row focusRow={focusRows[parameter.name] ?? null}/>)}
        <div className="tc-grip" role="separator" aria-orientation="vertical" aria-label={t('Drag to resize the name column')} title={t('Drag to move the line. Double-click to reset.')}
          onPointerDown={event=>{drag.current=event.currentTarget.parentElement;drag.current.classList.add('tc-dragging');event.currentTarget.setPointerCapture(event.pointerId);}}
          onPointerMove={move} onPointerUp={stop} onPointerCancel={stop}
          onDoubleClick={()=>{setNameWidth(DEFAULT_NAME_WIDTH);saveNameWidth(globalThis.localStorage,DEFAULT_NAME_WIDTH);}} />
      </div>
      : <ParameterControl key={group.card.name} {...{parameter:group.card,onEdit,locked}} focusRow={focusRows[group.card.name] ?? null}/>)}
  </div>;
}
