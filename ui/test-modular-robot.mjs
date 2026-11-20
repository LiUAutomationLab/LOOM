import assert from 'node:assert/strict';
import {mkdir,writeFile} from 'node:fs/promises';
import {chromium} from 'playwright-core';

const base=process.env.STUDIO_URL||'http://127.0.0.1:3031';
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
const directory='output/modular-robot';
await mkdir(directory,{recursive:true});
const errors=[],writes=[];
const page=await browser.newPage({viewport:{width:1720,height:1100}});
try {
 page.setDefaultTimeout(120000);
 page.on('pageerror',e=>errors.push(e.message));
 page.on('request',r=>{if(/\/api\/library\/(save|create|delete)$/.test(r.url()))writes.push(r.url());});
 await page.goto(base);
 const listing=await(await page.request.get(base+'/api/library')).json();
 const relative=listing.entries.find(e=>e.qualified_name==='ModularIndustrialRobot.ModularIndustrialRobot').source_path;
 await page.getByRole('textbox',{name:'Search library'}).fill('ModularIndustrialRobot');
 await page.locator(`.library-leaf[data-source-path="${relative}"] .library-entry`).click();
 await page.locator(`.library-model-workspace[data-source-path="${relative}"]`).waitFor();
 await page.getByRole('button',{name:'3D',exact:true}).click();
 await page.waitForFunction(()=>Number(document.querySelector('.three-scene')?.dataset.meshCount)===19);
 await page.waitForFunction(()=>!document.querySelector('.three-stats .spin'));
 await page.screenshot({path:directory+'/six-axis.png'});
 await writeFile(directory+'/initial-text.txt',await page.locator('body').innerText());
 await page.getByRole('tab',{name:'Instances',exact:true}).click();
 await page.getByRole('button',{name:'joint_03',exact:true}).click();
 const selector=page.getByRole('combobox',{name:'joint_03 Actuator',exact:true});
 assert.equal(await selector.locator('option').count(),3);
 const response=page.waitForResponse(r=>r.url().endsWith('/api/library/instance-configuration')&&r.request().method()==='POST');
 // The inspector uses the same durable keyed row as Configure.
 await selector.selectOption('Geometry.Robotics.Vendors.HarmonicDrive.FHA25C');
 const result=await response;
 assert.ok(result.ok(),await result.text());
 await page.waitForFunction(()=>!document.querySelector('.three-stats .spin'));
 await selector.scrollIntoViewIfNeeded();
 await page.screenshot({path:directory+'/actuator-change.png'});
 await page.getByRole('button',{name:'Configure',exact:true}).click();
 const parameters=page.getByRole('tab',{name:'Parameters',exact:true});
 if(await parameters.count())await parameters.click();
 const count=page.getByRole('spinbutton',{name:'Parameter axisCount',exact:true});
 const countResponse=page.waitForResponse(r=>r.url().endsWith('/api/library/configuration')&&r.request().method()==='POST');
 await count.fill('7');await count.press('Tab');
 assert.ok((await countResponse).ok());
 await page.getByRole('button',{name:'3D',exact:true}).click();
 await page.waitForFunction(()=>Number(document.querySelector('.three-scene')?.dataset.meshCount)===22);
 await page.waitForFunction(()=>!document.querySelector('.three-stats .spin'));
 await page.screenshot({path:directory+'/seven-axis.png'});
 await page.getByRole('button',{name:'Node modeller',exact:true}).click();
 const graph=page.getByRole('region',{name:'MT body graph'});
 await graph.locator('.react-flow__node').first().waitFor();
 for(const view of ['Holistic view','Implementation view']) {
  const button=page.getByRole('button',{name:view,exact:true});if(await button.count())await button.click();
  // Layout annotations update the source through the editor's debounce.
  await page.waitForTimeout(900);
  await page.waitForFunction(()=>!document.querySelector('.mt-body-graph-note')?.textContent.includes('Updating'));
  const node=graph.locator('.react-flow__node').filter({has:page.locator('[data-body-kind="Module"]')}).first();
  const box=await node.boundingBox();
  const before=await node.getAttribute('style');
  await page.mouse.move(box.x+box.width/2,box.y+12);
  await page.mouse.down();await page.mouse.move(box.x+box.width/2+50,box.y+42,{steps:8});await page.mouse.up();
  await page.waitForTimeout(900);
  assert.ok(await graph.locator('.react-flow__node').count()>0);
  assert.notEqual(await node.getAttribute('style'),before,'Dragging must change this node position');
  await page.waitForFunction(()=>!document.querySelector('.mt-body-graph-note')?.textContent.includes('Updating'));
 }
 await page.screenshot({path:directory+'/nodes.png'});
 assert.deepEqual(errors,[]);assert.deepEqual(writes,[]);
 console.log('PASS: real 3D meshes, per-instance actuator choices, seven-axis draft, both node views and dragging; no saved changes.');
} catch(error) {
 await page.screenshot({path:directory+'/failure.png'});
 await writeFile(directory+'/failure-text.txt',await page.locator('body').innerText());
 throw error;
} finally {await browser.close();}
