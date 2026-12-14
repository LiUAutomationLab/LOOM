"""Oscar's second voice: Kokoro-82M, a small open text-to-speech model that runs on this computer's CPU, on Windows too.

Kokoro (hexgrad/Kokoro-82M, Apache-2.0 weights) runs through the `kokoro-onnx` package (MIT) and ONNX Runtime. It needs two files,
kept in `output/voices/kokoro/` (not in git): the quantized model `kokoro-v1.0.int8.onnx` (92 MB) and `voices-v1.0.bin` (28 MB), from the
kokoro-onnx project's GitHub release. Nothing is downloaded unless a person runs `python -m mtstudio.studio.studio_voice --install-kokoro`
(setup.ps1 offers it as an optional step). On this PC it speaks about five times faster than it plays.

Kokoro speaks US and UK English, Spanish, French, Italian, Portuguese, Hindi, Japanese and Chinese (54 voices), not Swedish.
"""
from __future__ import annotations

import importlib.util
import io
import threading
import urllib.request
import wave
from pathlib import Path

DIRECTORY = Path(__file__).resolve().parents[2] / 'output' / 'voices' / 'kokoro'
RELEASE = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/'
FILES = {'kokoro-v1.0.int8.onnx': 92361271, 'voices-v1.0.bin': 28214398}   # file name -> its size in bytes, to catch a partial download
DEFAULT_VOICE = 'bm_george'   # a British male voice: Oscar's (chosen by ear from four samples)
LANGUAGES = {'a': 'en-us', 'b': 'en-gb', 'e': 'es', 'f': 'fr-fr', 'h': 'hi', 'i': 'it', 'j': 'ja', 'p': 'pt-br', 'z': 'cmn'}   # the first letter of a voice name
_lock = threading.Lock()
_model: dict = {}


def _main_checkout() -> Path | None:
    """The main checkout when this one is a worktree (its .git is a file pointing into the main .git), read without running git."""
    marker = DIRECTORY.parents[2] / '.git'
    try:
        if marker.is_file():
            target = marker.read_text(encoding='utf-8').split('gitdir:', 1)[1].strip()
            return Path(target).parents[1].parent   # <main>/.git/worktrees/<name> -> <main>
    except (OSError, IndexError):
        pass
    return None


def folder() -> Path:
    """Where the voice files are: this checkout's output/voices/kokoro, or else the main checkout's. The 120 MB is not in git, so a second checkout
    (the stable one that serves the window) would otherwise look as if Kokoro were not set up."""
    if files_present(DIRECTORY):
        return DIRECTORY
    main = _main_checkout()
    shared = main / 'output' / 'voices' / 'kokoro' if main else None
    return shared if shared and files_present(shared) else DIRECTORY


def installed() -> bool:
    return importlib.util.find_spec('kokoro_onnx') is not None


def files_present(directory: Path | None = None) -> bool:
    directory = directory or folder()
    return all((directory / name).is_file() and (directory / name).stat().st_size == size for name, size in FILES.items())


def status() -> dict:
    """Can Kokoro speak here? Says what is missing and the command that fixes it. Never loads the model, so it is cheap."""
    result = {'available': False, 'engine': 'kokoro', 'model': 'Kokoro-82M', 'reason': '', 'hint': ''}
    if not installed():
        result.update(reason='The kokoro-onnx package is not installed.', hint='Run: pip install kokoro-onnx (or run setup.ps1 again).')
    elif not files_present():
        result.update(reason='Kokoro is installed but its voice files are not downloaded (about 120 MB).', hint='Run: python -m mtstudio.studio.studio_voice --install-kokoro')
    else:
        result['available'] = True
    return result


def _load():
    """The model, loaded once (about a second) and reused. Caller holds the lock."""
    if 'model' not in _model:
        from kokoro_onnx import Kokoro
        _model['model'] = Kokoro(str(folder() / 'kokoro-v1.0.int8.onnx'), str(folder() / 'voices-v1.0.bin'))
    return _model['model']


def voices() -> list[str]:
    with _lock:
        return sorted(_load().get_voices())


def wav_bytes(samples, rate: int) -> bytes:
    """Mono 16-bit WAV from float samples in -1..1."""
    import numpy as np
    pcm = (np.clip(np.asarray(samples, dtype='float32'), -1.0, 1.0) * 32767).astype('<i2')
    buffer = io.BytesIO()
    with wave.open(buffer, 'wb') as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(int(rate))
        out.writeframes(pcm.tobytes())
    return buffer.getvalue()


def speak(text: str, voice: str | None = None) -> bytes:
    """WAV bytes of `text` (already cleaned of markdown) in a Kokoro voice. Raises ValueError with a plain reason."""
    found = status()
    if not found['available']:
        raise ValueError(f'{found["reason"]} {found["hint"]}')
    voice = (voice or DEFAULT_VOICE).strip() or DEFAULT_VOICE
    with _lock:
        model = _load()
        known = sorted(model.get_voices())
        if voice not in known:
            raise ValueError(f'Kokoro has no voice called {voice!r}. Some voices: {", ".join(known[:8])}.')
        samples, rate = model.create(text, voice=voice, speed=1.0, lang=LANGUAGES.get(voice[:1], 'en-us'))
    return wav_bytes(samples, rate)


def install(progress=print, directory: Path | None = None, opener=urllib.request.urlopen) -> list[str]:
    """Download the two voice files (about 120 MB) into output/voices/kokoro. A person runs this on purpose; nothing else calls it.

    Each file is written under a temporary name and moved into place only when its size is right, so a broken download never looks complete.
    Returns the names of the files that were downloaded (empty when everything was already there).
    """
    directory = directory or DIRECTORY
    directory.mkdir(parents=True, exist_ok=True)
    fetched = []
    for name, size in FILES.items():
        target = directory / name
        if target.is_file() and target.stat().st_size == size:
            continue
        progress(f'Downloading {name} ({size / 1e6:.0f} MB) from {RELEASE}')
        partial = target.with_suffix(target.suffix + '.part')
        with opener(RELEASE + name, timeout=120) as response, partial.open('wb') as out:   # the project's own GitHub release, https
            while True:
                chunk = response.read(1 << 20)
                if not chunk:
                    break
                out.write(chunk)
        if partial.stat().st_size != size:
            found = partial.stat().st_size
            partial.unlink()
            raise ValueError(f'{name} came to {found} bytes, not {size}. Nothing was kept; try again.')
        partial.replace(target)
        fetched.append(name)
    return fetched
