// A portal must not measure graph nodes before the destination CSS is ready.
export async function preparePopoutStyles(sourceDocument,targetDocument,popup) {
  const sheets=[...sourceDocument.querySelectorAll('link[rel="stylesheet"], style')];
  await Promise.all(sheets.map(sheet=>{
    // Reuse loaded same-origin CSS. A cloned link can remain unloaded when
    // adopted by an about:blank window, leaving its portal waiting forever.
    if(sheet.tagName==='LINK'){
      try{
        if(sheet.sheet){
          const style=targetDocument.createElement('style');
          style.textContent=[...sheet.sheet.cssRules].map(rule=>rule.cssText).join('\n');
          targetDocument.head.appendChild(style);
          return Promise.resolve();
        }
      }catch{/* Cross-origin stylesheets still load through their URL below. */}
    }
    const copy=sheet.cloneNode(true);
    if(sheet.tagName!=='LINK'){targetDocument.head.appendChild(copy);return Promise.resolve();}
    copy.href=sheet.href;
    return new Promise((resolve,reject)=>{
      copy.addEventListener('load',resolve,{once:true});
      copy.addEventListener('error',()=>reject(new Error('The popout stylesheet could not be loaded.')),{once:true});
      targetDocument.head.appendChild(copy);
    });
  }));
  if(!popup.closed)await new Promise(resolve=>popup.requestAnimationFrame(()=>popup.requestAnimationFrame(resolve)));
}
