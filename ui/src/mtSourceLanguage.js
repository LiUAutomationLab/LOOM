// MT highlighting and brace folding. Both are presentation over the source text.
import {StreamLanguage,foldService} from '@codemirror/language';

const keywords=new Set(('MT descriptor naturalLanguage summary aliases concepts methodSignature configuration algorithm components expressions declarations contract annotation diagram geometry collections input value output static parameter module let for each in append to check if then else operation arguments source default domain required optional implementation usage version field object cardinality objectMapping realization frame interface implements extends replaceable redeclare').split(' '));
const units=new Set('m mm cm km deg rad'.split(' '));
export const mtLanguage=StreamLanguage.define({
  startState:()=>({comment:false,string:false,afterDot:false}),
  token(stream,state){
    if(state.comment){if(stream.skipTo('*/')){stream.match('*/');state.comment=false;}else stream.skipToEnd();return 'comment';}
    if(state.string){let escaped=false;while(!stream.eol()){const c=stream.next();if(c==='"'&&!escaped){state.string=false;break;}escaped=c==='\\'&&!escaped;}return 'string';}
    if(stream.eatSpace())return null;
    if(stream.match('//')){stream.skipToEnd();return 'comment';}
    if(stream.match('/*')){state.comment=true;return 'comment';}
    if(stream.match('"')){state.string=true;return 'string';}
    if(stream.match(/(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?/)){state.afterDot=false;return 'number';}
    if(stream.match(/[A-Za-z_]\w*/)){
      const word=stream.current(),property=state.afterDot;state.afterDot=false;
      if(word==='true'||word==='false')return 'bool';
      if(keywords.has(word))return 'keyword';
      if(units.has(word))return 'number';
      return property?'propertyName':/^[A-Z]/.test(word)?'typeName':'variableName';
    }
    const char=stream.next();state.afterDot=char==='.';
    return /[+\-*/=<>!]/.test(char)?'operator':'punctuation';
  }
});

export function mtFoldRanges(text){
  const stack=[],ranges=[];let comment=false,lineComment=false,string=false,line=0;
  for(let i=0;i<text.length;i++){
    const c=text[i],next=text[i+1];
    if(c==='\n'){line++;lineComment=false;}
    if(lineComment)continue;
    if(comment){if(c==='*'&&next==='/'){comment=false;i++;}continue;}
    if(string){if(c==='\\')i++;else if(c==='"')string=false;continue;}
    if(c==='/'&&next==='/'){lineComment=true;i++;continue;}
    if(c==='/'&&next==='*'){comment=true;i++;continue;}
    if(c==='"'){string=true;continue;}
    if(c==='{')stack.push({from:i+1,line,depth:stack.length});
    if(c==='}'&&stack.length){const start=stack.pop();if(start.depth>0&&line>start.line)ranges.push({from:start.from,to:i});}
  }
  return ranges.sort((a,b)=>a.from-b.from);
}
const foldCache=new WeakMap();
export const mtFolding=foldService.of((state,start,end)=>{
  let ranges=foldCache.get(state.doc);
  if(!ranges){ranges=mtFoldRanges(state.doc.toString());foldCache.set(state.doc,ranges);}
  return ranges.find(range=>range.from>start&&range.from<=end&&range.to>end)||null;
});

export function sourceTextChange(previous,next){
  if(previous===next)return null;
  let from=0,oldEnd=previous.length,newEnd=next.length;
  while(from<oldEnd&&from<newEnd&&previous[from]===next[from])from++;
  while(oldEnd>from&&newEnd>from&&previous[oldEnd-1]===next[newEnd-1]){oldEnd--;newEnd--;}
  return {from,to:oldEnd,insert:next.slice(from,newEnd)};
}
