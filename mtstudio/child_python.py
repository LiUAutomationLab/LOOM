"""The command line for running one of the tools scripts in a separate, isolated Python that can still import what this one can.

`python -I script.py` keeps the child clean (no current folder or script folder on the path, no user site-packages, no PYTHON* variables), but it
also drops PYTHONPATH. When this process found its packages through PYTHONPATH, or through a venv whose child shows the base python (a venv
python.exe on Windows starts the base interpreter, and a junctioned venv can hide its site-packages), the child then has no OCP. So the child
is given this process's import path explicitly, ahead of its own, and runs the script as __main__.
"""
import json
import sys

_BOOT = ('import runpy, sys; '
         'sys.path[:0] = [p for p in {paths} if p not in sys.path]; '
         'script = sys.argv[1]; sys.argv = sys.argv[1:]; '
         "runpy.run_path(script, run_name='__main__')")


def isolated_command(script, *arguments) -> list[str]:
    """[python, -I, -c, boot, script, *arguments]: an isolated child with this process's sys.path."""
    paths = [entry for entry in sys.path if entry]          # '' is the current folder, which -I leaves out on purpose
    return [sys.executable, '-I', '-c', _BOOT.format(paths=json.dumps(paths)), str(script), *map(str, arguments)]
