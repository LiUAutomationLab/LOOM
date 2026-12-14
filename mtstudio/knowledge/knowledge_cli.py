"""Inspect and rebuild the scoped MT knowledge indexes without editing MT files."""
from mtstudio.paths import REPO_ROOT
import argparse
import json
from pathlib import Path

from mtstudio.knowledge.mt_knowledge import KnowledgeIndex
from mtstudio.knowledge.mt_reuse_match import match_line_group


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library-root',type=Path,default=REPO_ROOT/'model_library')
    commands=parser.add_subparsers(dest='command',required=True)
    commands.add_parser('index');commands.add_parser('projects')
    graph=commands.add_parser('graph');graph.add_argument('project');graph.add_argument('source_path')
    producers=commands.add_parser('producers');producers.add_argument('project');producers.add_argument('output_type')
    match=commands.add_parser('match');match.add_argument('project');match.add_argument('source_path');match.add_argument('template_path')
    args=parser.parse_args();index=KnowledgeIndex(args.library_root)
    if args.command=='index':result=index.sync()
    elif args.command=='projects':result=index.projects()
    elif args.command=='graph':result=index.graph(args.project,args.source_path)
    elif args.command=='producers':result=index.producers(args.project,args.output_type)
    else:result=match_line_group(index,args.project,args.source_path,args.template_path)
    print(json.dumps(result,indent=2,ensure_ascii=False))


if __name__=='__main__':main()
