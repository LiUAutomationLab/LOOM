"""LOOM: language, geometry kernel, knowledge index, Studio backend and tools."""
import os as _os

if _os.environ.get('MT_NO_MODELS') == '1':      # the tests: no process of theirs may load a model (no_models.py)
    from mtstudio import no_models as _no_models  # noqa: F401
