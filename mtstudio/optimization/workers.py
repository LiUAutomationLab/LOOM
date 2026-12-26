"""Designs built side by side in separate processes (OPT-034).

One Studio build is mostly one core (Python and the kernel hold the interpreter lock), so threads gain little: on the Table, 16 designs took
4.4 s with one thread and 4.0 s with three. Worker processes each have their own interpreter and kernel. Each worker reads the model once,
when it starts (a few seconds: the price of a pool, worth it when a design takes a second or more), then builds every design it is sent.
Stop kills the workers at once, so the designs being built end with the run.
"""
from __future__ import annotations

import multiprocessing
import os
import time

_EVALUATE = None


def _start(root, study):
    global _EVALUATE
    from pathlib import Path
    from mtstudio.optimization.mt_adapter import make_evaluator
    _EVALUATE = make_evaluator(Path(root), study, build_key=f'optimise-worker:{os.getpid()}', pool=False)


def _build(inputs):
    started = time.perf_counter()
    try:
        return 'ok', {k: float(v) for k, v in _EVALUATE(dict(inputs)).items()}, time.perf_counter() - started
    except Exception as exc:   # a failed design is data
        return 'error', f'{type(exc).__name__}: {exc}', time.perf_counter() - started


class Builders:
    """`count` worker processes building designs of one study's model."""

    def __init__(self, root, study, count):
        context = multiprocessing.get_context('spawn')
        self.count = count
        self.pool = context.Pool(count, initializer=_start, initargs=(str(root), study))

    def build(self, points, cancelled=lambda: False):
        """[(status, outputs or error, seconds)] for each point, in order. When `cancelled` turns true the workers are killed and every
        design not finished is 'Stopped while this design was being built'."""
        handles = [self.pool.apply_async(_build, (dict(p),)) for p in points]
        out = []
        for handle in handles:
            while not handle.ready():
                if cancelled():
                    self.close(kill=True)
                    return out + [('error', 'Stopped while this design was being built', 0.0)] * (len(points) - len(out))
                handle.wait(0.2)
            out.append(handle.get())
        return out

    def close(self, kill=False):
        if self.pool is None:
            return
        if kill:
            self.pool.terminate()
        else:
            self.pool.close()
        self.pool.join()
        self.pool = None
