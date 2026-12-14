import assert from 'node:assert/strict';
import {mkdir,writeFile} from 'node:fs/promises';
import {chromium} from 'playwright-core';
const base=process.env.STUDIO_URL||'http://127.0.0.1:3031';
const out='output/aircraft-ends';await mkdir(out,{recursive:true});
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
const page=await browser.newPage({viewport:{width:1800,height:1100},deviceScaleFactor:1.25});
page.setDefaultTimeout(240000);const errors=[],posts=[],records=[];
page.on('pageerror',e=>errors.push(e.message));
page.on('request',r=>{if(r.method()==='POST'&&r.url().includes('/api/library/'))posts.push(r.url());});
async function capture(name){
 await page.getByRole('button',{name:'Fit geometry in view',exact:true}).click();
 await page.waitForTimeout(500);await page.mouse.move(10,90);
 await page.locator('.three-scene').screenshot({path:`${out}/${name}.png`});
}
try{
 let ready=false;
 for(let attempt=0;attempt<90;attempt++){
  try{const response=await page.request.get(base+'/api/version',{timeout:2000});if(response.ok()){ready=true;break;}}catch{}
  await page.waitForTimeout(1000);
 }
 assert.ok(ready,'Local LOOM server must be ready');
 await page.goto(base);
 const entries=(await(await page.request.get(base+'/api/library')).json()).entries;
 for(const [name,total,frames,stringers] of [['Airliner777Inspired',138,74,8],['BusinessJet',90,30,8],['BlendedTransport',92,35,18]]){
  const path=entries.find(e=>e.qualified_name==='AircraftConfiguratorV2.'+name).source_path;
  await page.getByRole('textbox',{name:'Search library'}).fill(name);
  const loaded=page.waitForResponse(r=>r.url().includes('/api/library/workspace?')&&r.url().includes(encodeURIComponent(name+'.mt')));
  await page.locator(`.library-leaf[data-source-path="${path}"] .library-entry`).click();
  const response=await loaded;assert.ok(response.ok());
  // Native bounds/containment are independently checked in the Python suite.
  // Do not copy this large response through Chrome's bounded inspector cache.
  const counts={frames,longerons:4,stringers};
  await page.locator(`.library-model-workspace[data-source-path="${path}"]`).waitFor();
  await page.getByRole('button',{name:'3D',exact:true}).click();
  await page.waitForFunction(n=>Number(document.querySelector('.three-scene')?.dataset.meshCount)===n&&!document.querySelector('.three-stats .spin'),total);
  const collapse=page.getByRole('button',{name:'Collapse library',exact:true});if(await collapse.count())await collapse.click();
  const colors=page.getByRole('checkbox',{name:'Color solids by output',exact:true});await colors.check();
  await capture(name+'-all');
  const before=posts.length;
  for(const port of ['frames','longerons','stringers']){
   await page.getByRole('button',{name:'Inspect only '+port,exact:true}).click();
   await page.waitForFunction(n=>Number(document.querySelector('.three-scene')?.dataset.meshCount)===n,counts[port]);
   await capture(name+'-'+port);
  }
  await page.getByRole('button',{name:'Show all outputs',exact:true}).click();
  assert.equal(posts.length,before,'Inspecting structure must not edit or re-evaluate MT');
  records.push({name,meshes:total,...counts});
  console.log('PASS',name,records.at(-1));
  await page.getByRole('button',{name:'Open library',exact:true}).click();
 }
 assert.deepEqual(errors,[]);
 assert.ok(posts.every(url=>!/(save|create|delete)$/.test(url)));
 await writeFile(out+'/capture.json',JSON.stringify(records,null,2));
 console.log('PASS: nose/tail structural coverage and real native preview in all three reference presets; no saved source edits.');
}catch(e){await page.screenshot({path:out+'/failure.png'});await writeFile(out+'/failure.txt',await page.locator('body').innerText());throw e;}
finally{await browser.close();}
