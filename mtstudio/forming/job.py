"""Runs one study in its own process, so the studio server is never slowed down: `python -m mtstudio.forming.job <config.json> <folder>`.
Progress goes to <folder>/status.json, the result to <folder>/result.json and the trained model to <folder>/model.pkl."""
import json
import sys
import time
import traceback
from pathlib import Path

from mtstudio.forming import study


def main(config_path, folder):
    folder = Path(folder)
    status = folder / 'status.json'
    last = [0.0]

    def write(state, **extra):
        status.write_text(json.dumps({'state': state, 'updated': time.time(), **extra}), encoding='utf-8')

    def progress(stage, done, total):
        if time.time() - last[0] > 0.25 or done == total:
            last[0] = time.time()
            write('running', stage=stage, done=done, total=total)

    try:
        config = json.loads(Path(config_path).read_text(encoding='utf-8'))
        write('running', stage='Starting', done=0, total=1)
        result = study.run(config, progress, model_path=str(folder / 'model.pkl'))
        (folder / 'result.json').write_text(json.dumps(result), encoding='utf-8')
        write('done')
    except Exception as error:   # reported to the screen, with the traceback kept for the log
        write('error', message=str(error) or type(error).__name__, trace=traceback.format_exc()[-1500:])


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
