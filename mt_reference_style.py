"""Lossless cleanup of redundant algorithm qualifiers, proved by MT lowering.

Public source mappings, diagram IDs, comments and strings stay qualified. A
prefix is removed only when the parser resolves the local spelling to the same
MT definition tree; explicit root references survive lexical shadowing.
"""
import argparse
import json
from pathlib import Path
import re

from mt_descriptor import parse_descriptor
from mt_source_document import mask, sections, read_source


def semantic_definition(value):
    """Discard source locations, retaining every declaration and expression."""
    if isinstance(value,list):return [semantic_definition(item) for item in value]
    if not isinstance(value,dict):return value
    return {key:semantic_definition(item) for key,item in value.items()
            if key not in {'line','span','declarative_group'}
            and not key.endswith(('_span','_spans'))}


def local_algorithm_source(source):
    original=semantic_definition(parse_descriptor(source))
    clean=mask(source)
    algorithm=next((section for section in sections(source) if section['name']=='algorithm'),None)
    if not algorithm:return source,[]
    matches=list(re.finditer(r'(?<![\w.])algorithm\s*\.\s*(?=[A-Za-z_]\w*)',
                             clean[algorithm['open']+1:algorithm['end']-1]))
    changed=source;edits=[]
    for match in reversed(matches):
        start=algorithm['open']+1+match.start();end=algorithm['open']+1+match.end()
        if not re.fullmatch(r'algorithm\s*\.\s*',source[start:end]):continue
        candidate=changed[:start]+changed[end:]
        try:equivalent=semantic_definition(parse_descriptor(candidate))==original
        except ValueError:equivalent=False
        if equivalent:
            edits.append({'line':source.count('\n',0,start)+1,'start':start,'end':end})
            changed=candidate
    return changed,list(reversed(edits))


def audit(root):
    root=Path(root);records=[]
    for folder in ['Standard Library','User Library/SplineWing']:
        for path in sorted((root/folder).rglob('*.mt')):
            source=read_source(path)
            changed,edits=local_algorithm_source(source)
            records.append({'path':path.relative_to(root).as_posix(),'edits':edits,
                            'source':changed,'original':source})
    return records


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parent/'model_library')
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--report',type=Path)
    args=parser.parse_args()
    records=audit(args.root)
    changed=[record for record in records if record['edits']]
    report={'scanned':len(records),'changed_files':len(changed),
            'removed_qualifiers':sum(len(record['edits']) for record in records),
            'files':[{key:value for key,value in record.items() if key not in {'source','original'}}
                     for record in records]}
    if args.apply:
        for record in changed:
            path=args.root/record['path']
            # Preserve existing line endings and all text outside each prefix.
            path.write_bytes(record['source'].encode('utf8'))
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    print(json.dumps({key:value for key,value in report.items() if key!='files'}))
    print('\n'.join(f"{record['path']}: {len(record['edits'])}" for record in changed))
