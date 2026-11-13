import assert from 'node:assert/strict';
import {test} from 'node:test';
import {EditorState} from '@codemirror/state';
import {ensureSyntaxTree} from '@codemirror/language';
import {highlightTree,classHighlighter} from '@lezer/highlight';
import {mtLanguage,mtFoldRanges,sourceTextChange} from './src/mtSourceLanguage.js';
import {mtCompletionContext,mtCompletionOptions} from './src/mtSourceCompletion.js';

test('fold sections and nested procedures without folding the entire MT or counting quoted/comment braces',()=>{
  const source=`MT Wing {
  descriptor { usage Template; }
  naturalLanguage {
    summary "ignore { and }"; // }
  }
  algorithm {
    /* { ignored } */
    for each item in inputs.items {
      append item to results;
    }
  }
}`;
  const ranges=mtFoldRanges(source);
  assert.equal(ranges.length,3);
  assert(ranges.every(r=>source[r.from-1]==='{'&&source[r.to]==='}'));
  assert(ranges.some(r=>source.slice(r.from,r.to).includes('append item')));
  assert(!ranges.some(r=>r.from===source.indexOf('{')+1));
});
test('MT commands, types, numbers, strings, comments and Booleans receive distinct token classes',()=>{
  const source='MT A { input Length span; /* comment */ let Boolean shown = true; let Length x = 2 m; summary "wing"; }';
  const state=EditorState.create({doc:source,extensions:[mtLanguage]});
  const tree=ensureSyntaxTree(state,source.length,1000),tokens=[];
  highlightTree(tree,classHighlighter,(from,to,classes)=>tokens.push([source.slice(from,to),classes]));
  for(const [text,kind] of [['input','keyword'],['Length','typeName'],['true','bool'],['2','number'],['wing','string'],['comment','comment']])
    assert(tokens.some(([token,classes])=>token.includes(text)&&classes.includes(kind)),`${text}: ${JSON.stringify(tokens)}`);
});
test('external source changes use a minimal patch so selection and unaffected folds can be mapped',()=>{
  const before='MT A {\n configuration { parameter Length span default 10 m; }\n algorithm {\n  call();\n }\n}';
  const next=before.replace('10 m','14 m');const change=sourceTextChange(before,next);
  assert.equal(before.slice(0,change.from)+change.insert+before.slice(change.to),next);
  assert.equal(change.insert,'4');assert.equal(sourceTextChange(before,before),null);
  for(const after of ['',before+'\n',before.replace('call()','call("🪁")')]){
    const patch=sourceTextChange(before,after);
    assert.equal(before.slice(0,patch.from)+patch.insert+before.slice(patch.to),after);
  }
});

test('completion reads unfinished MT and replaces only the class or port token',()=>{
  const query=text=>mtCompletionContext(text.replace('|',''),text.indexOf('|'));
  const replace='MT Wing { algorithm { redeclare root = Wing.Thin|Section; } }';
  const context=query(replace);
  assert.equal(context.kind,'replacement');
  assert.equal(context.alias,'root');
  assert.equal(replace.replace('|','').slice(context.from,context.to),'Wing.ThinSection');
  assert.equal(query('MT Wing extends Wing.| { }').kind,'base');
  assert.equal(query('MT Wing { algorithm { // redeclare root = |'),null);
});

test('completion uses the visible local module and the indexed slot interface',()=>{
  const source='MT Wing { algorithm { module Geometry.Points.PointXYZ point; '
    +'if true { module Geometry.Other point; } let Point p = point.';
  const query=mtCompletionContext(source,source.length);
  assert.equal(query.localClass,'Geometry.Points.PointXYZ');
  assert.equal(query.side,'outputs');
  const context={aliases:{root:'WingTutorial.AirfoilSection'},slots:[{name:'root',outputs:[{name:'upper',type:'SplineCurve'}]}],
    classes:{'WingTutorial.AirfoilSection':{outputs:[{name:'leadingEdge',type:'Point'}]}}};
  assert.deepEqual(mtCompletionOptions({kind:'port',alias:'root',side:'outputs'},context).map(row=>row.label),['upper']);
});

test('replaceable completion suggests single-interface defaults and limits inferred slot ports', () => {
  const defaultClass = 'WingTutorial.AirfoilSection';
  const interfaceName = 'Geometry.Interfaces.AirfoilSectionConstructor';
  const index = {
    slots: [],
    aliases: {},
    classes: {
      [defaultClass]: {interfaces: [interfaceName], outputs: [{name: 'leadingEdge', type: 'Point'}]},
      'WingTutorial.WingSkin': {interfaces: []},
      'WingTutorial.MultiProfile': {interfaces: [interfaceName, 'Geometry.Interfaces.Other']},
    },
    interfaces: {[interfaceName]: {fields: [{direction: 'output', id: 'upper', type: 'SplineCurve'}]}},
  };
  const complete = text => mtCompletionOptions(mtCompletionContext(text, text.length), index);
  assert.deepEqual(complete('MT Wing { algorithm { replaceable module Wing.').map(row => row.label), [defaultClass]);
  for (const [declaration, alias] of [[defaultClass, 'AirfoilSection'], [defaultClass + ' root', 'root']]) {
    const text = `MT Wing { algorithm { replaceable module ${declaration}; skin.first = ${alias}.`;
    assert.deepEqual(complete(text).map(row => row.label), ['upper']);
  }
});

test('implements completion inserts typed bindings from the draft and leaves unresolved outputs selected', () => {
  const name = 'Geometry.Interfaces.AirfoilSectionConstructor';
  const source = `MT Example {
  methodSignature {
    implements ${name}
  }
  configuration { parameter Length chord default 2 m; }
  algorithm { module Geometry.Curves.SplineCurve upper; }
}`;
  const position = source.indexOf(name) + name.length;
  const query = mtCompletionContext(source, position);
  const index = {
    interfaces: {[name]: {fields: [
      {id: 'chord', type: 'Length', direction: 'input'},
      {id: 'station', type: 'Length', direction: 'input'},
      {id: 'upper', type: 'SplineCurve', direction: 'output'},
      {id: 'lower', type: 'SplineCurve', direction: 'output'},
    ]}},
    classes: {'Geometry.Curves.SplineCurve': {outputs: [{name: 'spline', type: 'SplineCurve'}]}},
  };
  let state = EditorState.create({doc: source, selection: {anchor: position}});
  const [option] = mtCompletionOptions(query, index);
  option.apply({state, dispatch: transaction => { state = transaction.state; }}, option, query.from, query.to);
  assert.match(state.doc.toString(), /chord source configuration\.chord;/);
  assert.match(state.doc.toString(), /station;/);
  assert.match(state.doc.toString(), /upper source algorithm\.upper\.spline;/);
  assert.equal(state.sliceDoc(state.selection.main.from, state.selection.main.to), 'algorithm.unconnected_lower');

  const existing = source.replace(name, name + ' { chord; }');
  const [keepBlock] = mtCompletionOptions(mtCompletionContext(existing, position), index);
  assert.equal(keepBlock.apply, undefined);
  const outsideSignature = 'MT Example { algorithm { implements ' + name;
  assert.notEqual(mtCompletionContext(outsideSignature, outsideSignature.length)?.kind, 'interface');
});
