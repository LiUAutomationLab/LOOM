#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

# ./setup-mac.sh                Studio and its app features (Motion, mesh tools, PDF drawings, the helper's voice)
# ./setup-mac.sh --extras       also the opt-in extras: Claude as the chat model, pytest for developers
# ./setup-mac.sh --skip-models  Studio only: no app features, voice files or Ollama models
SKIP_MODELS=0
EXTRAS=0
for argument in "$@"; do
    case "$argument" in
        --skip-models) SKIP_MODELS=1 ;;
        --extras) EXTRAS=1 ;;
        *) printf 'Unknown option %s (the options are --skip-models and --extras)\n' "$argument" >&2; exit 1 ;;
    esac
done

if [[ "$(uname -s)" != "Darwin" && "$(uname -s)" != "Linux" ]]; then
    printf 'This script is for macOS and Linux. On Windows run setup.ps1.\n' >&2
    exit 1
fi

PYTHON_BIN="${PYTHON:-python3.12}"
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
    printf 'Python 3.12 is required. Install it, then rerun this script.\n' >&2
    exit 1
fi

python_version="$("$PYTHON_BIN" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
if [[ "$python_version" != "3.12" ]]; then
    printf 'Python 3.12 is required; %s is selected (%s).\n' "$python_version" "$PYTHON_BIN" >&2
    exit 1
fi

if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
    printf 'Node.js 22.12 or newer and npm are required.\n' >&2
    exit 1
fi

node_version="$(node -p 'process.versions.node')"
IFS=. read -r node_major node_minor _ <<< "$node_version"
if (( node_major < 22 || (node_major == 22 && node_minor < 12) )); then
    printf 'Node.js 22.12 or newer is required; found %s.\n' "$node_version" >&2
    exit 1
fi

VENV_PYTHON="$ROOT_DIR/.venv/bin/python"
if [[ -e "$ROOT_DIR/.venv" && ! -x "$VENV_PYTHON" ]]; then
    printf 'An existing .venv is not a usable virtual environment.\n' >&2
    printf 'Preserve or remove it yourself, then rerun this script.\n' >&2
    exit 1
fi

if [[ ! -x "$VENV_PYTHON" ]]; then
    "$PYTHON_BIN" -m venv "$ROOT_DIR/.venv"
fi

venv_version="$("$VENV_PYTHON" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
if [[ "$venv_version" != "3.12" ]]; then
    printf 'The existing .venv uses Python %s, not Python 3.12. Preserve or remove it yourself, then rerun setup.\n' "$venv_version" >&2
    exit 1
fi

"$VENV_PYTHON" -m pip install --upgrade pip
"$VENV_PYTHON" -m pip install -r requirements.txt

(
    cd "$ROOT_DIR/ui"
    npm ci
    npm run build
)

# --- Optional extras, listed at the end of requirements.txt ---
# `# optional:`, `# extra:` and `# ollama:` lines: comments to pip, read here. Each is tried on its own; one that cannot be installed is a
# message, not a stop. Nothing in modelling depends on them.
optional_lines() {
    sed -n "s/^#[[:space:]]*$1:[[:space:]]*\([^[:space:]]*\).*/\1/p" "$ROOT_DIR/requirements.txt"
}

package_name() { printf '%s' "${1%%[<>=!~[ ]*}"; }

# Installs one package and says which; fails (without stopping setup) if pip cannot.
install_optional() {
    printf '  %s...\n' "$(package_name "$1")"
    "$VENV_PYTHON" -m pip install "$1" >/dev/null 2>&1 && return 0
    printf '  Could not install %s. It is optional: only the feature it serves is missing.\n' "$1"
    return 1
}

if (( ! SKIP_MODELS )); then
    # App features (`# optional:` lines): Motion, the mesh tools, PDF drawings, the helper's Kokoro voice (which also needs its voice files).
    packages="$(optional_lines optional)"
    if [[ -n "$packages" ]]; then
        printf '\nOptional app features (see the end of requirements.txt):\n'
        kokoro_listed=0
        kokoro=0
        while IFS= read -r package; do
            [[ -z "$package" ]] && continue
            if install_optional "$package"; then ok=1; else ok=0; fi
            if [[ "$package" == kokoro-onnx* ]]; then kokoro_listed=1; kokoro=$ok; fi
        done <<< "$packages"
        if (( kokoro_listed )); then
            printf "The helper's Kokoro voice files (about 120 MB, once)...\n"
            if (( kokoro )) && "$VENV_PYTHON" -m mtstudio.studio.studio_voice --install-kokoro; then
                printf '  Kokoro is ready: Oscar picks it automatically (Settings, Assistant, Oscar speaks).\n'
            else
                printf "  Could not set up Kokoro. This is optional; Oscar uses this computer's voice instead. Try later: python -m mtstudio.studio.studio_voice --install-kokoro\n"
            fi
        fi
    fi

    # Ollama models (the helper's Phonon voice: Apple Silicon and Ollama 0.40.9 or later).
    models="$(optional_lines ollama)"
    if [[ -n "$models" ]]; then
        if ! command -v ollama >/dev/null 2>&1; then
            printf "\nOptional: install Ollama (https://ollama.com) if you want Oscar to speak with the phonon voice. Until then he uses this computer's voice.\n"
        else
            while IFS= read -r model; do
                [[ -z "$model" ]] && continue
                printf '\nOptional model %s (Ollama)...\n' "$model"
                if ollama pull "$model"; then
                    printf '  %s is ready. Choose it in Settings, Assistant, Oscar speaks.\n' "$model"
                else
                    printf "  Could not pull %s. This is optional; Oscar uses this computer's voice instead.\n" "$model"
                fi
            done <<< "$models"
        fi
    fi
fi

# Opt-in extras (`# extra:` lines): only with --extras.
extras="$(optional_lines extra)"
if [[ -n "$extras" ]]; then
    if (( EXTRAS )); then
        printf '\nOpt-in extras:\n'
        while IFS= read -r package; do
            [[ -z "$package" ]] && continue
            install_optional "$package" || true
        done <<< "$extras"
    else
        names=""
        while IFS= read -r package; do [[ -n "$package" ]] && names="${names:+$names, }$(package_name "$package")"; done <<< "$extras"
        printf '\nOpt-in extras not installed: %s. Add them with: ./setup-mac.sh --extras\n' "$names"
    fi
fi

printf '\nSetup complete. Start LOOM with ./studio.sh start\n'
