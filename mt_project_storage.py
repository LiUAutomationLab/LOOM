"""Backed-up, idempotent migration of physical project paths; MT source is untouched."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from contextlib import closing
from uuid import uuid4
import zipfile

from mt_identity import PROJECT_METADATA, project_details, project_directory_name, write_project_details


def _linked(path):
    return path.is_symlink() or (hasattr(path,'is_junction') and path.is_junction())


def _safe_tree(user: Path, folder: Path):
    if not folder.resolve().is_relative_to(user) or _linked(folder):
        raise ValueError('Project storage migration cannot move a linked or external folder')
    for item in folder.rglob('*'):
        if _linked(item) or not item.resolve().is_relative_to(folder):
            raise ValueError('Project contains a linked or external item: ' + str(item))


def migration_plan(root: Path) -> list[dict]:
    root=root.resolve();user=root/'User Library'
    if not user.exists():return []
    if _linked(user) or not user.resolve().is_relative_to(root):
        raise ValueError('User Library must be a real directory inside the library')
    rows=[];ids=set();names=set();targets=set()
    for folder in sorted(user.iterdir()):
        if not folder.is_dir() or folder.name=='old':continue
        _safe_tree(user,folder)
        details=project_details(root,folder)
        if details['project_id'] in ids or details['namespace'].casefold() in names:
            raise ValueError('Duplicate project identity or logical namespace; no folders were moved')
        ids.add(details['project_id']);names.add(details['namespace'].casefold())
        target=user/project_directory_name(details['namespace'],details['project_id'])
        if not target.resolve().is_relative_to(user):raise ValueError('Project target escapes User Library')
        if target.name.casefold() in targets:raise ValueError('Project migration targets collide')
        targets.add(target.name.casefold())
        if folder==target:continue
        if target.exists():raise ValueError('Project migration target already exists: '+str(target))
        rows.append({**details,'from':folder.relative_to(root).as_posix(),'to':target.relative_to(root).as_posix()})
    return rows


def _hashes(folder):
    return {p.relative_to(folder).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob('*.mt'))}


def _chat_paths(root, rows, reverse=False):
    path=root.parent/'output'/'chat'/'chat.db'
    if not path.is_file():path=path.with_suffix('.sqlite')
    if not path.is_file():return
    with closing(sqlite3.connect(path)) as con:
        if not con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='chat_thread'").fetchone():return
        with con:
            for row in rows:
                before,after=(row['to'],row['from']) if reverse else (row['from'],row['to'])
                prefix=before+'/'
                # Exact prefix matching; LIKE would treat namespace underscores as wildcards.
                con.execute('UPDATE chat_thread SET source_path=? || substr(source_path,?) '
                            'WHERE project_id=? AND substr(source_path,1,?)=?',
                            (after+'/',len(prefix)+1,row['project_id'],len(prefix),prefix))


def migrate_projects(root: Path, *, backup_root: Path | None=None) -> dict:
    """Preflight every move, snapshot source/metadata/indexes, then move or roll back.

    Call before serving HTTP. Historical revision payloads remain historical;
    normal index sync updates current paths using the unchanged project/class IDs.
    """
    root=root.resolve();plan=migration_plan(root)
    if not plan:return {'moved':[],'backup':None}
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'_'+uuid4().hex[:8]
    backup=(backup_root or root.parent/'output'/'storage-migrations')/stamp
    backup.mkdir(parents=True,exist_ok=False)
    originals={};hashes={}
    with zipfile.ZipFile(backup/'projects.zip','x',compression=zipfile.ZIP_DEFLATED) as archive:
        for row in plan:
            folder=root/row['from'];metadata=folder/PROJECT_METADATA
            originals[row['from']]=metadata.read_bytes() if metadata.exists() else None
            hashes[row['from']]=_hashes(folder)
            for file in sorted(folder.rglob('*')):
                if file.is_file():archive.write(file,file.relative_to(root).as_posix())
    # SQLite backup includes committed WAL changes, unlike copying a live .db file.
    for location in ['knowledge','chat']:
        storage=root.parent/'output'/location
        for file in [*storage.glob('*.db'),*storage.glob('*.sqlite')]:
            target=backup/location/file.name;target.parent.mkdir(exist_ok=True)
            with closing(sqlite3.connect(file.resolve().as_uri()+'?mode=ro',uri=True)) as source:
                with closing(sqlite3.connect(target)) as destination:source.backup(destination)
    journal={'status':'prepared','library_root':str(root),'moves':plan,'mt_hashes':hashes,'completed':[]}
    def record():
        temporary=backup/'migration.tmp'
        temporary.write_text(json.dumps(journal,indent=2)+'\n',encoding='utf-8');temporary.replace(backup/'migration.json')
    record();touched=[];chat_changed=False
    try:
        for row in plan:
            source=root/row['from'];target=root/row['to']
            # Recheck the resolved absolute paths immediately before each move.
            _safe_tree(root/'User Library',source)
            if target.exists() or not target.resolve().is_relative_to(root/'User Library'):
                raise ValueError('Project target changed after migration preflight')
            touched.append(row)
            aliases=[*row['path_aliases'],source.name]
            write_project_details(source,row['project_id'],row['display_name'],namespace=row['namespace'],path_aliases=aliases)
            source.rename(target)
            if _hashes(target)!=hashes[row['from']]:raise ValueError('MT content changed during folder migration')
            journal['completed'].append(row['to']);record()
        _chat_paths(root,plan);chat_changed=True
    except Exception:
        if chat_changed:_chat_paths(root,plan,reverse=True)
        for row in reversed(touched):
            source=root/row['from'];target=root/row['to']
            if target.exists() and not source.exists():target.rename(source)
            metadata=source/PROJECT_METADATA
            if originals[row['from']] is None:metadata.unlink(missing_ok=True)
            else:metadata.write_bytes(originals[row['from']])
        journal['status']='rolled-back';record();raise
    journal['status']='complete';record()
    return {'moved':plan,'backup':str(backup)}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--library-root',type=Path,default=Path(__file__).parent/'model_library')
    parser.add_argument('--apply',action='store_true',help='Apply the backed-up migration; stop LOOM first')
    args=parser.parse_args()
    result=migrate_projects(args.library_root) if args.apply else {'planned':migration_plan(args.library_root)}
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
