// Output visibility is a view projection; it never changes source or evaluation.
import {groupColours} from './browserColours.js';
export function previewOutputKey(row) {
  const p=row?.provenance;
  return p?.producer_method_instance_id && p.output_port ? `${p.producer_method_instance_id}:${p.output_port}` : null;
}

// A plane or sketch nothing uses yet is drawn by the server for the step that makes it (provenance.datum). It is no output of the file, so it is no group:
// counted as one, all such planes shared a row called 'plane' in the Browser that nothing could delete (the user, 2026-12-13).
export const isDatum=row=>Boolean(row?.provenance?.datum);
export const datumModules=wire=>new Set((wire?.curves || []).filter(isDatum).map(row=>String(row.provenance.instance_path).split('.')[1]));

export function previewOutputGroups(wire={}) {
  const groups=new Map();
  for(const kind of ['points','edges','curves','meshes']) for(const row of wire[kind] || []) {
    const key=isDatum(row)?null:previewOutputKey(row);if(!key)continue;
    if(!groups.has(key))groups.set(key,{key,instanceId:row.provenance.producer_method_instance_id,port:row.provenance.output_port,ids:new Set(),meshes:[]});
    groups.get(key).ids.add(row.id);
    if(kind==='meshes')groups.get(key).meshes.push(row);
  }
  const instances=new Set([...groups.values()].map(g=>g.instanceId));
  // colours/material: what the Browser shows next to a body (see browserColours.js); solids: how many of its items are solids (the Browser's body count)
  return [...groups.values()].map(({meshes,...g})=>({...g,...groupColours(meshes),count:g.ids.size,solids:meshes.length,label:instances.size>1?`${g.instanceId}.${g.port}`:g.port}));
}

export function filterPreviewOutputs(renderData,wire={},hidden=new Set(),ghost=new Set(),colours={}) {
  const groups=previewOutputGroups(wire);
  const tints=new Map(groups.filter(g=>colours[g.key]).flatMap(g=>[...g.ids].map(id=>[id,colours[g.key]])));   // a colour for this picture only (displayStates.js)
  const look=row=>tints.has(row.id)?{...row,color:tints.get(row.id)}:row;
  const hiddenIds=new Set(groups.filter(g=>hidden.has(g.key)).flatMap(g=>[...g.ids]));
  const reference=(wire?.meshes||[]).filter(row=>row.reference_only);   // a part for reference only is always drawn faded (AS-016)
  const ghostIds=ghost.size||reference.length?new Set([...groups.filter(g=>ghost.has(g.key)).flatMap(g=>[...g.ids]),...reference.map(row=>row.id)]):null;   // faded bodies: the mesh row is marked, the view draws it see-through
  return {...renderData,points:new Map([...renderData.points].filter(([id])=>!hiddenIds.has(id))),
    // Segment coordinates have already been resolved. Hiding a point's output
    // must not remove another output's connected line (e.g. frame rails).
    segments:renderData.segments.filter(row=>!hiddenIds.has(row.id)),
    meshes:(renderData.meshes || []).filter(row=>!hiddenIds.has(row.id)).map(row=>ghostIds&&ghostIds.has(row.id)?{...look(row),ghost:true}:look(row))};
}

export function sourcePreviewPayload({sourcePath,source,parameterValues,geometry,recipe}) {
  // MT is sufficient for source-backed previews. Do not post native meshes or
  // duplicate derived traces back to the server when changing a parameter.
  // Nor the parameter values: the source states its own defaults, and the values the view holds are those of the build it shows,
  // which is the previous text while an edit is on its way (a changed parameter's old value made /evaluate build the model again).
  const sourced=Boolean(source?.trim());
  return {source_path:sourcePath,source,...(sourced ? {} : {parameter_values:parameterValues}),
    ...(!sourced ? {...(geometry?{geometry}:{}),...(recipe?{recipe}:{})} : {})};
}

export function acceptedSourcePreview({workspace,sourcePath,source,geometry,recipe}) {
  // Reuse only the exact accepted draft, never geometry from another source,
  // an uncompiled edit, or a separately edited legacy recipe/parameter set.
  if(!workspace || workspace.entry?.source_path!==sourcePath || workspace.source!==source ||
      workspace.geometry!==geometry || workspace.recipe!==recipe)return null;
  const wireframe=workspace.wireframe || geometry?.wireframe;
  return wireframe?{wireframe,warnings:workspace.warnings || [],basis:'MT source',
    ...(workspace.module_states?{module_states:workspace.module_states}:{}),
    ...(workspace.module_blocked_by?{module_blocked_by:workspace.module_blocked_by}:{}),
    ...(workspace.module_timings?{module_timings:workspace.module_timings}:{}),
    ...(workspace.module_reused?{module_reused:workspace.module_reused}:{})}:null;   // build time per module, for the Code view
}

// The model as it last built, for a text that does not build: the workspace keeps its last accepted reply, with the text it came from.
// Broken code then leaves the 3D view as it was, in place or opened again from the Code view (2026-12-13: it went empty while the status
// bar said the last valid model was shown). Null when this file has not built yet.
export function lastBuiltPreview({workspace,sourcePath}) {
  return workspace?.source?acceptedSourcePreview({workspace,sourcePath,source:workspace.source,geometry:workspace.geometry,recipe:workspace.recipe}):null;
}

// The /edit replies on their way, by model path and text. The editor (useModelEditing) names each one it sends, with a promise that
// says whether it gave the reply to the view (onSourceWorkspace); the 3D view then takes its model from that reply (acceptedSourcePreview),
// so its own /evaluate of the same text, scheduled 150 ms after the change, would only be thrown away (a second 0.5 MB reply for a
// bicycle, read and hydrated while the view waits). The view waits for that promise instead and asks only when the reply was not given
// to it: the request failed, a newer change replaced it, or it carried no model.
// A reply that was given stays named a little longer (KEEP_GIVEN_MS): the view shows it a render later, and a scheduled /evaluate that
// comes due in between must still find it.
const editReplies=new Map(),KEEP_GIVEN_MS=2000;
const editKey=(sourcePath,source)=>`${sourcePath}\u0000${source}`;
export function expectEditReply(sourcePath,source,given){
  const key=editKey(sourcePath,source),entry=Promise.resolve(given).then(Boolean,()=>false);
  editReplies.set(key,entry);
  const forget=()=>{if(editReplies.get(key)===entry)editReplies.delete(key);};
  entry.then(wasGiven=>{if(wasGiven)setTimeout(forget,KEEP_GIVEN_MS);else forget();});
  return entry;
}
export const editReplyFor=(sourcePath,source)=>editReplies.get(editKey(sourcePath,source))||null;

// The view's /evaluate of a source-backed text, `ask()`: not sent when the /edit reply of the same text, on its way, is given to the view.
// Once it is given, the view renders it and its effect is cleaned up (`stillWanted()` turns false): that is waited for, a tick at a time
// (a large model takes a while to render). Should the view still want the text after HANDOFF_TICKS, it asks after all, as before.
const HANDOFF_TICKS=20,HANDOFF_TICK_MS=50;
export async function evaluateUnlessEdited({sourcePath,source,ask,stillWanted=()=>true}){
  const editing=source?.trim()?editReplyFor(sourcePath,source):null;
  if(editing&&await editing){
    for(let tick=0;tick<HANDOFF_TICKS&&stillWanted();tick++)await new Promise(resolve=>setTimeout(resolve,HANDOFF_TICK_MS));
  }
  return stillWanted()?ask():null;
}

export function projectSourcePayload({sourcePath,source,geometry,recipe,nodePositions}) {
  const {wireframe,...authoredGeometry}=geometry || {};
  return {source_path:sourcePath,source,geometry:authoredGeometry,recipe,
    ...(nodePositions!==undefined?{node_positions:nodePositions}:{})};
}
