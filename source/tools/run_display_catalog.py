"""Run a resumable full parameter display inventory on isolated desktops.

Use an immutable external native build and an already collected host metadata
file. Shipped Palette files are discovered from the selected installation.
Failed batches are retried one component at a time, without touching an existing
TouchDesigner process. All sessions, plans and reports remain outside the repo.
"""
from __future__ import annotations
import sys
sys.dont_write_bytecode = True

import argparse
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
import hashlib
import json
import os
from pathlib import Path
from contextlib import contextmanager
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]


def require(condition, message):
    if not condition:
        raise ValueError(message)


@contextmanager
def inventory_lock(path):
    import msvcrt
    with path.open('a+b') as lock:
        lock.seek(0)
        if not lock.read(1):
            lock.write(b'0')
            lock.flush()
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


def read_report(path, exit_code, task, hashes, inputs):
    try:
        data = json.loads(path.read_text('utf-8'))
        types = [row['type'] for row in data['components']]
        good = (exit_code == 0 and data.get('finished') is True and not data['errors']
                and data['inputHashes'] == hashes and data['collectorSHA256'] == inputs['collectorSHA256']
                and len(types) == len(set(types)) == len(task['items']) and set(types) == set(task['items']))
        return bool(good), data
    except (OSError, ValueError, KeyError, TypeError):
        return False, None


def save(path, data):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    temporary.replace(path)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze_source(source, directory):
    """Keep running fixtures independent of subsequent repository edits."""
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / source.name
    if destination.exists():
        require(digest(destination) == digest(source), 'Frozen source changed; use a fresh run name')
    else:
        with destination.open('xb') as stream:
            stream.write(source.read_bytes())
    require(digest(destination) == digest(source), 'Source changed while freezing')
    return destination


def parallel_inventory(args, build, journal, state, collector, runner, hashes, resources, inputs, items):
    # One coordinator owns the checkpoint. Workers write only their own session
    # and log; a batch enters results only after its process exit and frozen
    # resources have all been verified.
    active = state.setdefault('runningTasks', [])
    if active:
        require(args.recover_stopped, 'Inspect previous processes before recovering pending sessions')
        prefix = str(build / (args.name + '-session-')).replace("'", "''")
        query = ("Get-CimInstance Win32_Process | Where-Object { "
                 "$_.Name -in @('python.exe','TouchDesigner.exe','TDChineseLauncher.exe') "
                 "-and $_.CommandLine -and $_.CommandLine.IndexOf('" + prefix +
                 "', [StringComparison]::OrdinalIgnoreCase) -ge 0 } | Select-Object -ExpandProperty ProcessId")
        alive = subprocess.check_output(['powershell.exe', '-NoProfile', '-NonInteractive',
                                         '-Command', query], text=True).strip()
        require(not alive, 'Previous owned test processes are still active: ' + alive)
        state['tasks'][0:0] = [row['task'] for row in active]
        state.setdefault('interruptedSessions', []).extend(active)
        active.clear()
        save(journal, state)
    futures = {}
    number = len(state['attempts']) + 1

    def execute(job):
        task = job['task']
        session = Path(job['root'])
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONIOENCODING='utf-8',
                   TDCH_TEST_DISPLAY_KIND=task['kind'], TDCH_TEST_FAMILY=task['family'],
                   TDCH_TEST_DISPLAY_ITEMS=json.dumps(task['items']), TDCH_TEST_DISPLAY_MENUS='1')
        command = [sys.executable, '-B', str(runner), '--installation', str(args.installation),
                   '--root', str(session), '--script', str(collector), '--timeout', str(args.timeout)]
        start = time.time()
        result = subprocess.run(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        session.with_suffix('.log').write_bytes(result.stdout)
        report = session / 'parameter-display-catalog.json'
        require(hashes == {name: digest(build / name) for name in resources}, 'Frozen resources changed during host run')
        require(inputs['collectorSHA256'] == digest(collector) and inputs['runnerSHA256'] == digest(runner), 'Frozen fixtures changed during host run')
        good, data = read_report(report, result.returncode, task, hashes, inputs)
        return result.returncode, bool(good), round(time.time() - start, 2), report, data

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        while state['tasks'] or futures:
            stopping = (build / (args.name + '.stop')).is_file()
            if stopping and not futures:
                state['status'] = 'stopped'
                state['completedCount'] = sum(row['count'] for row in state['results'])
                save(journal, state)
                return 4
            while state['tasks'] and len(futures) < args.workers and not stopping:
                require(hashes == {name: digest(build / name) for name in resources}, 'Frozen build resources changed')
                require(inputs['collectorSHA256'] == digest(collector), 'Collector changed during inventory')
                require(inputs['runnerSHA256'] == digest(runner), 'Host runner changed during inventory')
                session = build / (args.name + '-session-' + str(number).zfill(4))
                while session.exists():
                    number += 1
                    session = build / (args.name + '-session-' + str(number).zfill(4))
                job = {'number': number, 'root': str(session), 'task': state['tasks'].pop(0)}
                number += 1
                active.append(job)
                save(journal, state)
                print(json.dumps({'start': job['number'], 'items': job['task']['items'],
                                  'workers': args.workers}), flush=True)
                futures[pool.submit(execute, job)] = job
            done, _ = wait(futures, timeout=30, return_when=FIRST_COMPLETED)
            for future in done:
                job = futures.pop(future)
                code, good, seconds, report, data = future.result()
                task = job['task']
                state['attempts'].append(dict(task, root=job['root'], exitCode=code,
                                              successful=good, seconds=seconds))
                active.remove(job)
                if good:
                    state['results'].append({'catalog': str(report), 'count': len(data['components'])})
                elif len(task['items']) > 1:
                    state['tasks'].extend(dict(task, items=[item]) for item in task['items'])
                else:
                    state['errors'].append(dict(task, root=job['root'], exitCode=code))
                save(journal, state)
                print(json.dumps({'finished': job['number'], 'successful': good,
                                  'completed': sum(row['count'] for row in state['results']),
                                  'selected': len(items)}), flush=True)
    state['status'] = 'completed-with-errors' if state['errors'] else 'completed'
    state['completedCount'] = sum(row['count'] for row in state['results'])
    save(journal, state)
    return 3 if state['errors'] else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--installation', type=Path, required=True)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--metadata', type=Path, required=True)
    parser.add_argument('--kind', choices=('builtin', 'palette', 'all'), default='all')
    parser.add_argument('--batch-size', type=int, default=4)
    parser.add_argument('--timeout', type=int, default=900)
    parser.add_argument('--limit', type=int, default=0, help='Optional smoke run; zero inventories the full catalog')
    parser.add_argument('--name', default='full-display')
    parser.add_argument('--workers', type=int, default=1, help='One to four independent host sessions')
    parser.add_argument('--recover-stopped', action='store_true', help='Recover interrupted parallel sessions after verifying no owned process is live')
    args = parser.parse_args()
    build = args.build.resolve()
    if build == ROOT or ROOT in build.parents or args.batch_size < 1 or args.timeout < 30 or args.limit < 0 or not 1 <= args.workers <= 4:
        parser.error('Use an external build, a positive batch size and at least 30 seconds per owned process')
    if not 1 <= len(args.name) <= 64 or any(char not in 'abcdefghijklmnopqrstuvwxyz0123456789-' for char in args.name):
        parser.error('Use a lowercase, hyphenated run name')
    build.mkdir(parents=True, exist_ok=True)
    with inventory_lock(build / (args.name + '.lock')):
        return inventory(args, build)


def inventory(args, build):
    collector = freeze_source(Path(__file__).with_name('collect_parameter_display.py'),
                              build / (args.name + '-sources'))
    runner = freeze_source(ROOT / 'source/tests/run_host.py',
                           build / (args.name + '-sources'))
    resources = ['TDChinese.dll', 'translations/dictionary_zh.json', 'compatibility/native-ui-v1.sig',
                 'compatibility/palette-ui-v1.templates']
    hashes = {name: digest(build / name) for name in resources}
    inputs = {'resources': hashes, 'collectorSHA256': digest(collector),
              'runnerSHA256': digest(runner), 'metadataSHA256': digest(args.metadata),
              'installation': str(args.installation.resolve()), 'kind': args.kind,
              'limit': args.limit, 'batchSize': args.batch_size}
    if args.workers > 1:
        inputs['workers'] = args.workers
    metadata = json.loads(args.metadata.read_text('utf-8'))
    items = []
    if args.kind in ('builtin', 'all'):
        require(not metadata['errors'] and len(metadata['operators']) == metadata['catalogCount'], 'Incomplete host metadata')
        items.extend(('builtin', node['family'], node['type']) for node in metadata['operators'])
    if args.kind in ('palette', 'all'):
        palette = args.installation / 'Samples/Palette'
        items.extend(('palette', 'Palette', path.relative_to(palette).as_posix())
                     for path in sorted(palette.rglob('*.tox')))
    require(items and len(set(items)) == len(items), 'Empty or duplicate catalog')
    total = len(items)
    if args.limit:
        items = items[:args.limit]
    journal = build / (args.name + '.json')
    if journal.exists():
        state = json.loads(journal.read_text('utf-8'))
        require(state['inputs'] == inputs, 'Build or collector changed; use a fresh run name')
    else:
        tasks = []
        for kind in ('builtin', 'palette'):
            families = sorted({family for group, family, _ in items if group == kind})
            for family in families:
                selected = [item for group, category, item in items if group == kind and category == family]
                for offset in range(0, len(selected), args.batch_size):
                    tasks.append({'kind': kind, 'family': family, 'items': selected[offset:offset + args.batch_size]})
        if args.kind == 'all':
            # Visit factory UI alongside built-ins, rather than postponing it
            # until every built-in menu state has finished.
            queues = [[task for task in tasks if task['kind'] == kind]
                      for kind in ('builtin', 'palette')]
            tasks = [queue[index] for index in range(max(map(len, queues)))
                     for queue in queues if index < len(queue)]
        state = {'inputs': inputs, 'fullCatalogCount': total, 'selectedCount': len(items),
                 'tasks': tasks, 'results': [], 'attempts': [], 'errors': [], 'status': 'running'}
        save(journal, state)
    return parallel_inventory(args, build, journal, state, collector, runner,
                              hashes, resources, inputs, items)


if __name__ == '__main__':
    raise SystemExit(main())
