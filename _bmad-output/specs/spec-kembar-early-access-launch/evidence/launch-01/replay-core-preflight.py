"""Replay this fixed local Docker diagnostic; create only new private evidence.

No parameters select jobs, accounts, providers or media. This is an archived
one-off procedure for the recorded Docker Desktop ARM64 target, not an app API.
"""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import re
import subprocess
import tempfile
import time
import uuid


EVIDENCE = Path(__file__).resolve().parent
REPOSITORY = EVIDENCE.parents[4]
DOCKER = ['docker', '--context', 'desktop-linux']
TEMP_ROOT = '/private/var/folders/8y/c5tr4l3x2ds7l25n67tfv7mw0000gn/T/opencode'
SOURCES = {'hosted/access.py', 'hosted/admission.py', 'hosted/entitlements.py',
           'hosted/projects.py', 'hosted/uploads.py', 'hosted/test_projects.py',
           'hosted/test_uploads.py', 'container-core-probe.py'}
COUNTS = {'tests_run': 70, 'skipped': 0, 'failures': 0, 'errors': 0,
          'expected_failures': 0, 'unexpected_successes': 0}
TIMEOUT_CASE = '''import runpy, subprocess, sys
from unittest.mock import patch
probe = runpy.run_path("/workspace/container-core-probe.py", run_name="diagnostic_module")
calls = 0
original_run = subprocess.run
def simulate(command, **kwargs):
    global calls
    if command[:2] != [sys.executable, "-B"]:
        return original_run(command, **kwargs)
    calls += 1
    if calls == 1:
        return subprocess.CompletedProcess(command, 0, stdout="completed before timeout", stderr="")
    raise subprocess.TimeoutExpired(command, 90, output=b"partial stdout", stderr=b"partial stderr")
with patch.object(subprocess, "run", side_effect=simulate):
    raise SystemExit(probe["main"]())
'''
SKIP_CASE = '''import json, runpy, subprocess, sys
from unittest.mock import patch
probe = runpy.run_path("/workspace/container-core-probe.py", run_name="diagnostic_module")
calls = 0
original_run = subprocess.run
def simulate(command, **kwargs):
    global calls
    if command[:2] != [sys.executable, "-B"]:
        return original_run(command, **kwargs)
    calls += 1
    summary = {"tests_run": 70, "skipped": 1, "failures": 0, "errors": 0,
               "expected_failures": 0, "unexpected_successes": 0}
    return subprocess.CompletedProcess(command, 0, stdout=json.dumps(summary) if calls == 4 else "demo", stderr="")
with patch.object(subprocess, "run", side_effect=simulate):
    raise SystemExit(probe["main"]())
'''


def docker_json(arguments):
    return json.loads(subprocess.check_output(DOCKER + arguments, text=True, encoding='utf-8', timeout=20))


def snapshot(output, sources, baseline, case):
    root = output / 'snapshot'
    (root / 'hosted').mkdir(parents=True)
    for name, digest in sources.items():
        if name == 'container-core-probe.py':
            data = (EVIDENCE / name).read_bytes()
        else:
            data = subprocess.check_output(['git', 'show', baseline + ':' + name], cwd=REPOSITORY, timeout=20)
        if hashlib.sha256(data).hexdigest() != digest:
            raise RuntimeError('Archived source hash differs: ' + name)
        target = root / name
        target.write_bytes(data)
        target.chmod(0o444)
    (root / 'inputs.json').write_text(json.dumps({'baseline_head': baseline, 'sources': sources}), encoding='utf-8')
    (root / 'inputs.json').chmod(0o444)
    if case == 'unexpected_file':
        (root / 'hosted/__init__.py').write_text('raise RuntimeError("UNRECORDED_INIT_EXECUTED")\n', encoding='utf-8')
        (root / 'hosted/__init__.py').chmod(0o444)
    if case == 'ancestor_symlink':
        (root / 'hosted').rename(output / 'unmounted-hosted')
        (root / 'hosted').symlink_to('/unmounted-reference', target_is_directory=True)
    else:
        (root / 'hosted').chmod(0o555)
    root.chmod(0o555)
    return root


def attempt(output, source, image, image_id, run_id, number, case):
    cid = None
    record = {'case': case, 'commands': [], 'passed': False, 'cleanup_removed': False}
    started = time.monotonic()
    try:
        payload = ['python', '-I', '-B', '/workspace/container-core-probe.py']
        if case in ('timeout', 'skip'):
            payload = ['python', '-I', '-B', '-c', TIMEOUT_CASE if case == 'timeout' else SKIP_CASE]
        command = DOCKER + ['create', '--platform', 'linux/arm64', '--name', run_id + '-' + str(number),
            '--label', 'kembar.release.run=' + run_id, '--network', 'none', '--read-only', '--user', '65534:65534',
            '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges:true', '--cpus', '2', '--memory', '1g',
            '--memory-swap', '1g', '--pids-limit', '128', '--tmpfs', '/tmp:rw,nosuid,nodev,noexec,size=128m,mode=1777',
            '--mount', 'type=bind,source=' + str(source) + ',target=/workspace,readonly', '--workdir', '/workspace',
            '--env', 'HOME=/tmp/probe-home', '--env', 'XDG_CACHE_HOME=/tmp/probe-home/.cache',
            '--env', 'PYTHONDONTWRITEBYTECODE=1', image] + payload
        record['commands'].append(command)
        cid = subprocess.check_output(command, text=True, encoding='utf-8', timeout=30).strip()
        if not re.fullmatch(r'[0-9a-f]{64}', cid):
            raise RuntimeError('Unexpected container identifier')
        record['container_id'] = cid
        detail = docker_json(['inspect', cid])[0]
        hc, mounts = detail['HostConfig'], detail['Mounts']
        if (detail['Image'] != image_id or detail['Config']['Labels'].get('kembar.release.run') != run_id
                or detail['Config']['User'] != '65534:65534' or not hc['ReadonlyRootfs'] or hc['NetworkMode'] != 'none'
                or hc['Memory'] != 1073741824 or hc['MemorySwap'] != 1073741824 or hc['NanoCpus'] != 2000000000
                or hc['PidsLimit'] != 128 or hc['Privileged'] or 'ALL' not in hc['CapDrop']
                or 'no-new-privileges:true' not in hc['SecurityOpt'] or len(mounts) != 1
                or mounts[0]['Destination'] != '/workspace' or mounts[0]['RW']):
            raise RuntimeError('Container identity or isolation differs')
        record['isolation'] = {key: hc.get(key) for key in ('ReadonlyRootfs', 'NetworkMode', 'Memory', 'MemorySwap',
            'NanoCpus', 'PidsLimit', 'CapDrop', 'SecurityOpt', 'Privileged', 'Tmpfs')}
        command = DOCKER + ['start', '--attach', cid]
        record['commands'].append(command)
        result = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', timeout=150)
        (output / 'stdout.txt').write_text(result.stdout, encoding='utf-8')
        (output / 'stderr.txt').write_text(result.stderr, encoding='utf-8')
        state = docker_json(['inspect', cid, '--format', '{{json .State}}'])
        record.update(process_exit_code=state['ExitCode'], oom_killed=state['OOMKilled'])
        if not result.stdout.strip():
            raise RuntimeError('No structured probe output; consult raw logs and container exit/OOM fields')
        report = json.loads(result.stdout)
        record['report'] = report
        if case == 'positive':
            record['passed'] = (state['ExitCode'] == 0 and report['success'] and len(report['checks']) == 4
                and all(check['passed'] for check in report['checks']) and report['checks'][-1]['unit_summary'] == COUNTS)
        elif case in ('unexpected_file', 'ancestor_symlink'):
            record['passed'] = (state['ExitCode'] == 1 and not report['success'] and not report['checks']
                and report['stage'] == 'snapshot_inventory' and report['error']['type'] == 'RuntimeError'
                and 'UNRECORDED_INIT_EXECUTED' not in result.stdout)
        elif case == 'timeout':
            record['passed'] = (state['ExitCode'] == 1 and not report['success'] and len(report['checks']) == 2
                and report['checks'][0]['stdout'] == 'completed before timeout'
                and report['checks'][1]['error'] == 'timeout' and report['checks'][1]['stdout'] == 'partial stdout'
                and report['checks'][1]['stderr'] == 'partial stderr' and report['error']['type'] == 'TimeoutExpired')
        else:
            record['passed'] = (state['ExitCode'] == 1 and not report['success'] and len(report['checks']) == 4
                and report['checks'][-1]['exit_code'] == 0 and not report['checks'][-1]['passed']
                and report['checks'][-1]['unit_summary']['skipped'] == 1)
        record['passed'] = record['passed'] and not state['OOMKilled']
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as exc:
        record['error'] = {'type': type(exc).__name__, 'message': str(exc)}
    finally:
        try:
            if cid and re.fullmatch(r'[0-9a-f]{64}', cid):
                owner = subprocess.run(DOCKER + ['inspect', cid, '--format', '{{index .Config.Labels "kembar.release.run"}}'],
                                       capture_output=True, text=True, encoding='utf-8', timeout=20)
                if owner.returncode == 0 and owner.stdout.strip() == run_id:
                    command = DOCKER + ['container', 'rm', '--force', cid]
                    record['commands'].append(command)
                    removed = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', timeout=30)
                    record['cleanup_removed'] = removed.returncode == 0 and removed.stdout.strip() == cid
        except (OSError, subprocess.SubprocessError) as exc:
            record['cleanup_error'] = {'type': type(exc).__name__, 'message': str(exc)}
        record['elapsed_seconds'] = round(time.monotonic() - started, 6)
        (output / 'result.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    return record


def main():
    endpoint = docker_json(['context', 'inspect', 'desktop-linux', '--format', '{{json .Endpoints.docker.Host}}'])
    engine = docker_json(['info', '--format', '{{json .}}'])
    if not endpoint.startswith('unix://') or engine['OSType'] != 'linux' or engine['Architecture'] not in ('aarch64', 'arm64'):
        raise RuntimeError('Only the recorded local Linux ARM64 Docker Desktop target is permitted')
    expected = json.loads((EVIDENCE / 'source-snapshot-reviewed.json').read_text(encoding='utf-8'))
    if set(expected['sources']) != SOURCES or not re.fullmatch(r'[0-9a-f]{40}', expected['baseline_head']):
        raise RuntimeError('Unexpected source provenance')
    acquired = json.loads((EVIDENCE / 'image-acquisition.json').read_text(encoding='utf-8'))['image']
    image = acquired['RepoDigests'][0]
    if not re.fullmatch(r'python@sha256:[0-9a-f]{64}', image):
        raise RuntimeError('Expected the recorded immutable Python image')
    if docker_json(['image', 'inspect', image])[0]['Id'] != acquired['Id']:
        raise RuntimeError('Recorded image is not cached unchanged; no automatic pull is performed')
    output = Path(tempfile.mkdtemp(prefix='kembar-core-reviewed-', dir=TEMP_ROOT))
    run_id = 'kembar-core-reviewed-' + uuid.uuid4().hex[:12]
    records = []
    report = {'executed_utc': datetime.now(timezone.utc).isoformat(), 'run_id': run_id, 'image_digest': image, 'baseline_head': expected['baseline_head'],
        'source_sha256': expected['sources'], 'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'cases': records, 'scope': 'Two real stdlib-core passes plus four diagnostic fault cases; not media-worker acceptance.'}
    try:
        for number, case in enumerate(('positive', 'positive', 'unexpected_file', 'ancestor_symlink', 'timeout', 'skip'), 1):
            case_output = output / ('case-' + str(number))
            case_output.mkdir(mode=0o700)
            source = snapshot(case_output, expected['sources'], expected['baseline_head'], case)
            records.append(attempt(case_output, source, image, acquired['Id'], run_id, number, case))
            (output / 'replay-results.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError) as exc:
        report['error'] = {'type': type(exc).__name__, 'message': str(exc)}
        (output / 'replay-results.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'evidence_directory': str(output), 'run_id': run_id,
                      'cases': [{key: item.get(key) for key in ('case', 'process_exit_code', 'passed', 'cleanup_removed', 'error')} for item in records]}, indent=2))
    return int('error' in report or len(records) != 6 or not all(item['passed'] and item['cleanup_removed'] for item in records))


if __name__ == '__main__':
    raise SystemExit(main())
