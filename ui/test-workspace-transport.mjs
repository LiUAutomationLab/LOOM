import assert from 'node:assert/strict';
import test from 'node:test';
import {hydrateWorkspace} from './src/workspaceTransport.js';
import {acceptedSourcePreview} from './src/previewOutputs.js';

test('shared transport restores nested aliases in order without altering ordinary API values',()=>{
  const value={mt_transport:'shared-workspace-v1',value:{wireframe:{points:[1,2,3,4]},geometry:{wireframe:null},workspace:null},
    refs:[[['geometry','wireframe'],['wireframe']],[['workspace'],['geometry']]]};
  const result=hydrateWorkspace(value);
  assert.equal(result.geometry.wireframe,result.wireframe);assert.equal(result.workspace,result.geometry);
  const ordinary={error:'invalid'};assert.equal(hydrateWorkspace(ordinary),ordinary);
});

test('accepted preview reuses only the exact source and evaluated geometry/recipe',()=>{
  const wireframe={points:[{coordinates:[0,0,0]}]};
  const workspace={entry:{source_path:'B3.mt'},source:'MT B3 {}',geometry:{wireframe},recipe:{},wireframe};
  const args={workspace,sourcePath:'B3.mt',source:workspace.source,geometry:workspace.geometry,recipe:workspace.recipe};
  assert.equal(acceptedSourcePreview(args).wireframe,wireframe);
  for(const change of [{source:'MT changed {}'},{sourcePath:'B5.mt'},{geometry:{}},{recipe:{}},{workspace:null}])
    assert.equal(acceptedSourcePreview({...args,...change}),null);
});
