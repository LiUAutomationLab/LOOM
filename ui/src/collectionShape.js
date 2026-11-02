// Inspect evaluated values only. Shape badges never change matching or data.
export function collectionShape(value) {
  if(!Array.isArray(value))return null;
  const children=value.map(collectionShape);
  const first=children[0];
  const ragged=children.some(c=>JSON.stringify(c?.dimensions)!==JSON.stringify(first?.dimensions) || c?.ragged);
  return {dimensions:[value.length,...(!ragged && first ? first.dimensions : [])],
    ragged:Boolean(ragged),items:children.reduce((sum,c)=>sum+(c?c.items:1),0)};
}
export function collectionSummary(value) {
  const shape=collectionShape(value);
  if(!shape)return '';
  return shape.ragged?`${value.length} rows · ragged · ${shape.items} items`
    :shape.dimensions.length>1?`${shape.dimensions.join(' × ')} · ${shape.items} items`:`${value.length} ordered items`;
}
export function shortType(type) {
  return type.startsWith('List<')?shortType(type.slice(5,-1))+'[]':type;
}

export function sourceItemSummary(value) {
  if(Array.isArray(value))return value.length<=4 && value.every(v=>['number','boolean','string'].includes(typeof v))
    ?JSON.stringify(value):collectionSummary(value);
  return value && typeof value==='object'?'structured value':String(value);
}
