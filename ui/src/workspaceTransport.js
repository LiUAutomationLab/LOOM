// Restore shared derived values after transport; no evaluation or source edits.
export function hydrateWorkspace(value, delta, held = 0) {
  if(value?.mt_transport!=='shared-workspace-v1')return value;
  const root=value.value;
  for(const [destination,source] of value.refs){
    const item=source.reduce((current,key)=>current[key],root);
    const parent=destination.slice(0,-1).reduce((current,key)=>current[key],root);
    Object.defineProperty(parent,destination.at(-1),{value:item,writable:true,enumerable:true,configurable:true});
  }
  if(value.delta&&delta)restoreHeld(root,value.delta,delta,held);
  return placeInstances(root);
}

// A shown solid that is a moved copy of another comes as the unmoved mesh's vertices (one list for every copy) and 'instance' {mesh, m: the
// rows of a 3 x 4 matrix} (mtstudio/studio/studio_transport.py place_instances). Each such row is put back as a row like any other: `vertices`
// in world coordinates, worked out from the matrix when first read, and `localVertices`, the shared list (sceneGeometry.js builds the body
// from it without making the world list). The held records (restoreHeld) stay as they were sent.
export function placeInstances(root) {
  const done=new Map();
  for(const holder of [root, root?.geometry, root?.workspace, root?.workspace?.geometry]){
    const meshes=holder?.wireframe?.meshes;
    if(!Array.isArray(meshes))continue;
    for(let index=0;index<meshes.length;index+=1){
      const row=meshes[index];
      if(!row?.instance||!Array.isArray(row.vertices)||Object.prototype.hasOwnProperty.call(row,'localVertices'))continue;
      if(!done.has(row))done.set(row,instanceRow(row));
      meshes[index]=done.get(row);
    }
  }
  return root;
}
export function instanceRow(row) {
  const out={...row}, local=row.vertices, m=row.instance.m;
  let world=null;
  Object.defineProperty(out,'localVertices',{value:local,enumerable:false,writable:false,configurable:true});
  Object.defineProperty(out,'vertices',{enumerable:true,configurable:true,
    get(){ if(!world)world=placedVertices(local,m); return world; },
    set(value){ Object.defineProperty(out,'vertices',{value,writable:true,enumerable:true,configurable:true}); }});
  return out;
}
export function placedVertices(local, m) {
  const out=new Array(local.length);
  for(let index=0;index<local.length;index+=1){
    const [x,y,z]=local[index];
    out[index]=[m[0]*x+m[1]*y+m[2]*z+m[3],m[4]*x+m[5]*y+m[6]*z+m[7],m[8]*x+m[9]*y+m[10]*z+m[11]];
  }
  return out;
}

// Records the server left out because this browser said it holds them (see mtstudio/studio/studio_delta.py). `delta` is the browser's memory
// (see createDelta), `held` the replies the request named: heldReplies(delta) taken when it was sent (a number, the one reply it named, is read
// as before). A record that is not there is a DeltaMiss: the caller asks again for the whole reply.
export class DeltaMiss extends Error {}
const KEEP_REPLIES = 4;   // the same number the server remembers
// A very large model is kept once, not four times: Chrome stops a page at about 4 GB, and a gas turbine got there at its second change (the undo
// steps and old renders kept copies too: modelSignature.js, keptCallbacks.js). Counted in vertices and triangles, about 50 bytes each; a bicycle or a road bike has about a million.
export const KEEP_ROWS = 6_000_000;
export function createDelta() {
  const id = (globalThis.crypto?.randomUUID?.() || String(Math.random()).slice(2) + Date.now()).replace(/[^a-zA-Z0-9-]/g, '').slice(0, 40);
  return { id, last: 0, replies: new Map() };
}
// The last reply read, then the others this browser keeps: the server leaves out a record that is in any of them.
export const deltaHeader = delta => [delta.id, delta.last, ...[...delta.replies.keys()].filter(gen => gen !== delta.last)].join('.');
// The replies a request names (as deltaHeader), held as they are when it is sent: one let go while the request is on its way still resolves it.
export const heldReplies = delta => [...delta.replies.values()];
export function forgetDelta(delta) { delta.last = 0; delta.replies.clear(); }
// An entry's names, whole or as the ones that differ from the same list in a held reply ('base', 'changed'; 'same_extra': its origins too).
function entryNames(entry, replies) {
  if(entry.base==null)return {fps:entry.fps,extra:entry.extra};
  const base=replies.find(reply=>reply.gen===entry.base)?.lists?.get((entry.base_path||entry.path).join('.'));   // base_path: the same list at the wireframe's other place
  if(!base)throw new DeltaMiss('delta base '+entry.base+' '+entry.path.join('.'));
  const fps=Array.isArray(base.fps)?[...base.fps]:{...base.fps};
  for(const [key,fp] of Object.entries(entry.changed||{}))fps[Array.isArray(fps)?Number(key):key]=fp;
  return {fps,extra:entry.same_extra?base.extra:entry.extra};
}
// A copy of a held record with the new values put in: 'v' {key: value}, 'd' {key: a patch of that value} (studio_delta._patch). The
// keys stay in the held record's order, which the server checked is the new record's; what did not change is the held value itself.
function patched(base, change) {
  const out=Array.isArray(base)?base.slice():{...base};
  const put=(key,value)=>{ if(Array.isArray(out))out[Number(key)]=value; else Object.defineProperty(out,key,{value,writable:true,enumerable:true,configurable:true}); };
  for(const [key,value] of Object.entries(change.v||{}))put(key,value);
  for(const [key,deeper] of Object.entries(change.d||{})){
    const was=Array.isArray(base)?base[Number(key)]:base[key];
    if(was==null||typeof was!=='object')throw new DeltaMiss('delta patch field '+key);
    put(key,patched(was,deeper));
  }
  return out;
}
// A moved solid's vertices from those of the solid it moved from: shifted by t, or put through the rows of the 3x4 matrix m, in float64
// and in this order, then rounded to 1/s (floor, up from a half, a zero keeping the sign); 'fix' gives the vertices that do not come
// out so. The server worked the same numbers out (studio_delta._as_browser) and sends this only when they are the solid's own, bit for bit.
export function movedVertices(held, {t, m, s, fix}) {
  const out=new Array(held.length);
  const round=value=>{ if(!s)return value; const scaled=value*s; let whole=Math.floor(scaled); whole=whole+(scaled-whole>=0.5?1:0); if(whole===0)whole=(scaled<0||Object.is(scaled,-0))?-0:0; return whole/s; };
  for(let index=0;index<held.length;index+=1){
    const given=fix?.[index];
    if(given){ out[index]=given; continue; }
    const [x,y,z]=held[index];
    out[index]=t?[round(x+t[0]),round(y+t[1]),round(z+t[2])]
      :[round(m[0]*x+m[1]*y+m[2]*z+m[3]),round(m[4]*x+m[5]*y+m[6]*z+m[7]),round(m[8]*x+m[9]*y+m[10]*z+m[11])];
  }
  return out;
}
function restoreHeld(root, section, delta, held) {
  const replies = typeof held === 'number' ? [delta.replies.get(held)].filter(Boolean) : held || [];
  const now = new Map(), merged = new Map(), lists = new Map();
  now.gen = section.gen; now.lists = lists;      // the names of each list, by place: a later reply may send only those that differ
  // A record sent once is left out where it comes again in the same reply: it is in `now` by then (the lists are read in order).
  const find = fp => { const here=now.get(fp); if(here!==undefined)return here; for(const reply of replies){ const item=reply.get(fp); if(item!==undefined)return item; } };
  // Lists come in order: a list inside a record (a changed trace call's solids) after the list that holds the record, so the record is in place.
  for(const entry of section.lists){
    const {path,arrays,patch}=entry;
    const {fps,extra}=entryNames(entry,replies);
    lists.set(path.join('.'),{fps,extra});
    const list=path.reduce((current,key)=>current?.[key],root);   // a list (fps in step with it) or an object (fps by key)
    if(!list||typeof list!=='object')throw new DeltaMiss('delta list '+path.join('.'));
    if(Array.isArray(fps)&&(!Array.isArray(list)||list.length!==fps.length))throw new DeltaMiss('delta list '+path.join('.'));
    for(const key of Array.isArray(fps)?fps.keys():Object.keys(fps)){
      const fp=fps[key];
      if(fp==null)continue;
      if(list[key]===null){
        const change=patch?.[key];      // a changed record, sent as what differs from the version held at this place
        if(change){
          const base=find(change.from);
          if(base===undefined)throw new DeltaMiss('delta patch '+change.from);
          list[key]=patched(base,change);
        }else{
          const item=find(fp);
          if(item===undefined)throw new DeltaMiss('delta record '+fp);
          list[key]=item;
        }
      }
      const taken=arrays?.[key];
      if(taken){                       // a sent record's vertex or triangle list a held record has (a moved solid keeps its triangles)
        for(const [field,holderFp] of Object.entries(taken)){
          if(list[key][field]!=null)continue;
          const moved=typeof holderFp==='object'?holderFp:null;   // or has moved: {from, m, s, fix} (movedVertices)
          const holder=find(moved?moved.from:holderFp);
          if(holder?.[field]==null)throw new DeltaMiss('delta array '+(moved?moved.from:holderFp));
          list[key][field]=moved?movedVertices(holder[field],moved):holder[field];
        }
      }
      now.set(fp,list[key]);           // kept as it is named: without what 'extra' adds
      const added=extra?.[key];
      if(added){                       // parameter origins (/evaluate) go into a copy of the record, so the one kept stays as named
        const record=list[key];
        if(!merged.has(record))merged.set(record,{...record,provenance:{...record.provenance,...added}});
        list[key]=merged.get(record);
      }
    }
  }
  delta.replies.set(section.gen,now);
  delta.last=section.gen;
  while(delta.replies.size>KEEP_REPLIES)delta.replies.delete(delta.replies.keys().next().value);
  dropLargeReplies(delta);
}
// The oldest replies go until what the kept ones hold together is small enough; the last one always stays. A list that several share counts
// once. The next request names only what is left (deltaHeader), so the server sends whatever this browser let go.
export function dropLargeReplies(delta, most = KEEP_ROWS) {
  const seen=new Set(), kept=[...delta.replies].reverse();
  let rows=0, room=true;
  kept.forEach(([gen,reply],index)=>{
    if(room)for(const record of reply.values())for(const list of [record?.vertices,record?.triangles]){
      if(Array.isArray(list)&&!seen.has(list)){ seen.add(list); rows+=list.length; }
    }
    if(index&&rows>most)room=false;
    if(!room)delta.replies.delete(gen);
  });
}
