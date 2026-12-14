"""Schedule independent MT geometry branches, publishing values in declaration order."""
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
import time

from mtstudio.kernel import native_workers
from mtstudio.language.mt_cancel import BuildCancelled, CURRENT


def independent_modules(runtime, statements, start, env, scopes, definition, path):
    if native_workers.LIMIT < 2 or not native_workers.interactive():
        return {}
    from mtstudio.kernel.kernel_options import SERIAL
    if SERIAL:
        return {}
    from mtstudio.language.mt_compute import _refs, ComputeRuntime, Datum
    from mtstudio.language.mt_composites import method_class
    from mtstudio.language.point_line_evaluator import method_operation
    completed_names, group, preparing = set(), [], []
    for index in range(start, len(statements)):
        row = statements[index]
        if row['kind'] != 'module' or row['id'] in completed_names or completed_names & _refs(row['bindings'], set()):
            break
        try:
            child = method_class(runtime.catalog, row['class'])
        except (ValueError, KeyError):
            break
        operation = method_operation(child)
        if child.get('mt_body'):
            break
        if operation in native_workers.BRANCH_OPERATIONS:
            branch = [*preparing, (index, row)]
            group.append(branch)
            completed_names.update(item['id'] for _, item in branch)
            preparing = []
            if len(group) == native_workers.LIMIT:
                break
        elif group and operation in ('pointXYZ', 'pointOffset', 'lineBetweenPoints', 'box', 'circleProfile', 'standardPlane'):
            preparing.append((index, row))
        else:
            break
    if len(group) < 2:
        return {}

    def evaluate(branch):
        branch_scopes = {scope: dict(values) for scope, values in scopes.items()}
        branch_env = {**env, **{scope: Datum('Record', values) for scope, values in branch_scopes.items()}}
        branch_env['geometryObjects'] = branch_env['geometry']
        completed = {}
        for index, row in branch:
            worker = ComputeRuntime(runtime.catalog)
            worker.indices = list(runtime.indices)
            scope = row.get('scope', 'geometry')
            local = branch_scopes[scope]
            started = time.perf_counter()
            worker.execute([row], branch_env, branch_scopes, definition, path, (), local, scope)
            completed[index] = worker, local[row['id']], time.perf_counter() - started
        return completed

    token = CURRENT.get()
    with ThreadPoolExecutor(max_workers=len(group)) as pool:
        futures = [pool.submit(copy_context().run, evaluate, branch) for branch in group]
        results = {}
        for branch, future in zip(group, futures):
            if token.cancelled.is_set():
                raise BuildCancelled('Build cancelled')
            try:
                results.update(future.result())
            except BuildCancelled:
                raise
            except (ValueError, KeyError, TypeError):
                # Replay failed pure features in the ordinary diagnostic path.
                results.update((index, None) for index, _ in branch)
        return results
