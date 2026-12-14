"""Oscar's voice: text to speech, with two engines that return the same thing (WAV audio) so the page plays either.

  * `phonon`: Ollama's OpenAI-compatible speech endpoint (the Phonon models). Apple Silicon only for now.
  * `kokoro`: Kokoro-82M on this computer's CPU, Windows included (studio_voice_kokoro.py).

The rest of this text is about Phonon.

Ollama 0.40.9 and later serve `POST /v1/audio/speech` for a model with the `speech` capability, such as `phonon`
(https://ollama.com/library/phonon). The request is JSON, the reply is binary audio (16-bit mono 24 kHz WAV). Chat and completion
requests to a speech model are refused by Ollama, so this is the only route to its audio.

This module never downloads or installs a model. `status` says what is missing and how to fix it; `speak` turns text into WAV bytes.
The address must be this PC or a private network, as for the chat model, and what is spoken is only text the page sends, cleaned of
markdown and code and cut at a sentence, so no code, link or long passage is read aloud.
"""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request

from mtstudio.studio import studio_voice_kokoro as kokoro

DEFAULT_URL = 'http://127.0.0.1:11434'   # Ollama on this PC; the chat model's machine often runs an older Ollama without speech
DEFAULT_MODEL = 'phonon'
DEFAULT_VOICE = 'default'
MIN_VERSION = (0, 40, 9)                 # the first Ollama release with /v1/audio/speech
SPEECH_LIMIT = 600                       # characters spoken at most; Ollama's own limit is 4,096
MAX_AUDIO = 12 * 1024 * 1024
STATUS_SECONDS = 20
_status_cache: dict = {}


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


def _base(url: str | None) -> str:
    from mtstudio.studio.chat.model import normalise_host
    return normalise_host(url or DEFAULT_URL)


def _version(text: str) -> tuple:
    return tuple(int(part) for part in (re.findall(r'\d+', text or '') + ['0', '0', '0'])[:3])


def _get(url: str, body: dict | None = None, timeout: int = 8) -> dict:
    data = json.dumps(body).encode('utf-8') if body is not None else None
    request = urllib.request.Request(url, data=data, headers={'Content-Type': 'application/json'} if data else {})
    with urllib.request.urlopen(request, timeout=timeout) as response:   # a private-network address only (see _base)
        return json.load(response)


def _error_text(error: urllib.error.HTTPError) -> str:
    try:
        body = json.load(error)
        message = body.get('error')
        return (message.get('message') if isinstance(message, dict) else message) or f'HTTP {error.code}'
    except (ValueError, AttributeError, OSError):
        return f'HTTP {error.code}'


def status(url: str | None = None, model: str | None = None, *, fresh: bool = False) -> dict:
    """Can this address speak with this model? Says why not, and what to do about it. Never raises for a missing or old Ollama."""
    model = (model or DEFAULT_MODEL).strip() or DEFAULT_MODEL
    try:
        base = _base(url)
    except ValueError as error:
        return {'available': False, 'engine': 'phonon', 'url': url or '', 'model': model, 'reason': str(error), 'hint': 'Use this PC or a machine on your own network.'}
    key = (base, model)
    cached = _status_cache.get(key)
    if cached and not fresh and time.monotonic() - cached[0] < STATUS_SECONDS:
        return cached[1]
    result = {'available': False, 'engine': 'phonon', 'url': base, 'model': model, 'version': '', 'voices': [], 'reason': '', 'hint': ''}
    try:
        result['version'] = str(_get(base + '/api/version').get('version', ''))
        if _version(result['version']) < MIN_VERSION:
            result.update(reason=f'Ollama {result["version"]} at {base} is older than 0.40.9, the first version with speech.', hint='Update Ollama on that machine, then pull the model.')
        else:
            try:
                shown = _get(base + '/api/show', {'model': model})
            except urllib.error.HTTPError as error:
                text = _error_text(error)
                result.update(reason=f'{model} is not on the Ollama at {base}.' if 'not found' in text.lower() else f'Ollama refused {model}: {text}',
                              hint=(f'Run `ollama pull {model}` on that machine. Phonon needs Apple Silicon for now: elsewhere Ollama answers "this model requires MLX support".' if 'not found' in text.lower() else ''))
            else:
                if 'speech' not in (shown.get('capabilities') or []):
                    result.update(reason=f'{model} is not a speech model.', hint='Phonon models are listed at https://ollama.com/library/phonon.')
                else:
                    voices = shown.get('voices') or (shown.get('details') or {}).get('voices') or []
                    result.update(available=True, voices=[str(row) for row in voices][:40])
    except (urllib.error.URLError, OSError, ValueError) as error:
        result.update(reason=f'Ollama is not answering at {base}.', hint='Start Ollama there, or set the speech address in Settings, Help and feedback.')
        result['detail'] = str(getattr(error, 'reason', error))[:120]
    _status_cache[key] = (time.monotonic(), result)
    return result


def statuses(url: str | None = None, model: str | None = None, *, fresh: bool = False) -> dict:
    """Every engine's status. The top level is Phonon's (what older pages read); `engines` has them all."""
    phonon = status(url, model, fresh=fresh)
    return {**phonon, 'engines': {'phonon': phonon, 'kokoro': kokoro.status()}}


def speak(text: str, url: str | None = None, model: str | None = None, voice: str | None = None, engine: str = 'phonon') -> bytes:
    """WAV bytes of the text spoken by the chosen engine. Raises ValueError with the engine's own reason when it cannot."""
    words = spoken_text(text)
    if not words:
        raise ValueError('There is nothing to say.')
    if engine == 'kokoro':
        return kokoro.speak(words, voice)
    if engine != 'phonon':
        raise ValueError(f'There is no voice engine {engine!r}: use phonon or kokoro.')
    base, model = _base(url), (model or DEFAULT_MODEL).strip() or DEFAULT_MODEL
    body = json.dumps({'model': model, 'input': words, 'voice': (voice or DEFAULT_VOICE).strip() or DEFAULT_VOICE, 'response_format': 'wav'}).encode('utf-8')
    request = urllib.request.Request(base + '/v1/audio/speech', data=body, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:   # a private-network address only (see _base)
            audio = response.read(MAX_AUDIO + 1)
    except urllib.error.HTTPError as error:
        raise ValueError(_error_text(error)) from error
    except (urllib.error.URLError, OSError) as error:
        raise ValueError(f'Ollama is not answering at {base}.') from error
    if len(audio) > MAX_AUDIO:
        raise ValueError('The spoken answer is too long.')
    if not audio.startswith(b'RIFF'):
        raise ValueError('Ollama did not return audio.')
    return audio


def main(argv=None) -> int:
    """`python -m mtstudio.studio.studio_voice --status` shows what can speak; `--install-kokoro` downloads Kokoro's voice files (about 120 MB)."""
    import argparse
    parser = argparse.ArgumentParser(description=main.__doc__)
    parser.add_argument('--status', action='store_true', help='say which engines can speak here, and what is missing')
    parser.add_argument('--install-kokoro', action='store_true', help='download the Kokoro voice files into output/voices/kokoro')
    parser.add_argument('--url', default='', help='the Ollama address for Phonon (default: this PC)')
    args = parser.parse_args(argv)
    if args.install_kokoro:
        if not kokoro.installed():
            print('The kokoro-onnx package is not installed. Run: pip install kokoro-onnx')
            return 1
        try:
            done = kokoro.install()
        except (ValueError, OSError) as error:
            print(f'Could not download the Kokoro files: {error}')
            return 1
        print('Kokoro is ready.' if kokoro.files_present() else 'Kokoro files are not complete.', 'Downloaded:', ', '.join(done) or 'nothing new (already there)')
    if args.status or not args.install_kokoro:
        for name, row in statuses(args.url or None)['engines'].items():
            print(f'{name}: ' + ('ready' if row['available'] else f'{row["reason"]} {row["hint"]}'.strip()))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
