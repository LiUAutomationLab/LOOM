import assert from 'node:assert/strict';
import {mkdir,writeFile} from 'node:fs/promises';
import {chromium} from 'playwright-core';
import {hydrateWorkspace} from './src/workspaceTransport.js';
const base=process.env.STUDIO_URL||'http://127.0.0.1:3031';
const out='output/biw-fixtures';await mkdir(out,{recursive:true});
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
const page=await browser.newPage({viewport:{width:1800,height:1100},deviceScaleFactor:1.2});
page.setDefaultTimeout(120000);const errors=[],writes=[],records=[];
page.on('pageerror',e=>errors.push(e.message));
page.on('dialog',d=>d.message()==='Discard unsaved MT changes?'?d.accept():d.dismiss());
page.on('request',r=>{if(/\/api\/library\/(save|create|delete)$/.test(r.url()))writes.push(r.url());});
const change=async action=>{
 const pending=page.waitForResponse(r=>r.url().endsWith('/api/library/configuration')&&r.request().method()==='POST');
 await action();const response=await pending;assert.ok(response.ok(),await response.text());
 const w=hydrateWorkspace(await response.json());assert.ok(!w.evaluation_error,w.evaluation_error);return w;
};
async function preview(count){
 await page.getByRole('button',{name:'3D',exact:true}).click();
 await page.waitForFunction(n=>Number(document.querySelector('.three-scene')?.dataset.meshCount)===n&&!document.querySelector('.three-stats .spin'),count);
 const colors=page.getByRole('checkbox',{name:'Color solids by output',exact:true});if(await colors.count())await colors.check();
 await page.getByRole('button',{name:'Fit geometry in view',exact:true}).click();
 await page.mouse.move(10,90);await page.waitForTimeout(500);
}
try{
 await page.goto(base);
 const entries=(await(await page.request.get(base+'/api/library')).json()).entries;
 for(const [name,count] of [['FloorFixture',54],['BodySideFixture',52],['RailFixture',42]]){
  const path=entries.find(e=>e.qualified_name==='BIWFixtures.'+name).source_path;
  await page.getByRole('textbox',{name:'Search library'}).fill(name);
  await page.locator(`.library-leaf[data-source-path="${path}"] .library-entry`).click();
  await page.locator(`.library-model-workspace[data-source-path="${path}"]`).waitFor();
  await preview(count);
  const collapse=page.getByRole('button',{name:'Collapse library',exact:true});if(await collapse.count())await collapse.click();
  await page.locator('.three-scene').screenshot({path:`${out}/${name}.png`});
  await page.screenshot({path:`${out}/${name}-studio.png`});
  await page.getByRole('button',{name:'Node modeller',exact:true}).click();
  const graph=page.getByRole('region',{name:'MT body graph'});
  for(const view of ['Holistic view','Implementation view']){
   console.log('Checking graph',name,view);
   await page.getByRole('button',{name:view,exact:true}).click();
   await graph.locator('.react-flow__node').first().waitFor();
   assert.ok(await graph.locator('.react-flow__node').count()>=4);
   if(name==='FloorFixture'){
   const node=graph.locator('.react-flow__node').filter({hasText:name==='FloorFixture'?'FloorAssembly':name==='BodySideFixture'?'BodySideAssembly':'RailAssembly'}).first();
   await page.waitForFunction(text=>[...document.querySelectorAll('.react-flow__node')].some(n=>n.textContent.includes(text)&&n.classList.contains('draggable')),name==='FloorFixture'?'FloorAssembly':name==='BodySideFixture'?'BodySideAssembly':'RailAssembly');
   await page.waitForTimeout(500);
   const header=node.locator(view==='Implementation view'?'.node-type':'.mt-modelling-kind');
   await header.hover();
   const before=await node.boundingBox();assert.ok(before);
   const handle=await header.boundingBox();assert.ok(handle);
   const layout=page.waitForResponse(r=>r.url().endsWith('/api/library/project')&&r.request().method()==='POST',{timeout:30000});layout.catch(()=>{});
   await page.mouse.down();
   await page.mouse.move(handle.x+handle.width/2+50,handle.y+handle.height/2+30,{steps:8});await page.mouse.up();
   await page.waitForTimeout(400);
   const layoutResponse=await layout;assert.ok(layoutResponse.ok(),await layoutResponse.text());
   const layoutWorkspace=hydrateWorkspace(await layoutResponse.json());
   assert.match(layoutWorkspace.source,/diagram\s*\{/,'Dragged positions must project into MT source');
   const after=await node.boundingBox();assert.ok(after);
   assert.ok(Math.abs(after.x-before.x)>10||Math.abs(after.y-before.y)>10,'Node must move when dragged');
   assert.ok(await graph.locator('.react-flow__node').count()>=4,'Graph stays visible after drag');
   }
  }
  await page.screenshot({path:`${out}/${name}-nodes.png`});
  records.push({name,path,meshes:count});console.log('Captured and checked',name);
  // Library is needed for selecting the next case.
  const expand=page.getByRole('button',{name:'Open library',exact:true});if(await expand.count())await expand.click();
 }
 // Reopen floor and change through the real shared Configure controls.
 const path=entries.find(e=>e.qualified_name==='BIWFixtures.FloorFixture').source_path;
 await page.getByRole('textbox',{name:'Search library'}).fill('FloorFixture');
 await page.locator(`.library-leaf[data-source-path="${path}"] .library-entry`).click();
 await page.locator(`.library-model-workspace[data-source-path="${path}"]`).waitFor();
 await page.getByRole('button',{name:'Configure',exact:true}).click();
 const parameters=page.getByRole('tab',{name:'Parameters',exact:true});if(await parameters.count())await parameters.click();
 const locator=page.getByRole('combobox',{name:'Configuration locatorMethod',exact:true});
 await locator.waitFor();
 const options=await locator.locator('option').evaluateAll(o=>o.map(x=>x.value).filter(Boolean));
 assert.equal(options.length,2);assert.ok(options.every(x=>x.includes('LocatorUnitFactory')));
 let w=await change(()=>locator.selectOption('Geometry.Fixtures.Factories.RelievedPinLocatorUnitFactory'));
 assert.match(w.source,/default Geometry.Fixtures.Factories.RelievedPinLocatorUnitFactory/);
 w=await change(()=>page.getByRole('combobox',{name:'Parameter open',exact:true}).selectOption('true'));
 assert.ok(w.wireframe.port_results.make_output.settings.filter(r=>r.role==='clamp').every(r=>r.open));
 w=await change(async()=>{const field=page.getByRole('spinbutton',{name:'Parameter width',exact:true});await field.fill('1.8');await field.press('Enter');});
 assert.ok(w.wireframe.port_results.make_output.contacts[0].frame.origin.coordinates[1]<-.6);
 await preview(54);
 const collapse=page.getByRole('button',{name:'Collapse library',exact:true});if(await collapse.count())await collapse.click();
 await page.locator('.three-scene').screenshot({path:out+'/FloorFixture-open-wide.png'});
 assert.deepEqual(errors,[]);assert.deepEqual(writes,[]);
 await writeFile(out+'/capture.json',JSON.stringify({records,checks:['3 native previews','both node views','floor node dragging in both views','MT diagram annotation persistence in draft','typed locator choices','real Configure changes','wider floor and open clamps'],sourceSaved:false},null,2));
 console.log('PASS: three native BIW cases; both graph views; interface-filtered replacement, width and open edits. No production source saved.');
}catch(e){await page.screenshot({path:out+'/failure.png'});await writeFile(out+'/failure.txt',await page.locator('body').innerText());throw e;}
finally{await browser.close();}
