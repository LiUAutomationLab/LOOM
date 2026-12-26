"""Relocate inactive User projects and explicitly rewrite their MT class refs."""
from mtstudio.paths import REPO_ROOT
from pathlib import Path
import json,re,zipfile
from mtstudio.tooling.migrate_standard_library import code_replace
from mtstudio.language.mt_descriptor import qualified_name
from mtstudio.language.path_scope import mt_files

ACTIVE={'GrasshopperBenchmarks','B2SimpleTruss','B3SlopedRoof','B4DiagonalPanels','B5WovenCurves','SaddleRoof'}


def archive(root,backup):
    root=Path(root).resolve();user=(root/'User Library').resolve();old=user/'old'
    if not user.is_relative_to(root) or old.is_symlink() or not old.resolve().is_relative_to(user):
        raise ValueError('Archive roots must stay inside the requested library')
    projects=[p for p in user.iterdir() if p.is_dir() and p.name not in ACTIVE|{'old'}
              and not re.fullmatch(r'B[1-9]\d*(?:[A-Z_]\w*)?',p.name)]
    if not projects:return {}
    mapping={p.relative_to(root).as_posix():(old/project.name/p.relative_to(project)).relative_to(root).as_posix()
             for project in projects for p in project.rglob('*') if p.is_file()}
    classes={qualified_name(root,root/p):qualified_name(root,root/q) for p,q in mapping.items() if p.endswith('.mt')}
    replacements=re.compile(r'(?<![\w.])('+'|'.join(re.escape(s) for s in sorted(classes,key=len,reverse=True))+r')(?![\w.])')
    # A recoverable byte snapshot precedes any move. Never overwrite an archive.
    with zipfile.ZipFile(backup,'x',zipfile.ZIP_DEFLATED) as z:
        for relative in mapping:z.writestr(relative,(root/relative).read_bytes())
    old.mkdir(exist_ok=True)
    for project in projects:
        source=project.resolve();target=(old/project.name).resolve()
        if project.is_symlink() or not source.is_relative_to(user) or not target.is_relative_to(old.resolve()):
            raise ValueError('Archive paths must stay inside User Library')
        if target.exists():raise ValueError('Archive destination already exists: '+str(target))
        source.rename(target)
    for path in mt_files(root):
        with path.open(encoding='utf8',newline='') as handle:source=handle.read()
        changed=code_replace(source,replacements,lambda m:classes[m[1]])
        if source!=changed:
            with path.open('w',encoding='utf8',newline='') as out:out.write(changed)
    return {'paths':mapping,'classes':classes,'projects':sorted(p.name for p in projects)}


if __name__=='__main__':
    result=archive(REPO_ROOT/'model_library',Path('output/user-projects-pre-archive.zip'))
    if result:Path('output/user-project-archive.json').write_text(json.dumps(result,indent=2),encoding='utf8')
    print(json.dumps(result.get('projects',[])))
