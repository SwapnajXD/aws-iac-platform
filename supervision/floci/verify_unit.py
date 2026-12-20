#!/usr/bin/python3
"""Syntax validation only. Stubs are never installed or executed; no service bus."""
from pathlib import Path
import shutil
import subprocess
import tempfile


def main():
    with tempfile.TemporaryDirectory(prefix='floci-phase1-unit-') as directory:
        root = Path(directory)
        units = root / 'etc/systemd/system'
        units.mkdir(parents=True)
        binaries = root / 'usr/bin'
        binaries.mkdir(parents=True)
        for name in ('python3', 'true'):
            path = binaries / name
            path.write_text('#!/bin/sh\nexit 0\n')
            path.chmod(0o755)
        shutil.copyfile(Path(__file__).with_name('floci-persistent.service'), units / 'floci-persistent.service')
        for name in ('docker', 'tailscaled', 'floci-observability-firewall'):
            (units / (name + '.service')).write_text(
                '[Unit]\nDefaultDependencies=no\n[Service]\nType=oneshot\n'
                'RemainAfterExit=yes\nExecStart=/usr/bin/true\n')
        for name in ('sysinit', 'basic', 'shutdown', 'network-online', 'multi-user'):
            (units / (name + '.target')).write_text('[Unit]\nDefaultDependencies=no\n')
        result = subprocess.run(['systemd-analyze', 'verify', '--root=' + directory,
                                 'floci-persistent.service'], check=False)
        if result.returncode == 0:
            print('PASS staged unit syntax; dependencies/executables are inert validation stubs')
        return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
