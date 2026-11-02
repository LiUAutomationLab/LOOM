// Restore shared derived values after transport; no evaluation or source edits.
export function hydrateWorkspace(value) {
  if(value?.mt_transport!=='shared-workspace-v1')return value;
  const root=value.value;
  for(const [destination,source] of value.refs){
    const item=source.reduce((current,key)=>current[key],root);
    const parent=destination.slice(0,-1).reduce((current,key)=>current[key],root);
    Object.defineProperty(parent,destination.at(-1),{value:item,writable:true,enumerable:true,configurable:true});
  }
  return root;
}
