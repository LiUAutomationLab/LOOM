import assert from 'node:assert/strict';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import {chromium} from 'playwright-core';
const base=process.env.STUDIO_URL||'http://127.0.0.1:3031';
const output='output/industrial-door';await mkdir(output,{recursive:true});
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
const page=await browser.newPage({viewport:{width:1800,height:1100},deviceScaleFactor:1.25});
page.setDefaultTimeout(180000);const errors=[],saves=[],edits=[];
page.on('pageerror',e=>errors.push(e.message));
// Only discard drafts created by this isolated browser test when changing
// presets. Production MT files are never saved by this script.
page.on('dialog',async dialog=>{
 if(dialog.type()==='confirm'&&dialog.message()==='Discard unsaved MT changes?')await dialog.accept();
 else {errors.push('Unexpected dialog: '+dialog.message());await dialog.dismiss();}
});
page.on('request',r=>{
 if(r.method()==='POST'&&/\/api\/library\/(save|create|delete)$/.test(r.url()))saves.push(r.url());
 if(r.method()==='POST'&&r.url().endsWith('/api/library/configuration'))edits.push(r.postDataJSON());
});
async function settled(){await page.waitForFunction(()=>!document.querySelector('.three-stats .spin'));}
async function shot(name){
 await page.getByRole('button',{name:'Fit geometry in view',exact:true}).click();
 await settled();await page.waitForTimeout(500);await page.mouse.move(10,90);
 await page.locator('.three-workspace').screenshot({path:`${output}/${name}.png`});
}
try{
 let ready=false;
 for(let i=0;i<90;i++){
  try{if((await page.request.get(base+'/api/version',{timeout:2000})).ok()){ready=true;break;}}catch{}
  await page.waitForTimeout(1000);
 }
 assert(ready,'LOOM must be ready');await page.goto(base);
 const listing=await(await page.request.get(base+'/api/library',{timeout:180000})).json();
 const pathFor=name=>listing.entries.find(e=>e.qualified_name==='IndustrialDoor.'+name)?.source_path;
 const rootPath=pathFor('FoldingDoorConfigurator');assert(rootPath);
 const diskPath=new URL('../model_library/'+rootPath,import.meta.url);
 const original=await readFile(diskPath,'utf8');
 async function open(name){
  const search=page.getByRole('textbox',{name:'Search library'});
  if(!(await search.isVisible()))await page.getByRole('button',{name:'Open library',exact:true}).click();
  await search.fill(name);
  await page.locator(`.library-leaf[data-source-path="${pathFor(name)}"] .library-entry`).click();
  await page.locator(`.library-model-workspace[data-source-path="${pathFor(name)}"]`).waitFor();
 }
 await open('FoldingDoorConfigurator');
 await page.getByRole('button',{name:'Configure',exact:true}).click();
 const layout=page.locator('select[aria-label="Configuration layout"]');await layout.waitFor();
 assert.equal(await layout.locator('option').count(),10); // includes caller-binding option
 assert.equal(await page.locator('.configuration-group > summary').count(),5);
 await layout.selectOption('"3+3"');
 await page.waitForFunction(()=>document.querySelector('select[aria-label="Configuration layout"]')?.value==='"3+3"');
 const angle=page.getByRole('spinbutton',{name:'Parameter openingAngle',exact:true});
 await angle.fill('45');await angle.press('Tab');
 await page.waitForFunction(()=>!Array.from(document.querySelectorAll('[role=status]')).some(e=>e.textContent.includes('Updating MT')));
 assert.ok(edits.at(-1).source.includes('parameter String layout default "3+3";'),'Configure must patch the MT draft');
 await page.getByRole('button',{name:'3D',exact:true}).click();
 await page.waitForFunction(()=>Number(document.querySelector('.three-scene')?.dataset.meshCount)>99);
 await shot('six-leaf-half-open');
 await page.getByRole('button',{name:'Node modeller',exact:true}).click();
 const node=page.locator('.react-flow__node[data-id="body:algorithm.door"]');await node.waitFor();
 const before=await node.boundingBox();assert(before&&before.width>30);
 await page.mouse.move(before.x+70,before.y+15);await page.mouse.down();
 await page.mouse.move(before.x+160,before.y+85,{steps:15});await page.mouse.up();
 const after=await node.boundingBox();assert(after&&Math.hypot(after.x-before.x,after.y-before.y)>20);
 assert.ok(await page.locator('.react-flow__node:visible').count()>=3);
 assert.ok(await page.locator('.react-flow__edge:visible').count()>=2);
 await page.screenshot({path:output+'/node-modeller.png'});
 console.log('PASS grouped Configure choices, MT draft edits and node dragging');
 for(const [name,count] of [['TwoLeafOpen',15],['GlazedEightLeaf',83],['AsymmetricWicket',50]]){
  await open(name);await page.getByRole('button',{name:'3D',exact:true}).click();
  await page.waitForFunction(n=>Number(document.querySelector('.three-scene')?.dataset.meshCount)===n,count);
  await shot(name);
  console.log('PASS preview',name,count);
 }
 assert.equal(await readFile(diskPath,'utf8'),original,'Browser draft edits must not save the model');
 assert.deepEqual(errors,[]);assert.deepEqual(saves,[]);
 await writeFile(output+'/browser-acceptance.json',JSON.stringify({errors,saves,configured:edits.map(e=>({parameter:e.parameter,expression:e.expression})),presets:['TwoLeafOpen','GlazedEightLeaf','AsymmetricWicket']},null,2));
 console.log('PASS: native previews, grouped configurator, source-backed edits, graph interaction; no saved MT changes');
}catch(error){
 await page.screenshot({path:output+'/failure.png'});
 await writeFile(output+'/failure.txt',await page.locator('body').innerText());throw error;
}finally{await browser.close();}
