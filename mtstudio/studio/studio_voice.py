"""The helpers' voice: Gradium's Phonon text-to-speech, run on this computer's CPU by the `ptts` package (Windows, macOS and Linux alike).

Phonon (https://gradium.ai/phonon) is a small speech model; `ptts` (https://github.com/gradium-ai/xn-ptts, Apache-2.0) runs it without PyTorch.
The model used is gradium/phonon-31m-en (English, Apache-2.0; the 40M models of other languages, Swedish among them, are CC BY-NC 4.0 and not
used). On a 20-thread Windows PC it speaks about eight times faster than it plays, and the model loads in under a second once it is on disk.

The model (about 200 MB) and each voice (well under 1 MB) are kept in the Hugging Face cache (~/.cache/huggingface/hub). This module never
downloads the model by itself: `status` says when it is missing, and a person runs `python -m mtstudio.studio.studio_voice --install` (setup.ps1
offers it) to fetch it with the helpers' voices. A voice picked later in Preferences is fetched the first time it speaks, as `ptts` does.

What is spoken is only text the page sends, cleaned of markdown and code and cut at a sentence, so no code, link or long passage is read aloud.
"""
from __future__ import annotations

import importlib.util
import io
import os
import re
import threading
import wave
from pathlib import Path

ENGINE = 'phonon'
DEFAULT_VOICE = 'default'
HELPER_VOICES = ('Edwin', 'Easton', 'Preston', 'Tilly')   # Oscar, Aref, Mehdi, Hamideh (ui/src/help/personas.js); fetched by --install
SPEECH_LIMIT = 600   # characters spoken at most
_lock = threading.Lock()
_loaded: dict = {}


def spoken_text(text: str, limit: int = SPEECH_LIMIT) -> str:
    """What is worth saying aloud: the prose of an answer, without code, links, markdown marks or file paths, cut at a sentence."""
    text = re.sub(r'```.*?```', ' ', str(text or ''), flags=re.S)
    text = re.sub(r'`([^`]*)`', r'\1', text)
    text = re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', text)
    text = re.sub(r'https?://\S+', ' ', text)
    text = re.sub(r'^[ \t]*(#{1,6}|[-*+]|\d+[.)])[ \t]+', '', text, flags=re.M)
    text = re.sub(r'(?<=[^.!?:\s])[ \t]*\n+', '. ', text)   # a list item or a line without an ending gets one, so items are not run together
    text = re.sub(r'[*~]+', '', text)   # emphasis marks vanish; underscores and table marks become spaces (size_x is read "size x")
    text = re.sub(r'[_>|#]+', ' ', text)
    text = re.sub(r'\s+', ' ', text).strip()
    text = re.sub(r'\s+([.,;:!?])(?=\s|$)', r'\1', text)   # "Box ." becomes "Box.", but " .mt" keeps its space
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind('. '), cut.rfind('? '), cut.rfind('! '))
    return cut[:end + 1] if end > limit * 0.4 else cut.rsplit(' ', 1)[0] + '…'


def installed() -> bool:
    return importlib.util.find_spec('ptts') is not None


def _hub() -> Path:
    """The Hugging Face cache, where ptts keeps the model and the voices."""
    if os.environ.get('HF_HUB_CACHE'):
        return Path(os.environ['HF_HUB_CACHE'])
    return Path(os.environ.get('HF_HOME') or Path.home() / '.cache' / 'huggingface') / 'hub'


def _model_name() -> tuple[str, str]:
    """('gradium/phonon-31m-en', revision) of the model ptts uses by default."""
    import ptts
    found = re.match(r'hf://([^@]+)@?(.*)', ptts.DEFAULT_MODEL)
    return (found.group(1), found.group(2)) if found else (ptts.DEFAULT_MODEL, '')


def model_present(hub: Path | None = None) -> bool:
    """Is the model on disk already? Reads the cache folder only, so it never downloads."""
    name, revision = _model_name()
    snapshots = (hub or _hub()) / ('models--' + name.replace('/', '--')) / 'snapshots'
    if revision:
        return (snapshots / revision).is_dir() and any((snapshots / revision).iterdir())
    return snapshots.is_dir() and any(snapshots.iterdir())


def status() -> dict:
    """Can Phonon speak here? Says what is missing and the command that fixes it. Never loads or downloads anything, so it is cheap."""
    result = {'available': False, 'engine': ENGINE, 'model': 'Phonon 31M (English)', 'reason': '', 'hint': ''}
    if not installed():
        result.update(reason='The ptts package (Phonon) is not installed.', hint='Run: pip install ptts (or run setup.ps1 again).')
    elif not model_present():
        result.update(reason='Phonon is installed but its model is not downloaded (about 200 MB).', hint='Run: python -m mtstudio.studio.studio_voice --install')
    else:
        result['available'] = True
    return result


def statuses() -> dict:
    """The status the page reads: Phonon's at the top level and under `engines` (the browser voice is the page's own)."""
    phonon = status()
    return {**phonon, 'engines': {ENGINE: phonon}}


def _load():
    """The model, loaded once and reused. Caller holds the lock."""
    if 'tts' not in _loaded:
        import ptts
        _loaded['tts'] = ptts.TTS(lang='en')
    return _loaded['tts']


def wav_bytes(samples, rate: int) -> bytes:
    """Mono 16-bit WAV from float samples in -1..1."""
    import numpy as np
    pcm = (np.clip(np.asarray(samples, dtype='float32').reshape(-1), -1.0, 1.0) * 32767).astype('<i2')
    buffer = io.BytesIO()
    with wave.open(buffer, 'wb') as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(int(rate))
        out.writeframes(pcm.tobytes())
    return buffer.getvalue()


def speak(text: str, voice: str | None = None) -> bytes:
    """WAV bytes of the text in a Phonon voice (a catalog name such as Edwin, or `default`). Raises ValueError with a plain reason."""
    words = spoken_text(text)
    if not words:
        raise ValueError('There is nothing to say.')
    found = status()
    if not found['available']:
        raise ValueError(f'{found["reason"]} {found["hint"]}')
    voice = (voice or DEFAULT_VOICE).strip() or DEFAULT_VOICE
    with _lock:
        tts = _load()
        try:
            samples = tts.synth(words, voice=None if voice == DEFAULT_VOICE else voice)
        except Exception as error:   # noqa: BLE001  (ptts raises its own errors: an unknown voice, a voice that cannot be fetched)
            raise ValueError(f'Phonon could not speak with the voice {voice!r}: {error}') from error
        return wav_bytes(samples, tts.sample_rate)


def install(progress=print, voices=HELPER_VOICES) -> list[str]:
    """Download the model and the helpers' voices by loading them once. A person runs this on purpose; nothing else calls it."""
    progress('Loading Phonon (the first time downloads about 200 MB from Hugging Face)...')
    with _lock:
        tts = _load()
        done = []
        for name in voices:
            tts.synth('Hi.', voice=name)
            done.append(name)
    return done


def main(argv=None) -> int:
    """`python -m mtstudio.studio.studio_voice --status` says whether Phonon can speak here; `--install` downloads its model and the helpers' voices."""
    import argparse
    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument('--status', action='store_true', help='say whether Phonon can speak here, and what is missing')
    parser.add_argument('--install', action='store_true', help='download the Phonon model and the helpers\' voices')
    args = parser.parse_args(argv)
    if args.install:
        if not installed():
            print('The ptts package is not installed. Run: pip install ptts')
            return 1
        try:
            done = install()
        except Exception as error:   # noqa: BLE001  (no network, a full disk: said plainly)
            print(f'Could not download Phonon: {error}')
            return 1
        print('Phonon is ready. Voices:', ', '.join(done))
    if args.status or not args.install:
        row = status()
        print('phonon: ' + ('ready' if row['available'] else f'{row["reason"]} {row["hint"]}'.strip()))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
