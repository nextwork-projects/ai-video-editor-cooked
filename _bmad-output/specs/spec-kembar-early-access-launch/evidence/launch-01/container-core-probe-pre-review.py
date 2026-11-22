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


def main():
    inputs = json.loads((ROOT / 'inputs.json').read_text(encoding='utf-8'))
    if set(inputs['sources']) != EXPECTED:
        raise RuntimeError('Unexpected source snapshot')
    for name, digest in inputs['sources'].items():
        path = ROOT / name
        if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise RuntimeError('Source snapshot differs: ' + name)
    if platform.system() != 'Linux' or os.getuid() != 65534:
        raise RuntimeError('Expected non-root Linux execution')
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
    commands = [[sys.executable, '-B', 'hosted/' + name + '.py', 'demo']
                for name in ('entitlements', 'access', 'admission')]
    commands.append([sys.executable, '-B', '-m', 'unittest', '-v',
                     'hosted.test_projects', 'hosted.test_uploads.UploadTests',
                     'hosted.test_uploads.ValidatorTests'])
    checks = []
    for command in commands:
        started = time.monotonic()
        result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                                encoding='utf-8', timeout=90)
        checks.append({'command': command, 'exit_code': result.returncode,
                       'elapsed_seconds': round(time.monotonic() - started, 6),
                       'stdout': result.stdout, 'stderr': result.stderr})
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    report = {
        'scope': 'Fresh local Linux stdlib core only; not full media-worker acceptance.',
        'baseline_head': inputs['baseline_head'], 'source_sha256': inputs['sources'],
        'runtime': {'python': sys.version, 'platform': platform.platform(),
                    'architecture': platform.machine(), 'uid': os.getuid(),
                    'container_hostname': socket.gethostname()},
        'fresh_home_and_scratch_at_entry': True, 'interfaces': interfaces,
        'interface_flags': flags, 'ipv4_routes': ipv4_routes,
        'unqualified_media_tools': {name: shutil.which(name) for name in
                                   ('node', 'ffmpeg', 'ffprobe', 'chromium')},
        'checks': checks,
        'child_resources': {'user_cpu_seconds': usage.ru_utime,
                            'system_cpu_seconds': usage.ru_stime,
                            'cumulative_child_peak_rss_kib': usage.ru_maxrss,
                            'scope': 'Linux child-process high-water RSS, not container peak or production sizing.'},
        'new_billable_resources': 0,
    }
    print(json.dumps(report, indent=2))
    return int(any(check['exit_code'] != 0 for check in checks))


if __name__ == '__main__':
    raise SystemExit(main())
