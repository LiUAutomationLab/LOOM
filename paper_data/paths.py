"""Shared paths for the scripts in paper_data.

LOOM_ROOT  the LOOM checkout (default: the folder above paper_data)
MT_MODELS  the model library that is indexed and evaluated (default: LOOM_ROOT/model_library)
MT_INDEX   where the knowledge-graph index is written and read (default: paper_data/index)
"""
import os, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
LOOM = Path(os.environ.get('LOOM_ROOT', HERE.parent))
MODELS = Path(os.environ.get('MT_MODELS', LOOM / 'model_library'))
INDEX = Path(os.environ.get('MT_INDEX', HERE / 'index'))
sys.path.insert(0, str(LOOM))
sys.dont_write_bytecode = True
