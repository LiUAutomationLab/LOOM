"""Background jobs: work that takes seconds to minutes (an agent run, a slow evaluator, a web gather) must not hold a request open.

A job is a function run on a thread. It receives its own `Job`, reports progress with `job.update(progress, message)`, and checks
`job.cancelled` between steps, so a person can stop it and it stops at the next safe point rather than being killed half way through
a command. The manager keeps a bounded history, limits how many jobs run at once, and never lets one job's failure reach another.

This is deliberately small and in-process: the Studio server is one process, runs are saved to files as they go (see runs.py), and a
restart marks jobs that were running as lost. A queue service would be more than this needs today.
"""
from __future__ import annotations

import threading
import time
import uuid
from typing import Callable

STATES = ('queued', 'running', 'done', 'failed', 'cancelled')
FINAL = {'done', 'failed', 'cancelled'}


class Job:
    def __init__(self, kind: str, label: str):
        self.id = uuid.uuid4().hex[:10]
        self.kind, self.label = kind, label
        self.status, self.progress, self.message = 'queued', 0.0, ''
        self.result, self.error = None, ''
        self.created, self.started, self.finished = time.time(), None, None
        self._cancel = threading.Event()
        self._lock = threading.Lock()

    @property
    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def update(self, progress: float | None = None, message: str | None = None) -> None:
        with self._lock:
            if progress is not None:
                self.progress = max(0.0, min(1.0, float(progress)))
            if message is not None:
                self.message = str(message)[:300]

    def describe(self) -> dict:
        with self._lock:
            return {'id': self.id, 'kind': self.kind, 'label': self.label, 'status': self.status, 'progress': round(self.progress, 3), 'message': self.message, 'error': self.error,
                    'created': self.created, 'started': self.started, 'finished': self.finished, 'cancel_requested': self.cancelled,
                    'seconds': round((self.finished or time.time()) - self.started, 1) if self.started else 0.0}


class JobManager:
    def __init__(self, workers: int = 2, keep: int = 60):
        self.workers, self.keep = workers, keep
        self._jobs: dict[str, Job] = {}
        self._order: list[str] = []
        self._pending: list[tuple[Job, Callable]] = []
        self._running = 0
        self._lock = threading.Lock()

    def submit(self, kind: str, label: str, work: Callable[[Job], object], *, exclusive_key: str | None = None) -> Job:
        """Queue `work(job)`. With `exclusive_key`, a second job with the same key is refused while one is queued or running."""
        job = Job(kind, label)
        with self._lock:
            if exclusive_key and any(getattr(other, 'key', None) == exclusive_key and other.status not in FINAL for other in self._jobs.values()):
                raise ValueError(f'{label} is already running. Wait for it to finish, or cancel it.')
            job.key = exclusive_key
            self._jobs[job.id] = job
            self._order.append(job.id)
            self._pending.append((job, work))
            while len(self._order) > self.keep:   # forget the oldest finished job, never one still in progress
                old = next((key for key in self._order if self._jobs[key].status in FINAL), None)
                if old is None:
                    break
                self._order.remove(old)
                del self._jobs[old]
        self._start_next()
        return job

    def _start_next(self) -> None:
        with self._lock:
            while self._running < self.workers and self._pending:
                job, work = self._pending.pop(0)
                if job.cancelled:
                    job.status, job.finished = 'cancelled', time.time()
                    continue
                self._running += 1
                threading.Thread(target=self._run, args=(job, work), daemon=True, name=f'job-{job.id}').start()

    def _run(self, job: Job, work: Callable) -> None:
        job.status, job.started = 'running', time.time()
        try:
            job.result = work(job)
            job.status = 'cancelled' if job.cancelled else 'done'
        except Exception as error:   # a job's failure belongs to that job
            job.status, job.error = 'failed', f'{type(error).__name__}: {error}'
        finally:
            job.finished = time.time()
            with self._lock:
                self._running -= 1
            self._start_next()

    def get(self, job_id: str) -> Job:
        if job_id not in self._jobs:
            raise ValueError(f'There is no job {job_id}.')
        return self._jobs[job_id]

    def cancel(self, job_id: str) -> dict:
        job = self.get(job_id)
        if job.status in FINAL:
            return job.describe()
        job._cancel.set()
        if job.status == 'queued':
            with self._lock:
                self._pending = [row for row in self._pending if row[0] is not job]
            job.status, job.finished = 'cancelled', time.time()
        return job.describe()

    def list(self, kind: str | None = None) -> list[dict]:
        return [self._jobs[key].describe() for key in reversed(self._order) if key in self._jobs and kind in (None, self._jobs[key].kind)]

    def wait(self, job_id: str, timeout: float = 30.0) -> dict:
        """For tests and scripts: block until a job is final."""
        job, deadline = self.get(job_id), time.monotonic() + timeout
        while job.status not in FINAL and time.monotonic() < deadline:
            time.sleep(0.02)
        return job.describe()


MANAGER = JobManager()
