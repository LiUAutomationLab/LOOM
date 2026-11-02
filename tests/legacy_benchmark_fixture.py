"""Isolated compatibility libraries; never used by Studio or current acceptance."""
from pathlib import Path
import shutil
import tempfile
import zipfile


def pre_complete_migration(root):
    temporary = tempfile.TemporaryDirectory(dir=root / '.test-tmp')
    library = Path(temporary.name) / 'model_library'
    shutil.copytree(root / 'model_library', library)
    with zipfile.ZipFile(root / 'tests/fixtures/active_benchmarks_pre_complete_migration.zip') as archive:
        for relative in archive.namelist():
            (library / relative).write_bytes(archive.read(relative))
    return temporary, library
