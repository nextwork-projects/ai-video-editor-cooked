"""Archived LAUNCH-01 stdlib-only probe; run in the recorded isolated container.

This exercises domain contracts, not the media worker or production services.
The host supplies only an allowlisted source snapshot and no credentials/media.
"""

import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import shutil
import socket
import subprocess
import sys
import time


ROOT = Path('/workspace')
EXPECTED = {
    'hosted/access.py', 'hosted/admission.py', 'hosted/entitlements.py',
    'hosted/projects.py', 'hosted/uploads.py', 'hosted/test_projects.py',
    'hosted/test_uploads.py', 'container-core-probe.py',
}
UNIT_PROGRAM = '''import json, sys, unittest
suite = unittest.defaultTestLoader.loadTestsFromNames([
    "hosted.test_projects", "hosted.test_uploads.UploadTests",
    "hosted.test_uploads.ValidatorTests"])
result = unittest.TextTestRunner(verbosity=2).run(suite)
summary = {"tests_run": result.testsRun, "skipped": len(result.skipped),
           "failures": len(result.failures), "errors": len(result.errors),
           "expected_failures": len(result.expectedFailures),
           "unexpected_successes": len(result.unexpectedSuccesses)}
print(json.dumps(summary))
raise SystemExit(int(summary != {"tests_run": 70, "skipped": 0, "failures": 0,
                                "errors": 0, "expected_failures": 0,
                                "unexpected_successes": 0}))
'''
EXPECTED_COUNTS = {'tests_run': 70, 'skipped': 0, 'failures': 0, 'errors': 0,
                   'expected_failures': 0, 'unexpected_successes': 0}


def perform(report):
    report['stage'] = 'snapshot_inventory'
    if ROOT.is_symlink() or not ROOT.is_dir():
        raise RuntimeError('Expected a real snapshot directory')
    top = list(ROOT.iterdir())
    if set(path.name for path in top) != {'hosted', 'inputs.json', 'container-core-probe.py'} or any(path.is_symlink() for path in top):
        raise RuntimeError('Unexpected snapshot entries or symlink')
    if not (ROOT / 'hosted').is_dir():
        raise RuntimeError('Expected a real hosted source directory')
    children = list((ROOT / 'hosted').iterdir())
    wanted = {Path(name).name for name in EXPECTED if name.startswith('hosted/')}
    if set(path.name for path in children) != wanted or any(path.is_symlink() or not path.is_file() for path in children):
        raise RuntimeError('Unexpected hosted entries or symlink')
    if any(not (ROOT / name).is_file() for name in ('inputs.json', 'container-core-probe.py')):
        raise RuntimeError('Snapshot metadata/probe must be regular files')
    inputs = json.loads((ROOT / 'inputs.json').read_text(encoding='utf-8'))
    if set(inputs['sources']) != EXPECTED:
        raise RuntimeError('Unexpected source snapshot')
    for name, digest in inputs['sources'].items():
        path = ROOT / name
        if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise RuntimeError('Source snapshot differs: ' + name)
    report.update(baseline_head=inputs['baseline_head'], source_sha256=inputs['sources'])
    report['stage'] = 'runtime_preconditions'
    if platform.system() != 'Linux' or os.getuid() != 65534 or not sys.flags.isolated:
        raise RuntimeError('Expected non-root Linux with isolated Python startup (-I)')
    home = Path('/tmp/probe-home')
    marker = Path('/tmp/kembar-core-probe-marker')
    if home.exists() or marker.exists():
        raise RuntimeError('This attempt did not start with fresh scratch/home')
    if os.environ.get('HOME') != str(home):
        raise RuntimeError('Unexpected HOME')
    interfaces = [name for _, name in socket.if_nameindex()]
    flags = {name: int((Path('/sys/class/net') / name / 'flags').read_text(encoding='utf-8').strip(), 16)
             for name in interfaces}
    ipv4_routes = Path('/proc/net/route').read_text(encoding='utf-8').splitlines()[1:]
    if 'lo' not in interfaces or any(flags[name] & 1 for name in interfaces if name != 'lo') or any(line.strip() for line in ipv4_routes):
        raise RuntimeError('Expected only loopback active and no IPv4 routes')
    home.mkdir(mode=0o700)
    marker.write_text('synthetic diagnostic attempt\n', encoding='utf-8')
    report.update(
        runtime={'python': sys.version, 'platform': platform.platform(),
                 'architecture': platform.machine(), 'uid': os.getuid(),
                 'container_hostname': socket.gethostname(), 'isolated_python': bool(sys.flags.isolated)},
        fresh_home_and_scratch_at_entry=True, interfaces=interfaces,
        interface_flags=flags, ipv4_routes=ipv4_routes,
        unqualified_media_tools={name: shutil.which(name) for name in ('node', 'ffmpeg', 'ffprobe', 'chromium')},
    )
    commands = [[sys.executable, '-B', 'hosted/' + name + '.py', 'demo']
                for name in ('entitlements', 'access', 'admission')]
    commands.append([sys.executable, '-B', '-c', UNIT_PROGRAM])
    for index, command in enumerate(commands, 1):
        report['stage'] = 'check_' + str(index)
        started = time.monotonic()
        check = {'command': command, 'exit_code': None, 'stdout': '', 'stderr': '', 'passed': False}
        report['checks'].append(check)
        try:
            result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                                    encoding='utf-8', timeout=90)
            check.update(exit_code=result.returncode, stdout=result.stdout, stderr=result.stderr)
            check['passed'] = result.returncode == 0
            if index == 4:
                check['unit_summary'] = json.loads(result.stdout.splitlines()[-1])
                check['passed'] = check['passed'] and check['unit_summary'] == EXPECTED_COUNTS
            if not check['passed']:
                raise RuntimeError('Command failed or contract test counts differ')
        except subprocess.TimeoutExpired as exc:
            check['stdout'] = exc.stdout.decode('utf-8', errors='replace') if isinstance(exc.stdout, bytes) else exc.stdout or ''
            check['stderr'] = exc.stderr.decode('utf-8', errors='replace') if isinstance(exc.stderr, bytes) else exc.stderr or ''
            check['error'] = 'timeout'
            raise
        finally:
            check['elapsed_seconds'] = round(time.monotonic() - started, 6)
    report['stage'] = 'complete'
    report['success'] = True


def main():
    report = {
        'scope': 'Fresh local Linux stdlib core only; not full media-worker acceptance.',
        'checks': [], 'success': False, 'stage': 'initialization', 'new_billable_resources': 0,
    }
    try:
        perform(report)
    except Exception as exc:
        report['error'] = {'type': type(exc).__name__, 'message': str(exc)}
    if platform.system() == 'Linux':
        usage = resource.getrusage(resource.RUSAGE_CHILDREN)
        report['child_resources'] = {
            'user_cpu_seconds': usage.ru_utime, 'system_cpu_seconds': usage.ru_stime,
            'cumulative_child_peak_rss_kib': usage.ru_maxrss,
            'scope': 'Linux child-process high-water RSS, not container peak or production sizing.',
        }
    print(json.dumps(report, indent=2))
    return int(not report['success'])


if __name__ == '__main__':
    raise SystemExit(main())
