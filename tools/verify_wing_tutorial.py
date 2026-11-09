"""Execute the shipped MT checkpoints and capture actual teaching evidence.

Run from the repository root with .venv/Scripts/python tools/verify_wing_tutorial.py.
All modelling runs in temporary libraries. Only tutorial evidence/zip artifacts
are written; no student MT source or application settings are changed.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mt_knowledge import KnowledgeIndex
from studio_chat import ChatService
from studio_source_editing import authored_workspace

LESSONS = ['00-agent-tour', '01-wing-section', '02-wing-surfaces', '03-wing-solid']
TUTORIAL = ROOT / 'tutorials/loom-wing'


def checkpoint_hashes(folder):
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob('*.mt'))}


def capture(lesson, library):
    project = library / 'User Library/WingTutorial'
    shutil.copytree(TUTORIAL / lesson / 'checkpoint/WingTutorial', project)
    path = 'User Library/WingTutorial/' + ('TutorialSection.mt' if lesson == '01-wing-section' else 'TutorialWing.mt')
    workspace = authored_workspace(library, path)
    if workspace.get('compilation_error') or workspace.get('warnings'):
        raise AssertionError(workspace.get('compilation_error') or workspace['warnings'])
    outputs = workspace['wireframe']['port_results']['make_output']
    solid = outputs.get('wing')
    if lesson in {'00-agent-tour', '03-wing-solid'}:
        assert solid and solid['valid'] and solid['closed'] and solid['volume'] > 0
        assert len([m for m in workspace['wireframe']['meshes'] if m.get('visibility', True)]) == 1
    else:
        assert not solid, 'A pre-solid checkpoint must not declare a solid'
    index = KnowledgeIndex(library)
    chat = ChatService(library, index=index, model_factory=lambda: None)
    payload = {'project': 'WingTutorial', 'source_path': path}
    response = chat.send({**payload, 'message': 'Inspect the model.', 'action': 'inspect'})
    assert response['agent_activity']['model_invocations'] == 0
    expected = {
        'format': 'loom-wing-checkpoint-v1', 'lesson': lesson,
        'checkpoint_hashes': checkpoint_hashes(project),
        'output_types': {p['name']: p['type'] for p in workspace['entry']['method_signature']['outputs']},
        'preview': {kind: len(workspace['wireframe'].get(kind, [])) for kind in ['curves', 'meshes']},
        'solid': {k: solid[k] for k in ['valid', 'closed', 'volume', 'area', 'face_count', 'bounds', 'backend']} if solid else None,
        'scope': 'Saved MT checkpoint at its configured defaults; not a guarantee over the whole parameter domain.',
    }
    return expected, response


def main():
    scratch = ROOT / '.test-tmp'; scratch.mkdir(exist_ok=True)
    for lesson in LESSONS:
        with tempfile.TemporaryDirectory(dir=scratch) as directory:
            library = Path(directory) / 'model_library'
            shutil.copytree(ROOT / 'model_library/Standard Library', library / 'Standard Library')
            expected, response = capture(lesson, library)
        evidence = TUTORIAL / lesson / 'evidence'; evidence.mkdir(exist_ok=True)
        (evidence / 'expected-results.json').write_text(json.dumps(expected, indent=2) + '\n', encoding='utf-8')
        (evidence / 'example-agent-trace.json').write_text(json.dumps(response, indent=2) + '\n', encoding='utf-8')
        folder = TUTORIAL / lesson / 'checkpoint'
        with zipfile.ZipFile(TUTORIAL / lesson / 'checkpoint.zip', 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(folder.rglob('*.mt')):
                archive.write(path, path.relative_to(folder).as_posix())
        print(lesson, json.dumps(expected['solid'] or expected['preview']))


if __name__ == '__main__':
    main()
