#!/usr/bin/env bash
# Start, stop and update LOOM on macOS (and Linux). One file, one word for what you want:
#
#   ./studio.sh                      start it (same as: ./studio.sh start)
#   ./studio.sh start --background   start it with no terminal of its own (the log is output/studio-<port>.log)
#   ./studio.sh stop                 stop it
#   ./studio.sh update               bring it up to the latest code: pull, rebuild the interface, restart
#   ./studio.sh list                 show every Studio running on this computer, and where each one is from
#   ./studio.sh stable --port 3040   run the Studio on that port from a checkout nobody edits (see README)
#
# Windows uses .\studio.ps1 with the same words. The work is done in mtstudio/studio/studio_ctl.py, shared by both.
#
#   start   runs it in this terminal (Ctrl+C stops it). If a Studio of this checkout is already running it says where and opens that instead.
#           --port N, --background, --open / --no-open, --restart (stop this checkout's Studio first), --build (rebuild the interface first),
#           --host H (default 127.0.0.1)
#   stop    stops the Studio on --port (default 3031)
#           stop, update and start --restart refuse while an agent run or a Chat build is working there, and say which one; --force stops it all the same
#   update  pulls (merging origin into a checkout with commits of its own), rebuilds ui/dist and restarts, for every Studio of this checkout or
#           just --port N. Never touches another checkout's Studio, never pushes; stops, changing nothing, when a file the pull would change has
#           uncommitted edits, or undoes a merge that conflicts.
#           --check (only report), --dry-run, --no-pull, --no-build, --no-restart, --no-merge, --force (rebuild and restart anyway)
#   stable  --port N: make the stable checkout (<this folder>-stable, following origin/main) and move that Studio into it. --path DIR, --ref REF.
set -euo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

command="start"
case "${1:-}" in
    start|stop|update|list|stable) command="$1"; shift ;;
    help|-h|--help) sed -n '2,22p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; exit 0 ;;
    ''|-*) ;;
    *) printf 'Unknown command "%s". Use one of: start, stop, update, list, stable, help.\n' "$1" >&2; exit 2 ;;
esac

if [[ -x "$ROOT_DIR/.venv/bin/python" ]]; then
    PYTHON="$ROOT_DIR/.venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
    PYTHON="python3"
    printf 'Project virtual environment not found: using the system Python, which has no Open CASCADE (solids will fail). Run ./setup-mac.sh first.\n' >&2
else
    printf 'Python was not found. Run ./setup-mac.sh first.\n' >&2
    exit 1
fi

exec "$PYTHON" -B -m mtstudio.studio.studio_ctl "$command" "$@"
