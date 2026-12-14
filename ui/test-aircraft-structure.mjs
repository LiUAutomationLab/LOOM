import assert from 'node:assert/strict';
import { mkdir } from 'node:fs/promises';
import { chromium } from 'playwright-core';

const browser=await chromium.launch({executablePath:process.env.CHROME_PATH||'C:/Program Files/Google/Chrome/Application/chrome.exe',headless:true});
try {
  const page=await browser.newPage({viewport:{width:1680,height:1050}});
  page.setDefaultTimeout(120000);
  const errors=[],requests=[],saves=[];
  page.on('pageerror',error=>errors.push(error.message));
  page.on('request',request=>{
    if(request.method()==='POST')requests.push(request.url());
    if(/\/api\/library\/(save|create|delete)$/.test(request.url()))saves.push(request.url());
  });
  const output='output/aircraft-structure';await mkdir(output,{recursive:true});
  await page.goto(process.env.STUDIO_URL||'http://127.0.0.1:3031/');
  const listing=await (await page.request.get((process.env.STUDIO_URL||'http://127.0.0.1:3031')+'/api/library')).json();
  const path=listing.entries.find(row=>row.qualified_name==='AircraftConfiguratorV2.Airliner777Inspired').source_path;
  await page.getByRole('textbox',{name:'Search library'}).fill('Airliner777Inspired');
  await page.locator(`.library-leaf[data-source-path="${path}"] .library-entry`).click();
  await page.locator(`.library-model-workspace[data-source-path="${path}"]`).waitFor();
  await page.getByRole('button',{name:'3D',exact:true}).click();
  const count=async expected=>page.waitForFunction(n=>Number(document.querySelector('.three-scene')?.dataset.meshCount)===n,expected);
  await count(138);
  await page.getByRole('button',{name:'Inspect only longerons',exact:true}).waitFor();
  const initial=requests.length;
  await page.screenshot({path:`${output}/airliner-all.png`});
  for(const [port,total] of [['frames',74],['stringers',8],['longerons',4],['tailRibs',12],['tailSpars',6]]) {
    await page.getByRole('button',{name:`Inspect only ${port}`,exact:true}).click();
    await count(total);
    await page.waitForTimeout(600); // Allow the camera and renderer to settle, not a geometry request.
    await page.screenshot({path:`${output}/${port}.png`});
    const canvas=page.locator('.three-scene canvas');
    assert.ok((await canvas.screenshot()).length>12000,`${port} has a visible native rendering`);
  }
  const colors=page.getByRole('checkbox',{name:'Color solids by output'});
  await colors.uncheck();await count(6);await colors.check();
  await page.getByRole('button',{name:'Show all outputs',exact:true}).click();await count(138);
  assert.deepEqual(requests.slice(initial),[],'Inspection and colouring must not re-evaluate or edit MT');
  assert.deepEqual(saves,[]);assert.deepEqual(errors,[]);
  console.log('138 native results; isolation renders 74 frames, 8 stringers, 4 longerons, 12 tail ribs and 6 tail spars; no POST requests or saves.');
} finally {await browser.close();}
