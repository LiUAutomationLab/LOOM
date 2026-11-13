import React,{forwardRef,useEffect,useImperativeHandle,useRef} from 'react';
import {Compartment,EditorState,Transaction} from '@codemirror/state';
import {EditorView,keymap,lineNumbers,highlightActiveLine,highlightActiveLineGutter} from '@codemirror/view';
import {defaultKeymap,history,historyKeymap,indentWithTab} from '@codemirror/commands';
import {autocompletion,nextSnippetField,prevSnippetField} from '@codemirror/autocomplete';
import {HighlightStyle,syntaxHighlighting,bracketMatching,foldGutter,foldKeymap,foldAll,unfoldAll,foldedRanges,foldEffect,unfoldEffect,indentUnit} from '@codemirror/language';
import {tags} from '@lezer/highlight';
import {mtLanguage,mtFolding,mtFoldRanges,sourceTextChange} from './mtSourceLanguage.js';
import {sourceSelectionRange} from './sourceSelection.js';
import {mtCompletionSource} from './mtSourceCompletion.js';
import {api} from './model.js';

const rememberedFolds=new Map();
const normalize=text=>text.replace(/\r\n?/g,'\n');
const colors=dark=>syntaxHighlighting(HighlightStyle.define([
  {tag:tags.keyword,color:dark?'#c4a7ff':'#7136a8',fontWeight:'600'},
  {tag:tags.typeName,color:dark?'#5fddcf':'#116c66'},
  {tag:tags.string,color:dark?'#b8dc88':'#547524'},
  {tag:tags.comment,color:dark?'#8b9bad':'#657586',fontStyle:'italic'},
  {tag:tags.number,color:dark?'#ffc789':'#9c4d08'},
  {tag:tags.bool,color:dark?'#ff9eae':'#a32750'},
  {tag:tags.propertyName,color:dark?'#8fc8ff':'#225b91'},
  {tag:tags.operator,color:dark?'#f1bbdf':'#86486f'},
  {tag:tags.punctuation,color:dark?'#abb8c8':'#5d6d7c'}
]));
const theme=dark=>[
  EditorView.theme({
    '&':{height:'100%',backgroundColor:dark?'#141c27':'#fff',color:dark?'#e0e8f1':'#263a47'},
    '.cm-scroller':{overflow:'auto',fontFamily:'"Cascadia Code", Consolas, monospace',fontSize:'13px',lineHeight:'1.65'},
    '.cm-content':{padding:'12px 0',caretColor:dark?'#e0e8f1':'#263a47'},
    '.cm-gutters':{backgroundColor:dark?'#101721':'#f3f6f8',color:dark?'#8292a6':'#738697',borderRight:dark?'1px solid #293545':'1px solid #dbe3e8'},
    '.cm-activeLine,.cm-activeLineGutter':{backgroundColor:dark?'#203044':'#edf4f8'},
    '&.cm-focused .cm-selectionBackground,.cm-selectionBackground,::selection':{backgroundColor:dark?'#365174':'#cee5f8'},
    '.cm-foldPlaceholder':{backgroundColor:dark?'#26394f':'#e6edf2',color:dark?'#b8d5f5':'#365c7b',border:'1px solid #496079',padding:'0 5px'}
  },{dark}),colors(dark)
];

export default forwardRef(function MTSourceEditor({text,onChange,readOnly,dark,documentKey,location,selectedObjectId,sourcePath,validatedSource},ref){
  const host=useRef(null),view=useRef(null),current=useRef({}),external=useRef(false),jump=useRef('');
  const completionRequest=useRef(null);
  const mode=useRef(new Compartment()),editable=useRef(new Compartment());
  current.current={onChange,sourcePath,validatedSource};
  useImperativeHandle(ref,()=>({collapse:()=>view.current&&foldAll(view.current),expand:()=>view.current&&unfoldAll(view.current)}),[]);
  useEffect(()=>{
    const loadCompletions=()=>{
      const {sourcePath,validatedSource}=current.current;
      if(!sourcePath || !validatedSource)return null;
      const pending=completionRequest.current;
      if(pending?.sourcePath===sourcePath && pending.source===validatedSource)return pending.promise;
      pending?.controller.abort();
      const controller=new AbortController();
      const promise=api('/api/knowledge/source-completions',{
        method:'POST',signal:controller.signal,body:JSON.stringify({source_path:sourcePath,source:validatedSource})
      }).catch(()=>{
        if(completionRequest.current?.controller===controller)completionRequest.current=null;
        return null;
      });
      completionRequest.current={sourcePath,source:validatedSource,controller,promise};
      return promise;
    };
    const editor=new EditorView({parent:host.current,state:EditorState.create({doc:normalize(text),extensions:[
      lineNumbers(),highlightActiveLine(),highlightActiveLineGutter(),history(),bracketMatching(),
      mtLanguage,mtFolding,foldGutter(),indentUnit.of('  '),
      keymap.of([{key:'Tab',run:nextSnippetField,shift:prevSnippetField},indentWithTab,...foldKeymap,...defaultKeymap,...historyKeymap]),
      autocompletion({override:[mtCompletionSource(loadCompletions)],maxRenderedOptions:25}),
      mode.current.of(theme(dark)),editable.current.of([EditorState.readOnly.of(readOnly),EditorView.editable.of(!readOnly)]),
      EditorView.contentAttributes.of({'aria-label':'Current model MT source','aria-multiline':'true',role:'textbox',spellcheck:'false'}),
      EditorView.updateListener.of(update=>{if(update.docChanged&&!external.current)current.current.onChange(update.state.doc.toString());})
    ]})});
    view.current=editor;jump.current='';
    const saved=rememberedFolds.get(documentKey)||[];
    const valid=mtFoldRanges(editor.state.doc.toString());
    if(saved.length)editor.dispatch({effects:saved.filter(r=>valid.some(v=>r.from===v.from&&r.to===v.to)).map(r=>foldEffect.of(r))});
    return ()=>{
      const ranges=[];foldedRanges(editor.state).between(0,editor.state.doc.length,(from,to)=>ranges.push({from,to}));
      if(rememberedFolds.size>=100)rememberedFolds.delete(rememberedFolds.keys().next().value);
      rememberedFolds.set(documentKey,ranges);completionRequest.current?.controller.abort();completionRequest.current=null;
      editor.destroy();view.current=null;
    };
  },[documentKey]);
  useEffect(()=>{view.current?.dispatch({effects:mode.current.reconfigure(theme(dark))});},[dark,documentKey]);
  useEffect(()=>{view.current?.dispatch({effects:editable.current.reconfigure([EditorState.readOnly.of(readOnly),EditorView.editable.of(!readOnly)])});},[readOnly,documentKey]);
  useEffect(()=>{
    const invalidate=()=>{
      completionRequest.current?.controller.abort();
      completionRequest.current=null;
    };
    window.addEventListener('mt-library-changed',invalidate);
    return ()=>window.removeEventListener('mt-library-changed',invalidate);
  },[]);
  useEffect(()=>{
    const editor=view.current;if(!editor)return;
    const change=sourceTextChange(editor.state.doc.toString(),normalize(text));if(!change)return;
    external.current=true;
    try{editor.dispatch({changes:change,annotations:Transaction.addToHistory.of(false)});}finally{external.current=false;}
  },[text,documentKey]);
  useEffect(()=>{
    const editor=view.current;if(!location||!editor||jump.current===selectedObjectId)return;
    jump.current=selectedObjectId;
    const [anchor,head]=sourceSelectionRange(text,location).map(n=>Math.min(n,editor.state.doc.length));
    const effects=[];foldedRanges(editor.state).between(anchor,head,(from,to)=>effects.push(unfoldEffect.of({from,to})));
    effects.push(EditorView.scrollIntoView(anchor,{y:'center'}));
    editor.dispatch({selection:{anchor,head},effects});editor.focus();
  },[location,selectedObjectId,text,documentKey]);
  return <div className="mt-code-editor" ref={host} data-theme={dark?'dark':'light'}/>;
});
