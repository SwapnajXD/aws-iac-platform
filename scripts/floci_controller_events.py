#!/usr/bin/env python3
"""Allowlisted local outbox and forced-command SSH event receiver. No cloud access."""
import argparse
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time

LIMIT = 1024
MAX_BYTES = 2048
STATES = {'plan': {'started', 'planned', 'failed'}, 'apply': {'started', 'applied', 'failed'},
          'verify': {'started', 'accepted', 'failed'}}


def validate(event, now=None):
    now = time.time() if now is None else now
    if set(event) != {'schema', 'run', 'release', 'source_commit', 'stage', 'status', 'time', 'deadline'}:
        raise ValueError('Unexpected event fields')
    if (type(event['schema']) is not int or event['schema'] != 1 or not isinstance(event['run'], str)
            or not re.fullmatch(r'[0-9]{1,12}-[0-9]{1,4}', event['run'])
            or event['release'] not in {'A', 'B'}
            or not re.fullmatch(r'[0-9a-f]{40}', event['source_commit'])
            or event['stage'] not in STATES or event['status'] not in STATES[event['stage']]):
        raise ValueError('Invalid event identity/state')
    for field in ('time', 'deadline'):
        value = event[field]
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError('Invalid event clock')
    if event['time'] > now + 60 or event['deadline'] > event['time'] + 1801:
        raise ValueError('Invalid event deadline')
    if event['status'] in {'started', 'planned', 'applied'} and not event['deadline']:
        raise ValueError('Active operation needs a deadline')
    return event


def encoded(event):
    return (json.dumps(event, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()


def private_directory(path, mode=0o700):
    path = Path(path)
    if not path.is_absolute() or path.is_symlink():
        raise ValueError('Absolute owned directory required')
    path.mkdir(mode=mode, parents=True, exist_ok=True)
    info = path.stat()
    if info.st_uid != os.getuid() or info.st_mode & 0o022:
        raise ValueError('Unsafe directory ownership/permissions')
    return path


def read_owned(path, limit=MAX_BYTES):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise ValueError('Unsafe/oversized record')
        return stream.read(limit + 1)


def atomic(path, data, mode=0o640):
    path = Path(path)
    fd, name = tempfile.mkstemp(prefix='.' + path.name + '.', dir=path.parent)
    temporary = Path(name)
    os.fchmod(fd, mode)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if temporary.exists():
            temporary.unlink()


def store(directory, event, now=None):
    """Immutable, content-addressed records make ACK loss safe to retry."""
    now = time.time() if now is None else now
    validate(event, now)
    directory = private_directory(directory, 0o750)
    body = encoded(event)
    key = hashlib.sha256(body).hexdigest()
    with (directory / '.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        path = directory / (key + '.jsonl')
        if path.exists():
            if read_owned(path) != body:
                raise ValueError('Event collision')
            return key
        files = list(directory.glob('*.jsonl'))
        # Never evict undelivered outbox records. Receiver pruning is explicit.
        if len(files) >= LIMIT:
            raise ValueError('Event directory full; reconcile retention')
        atomic(path, body)
    return key


def record(config, run, release, source_commit, stage, status, deadline=0):
    """Optional telemetry never changes deployment authorization or outcome."""
    directory = config.get('observability_events_outbox')
    if not directory:
        return True
    try:
        path = Path(directory).resolve()
        checkout = Path(__file__).resolve().parents[1]
        if path == checkout or checkout in path.parents:
            raise ValueError('Outbox must be outside checkout')
        event = dict(schema=1, run=run, release=release, source_commit=source_commit,
                     stage=stage, status=status, time=time.time(), deadline=deadline)
        store(path, event)
        return True
    except Exception:
        print('Observability event queue unavailable; deployment guards unchanged.', file=sys.stderr)
        return False


def deliver(outbox, ssh_config, host):
    directory = private_directory(outbox)
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,100}', host):
        raise ValueError('SSH alias required')
    config = Path(ssh_config)
    if not config.is_absolute() or config.stat().st_mode & 0o077:
        raise ValueError('Private SSH config required')
    with (directory / '.delivery.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for path in sorted(directory.glob('*.jsonl'))[:LIMIT]:
            body = read_owned(path)
            validate(json.loads(body))
            key = hashlib.sha256(body).hexdigest()
            if path.name != key + '.jsonl':
                raise ValueError('Outbox identity mismatch')
            result = subprocess.run(['ssh', '-F', str(config), '-o', 'BatchMode=yes', '-o',
                                     'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=5',
                                     host, 'floci-event'], input=body, capture_output=True, timeout=15)
            if result.returncode != 0 or result.stdout.strip() != key.encode():
                raise ValueError('Delivery unacknowledged; retain outbox')
            path.unlink()


def receive(inbox):
    if os.environ.get('SSH_ORIGINAL_COMMAND') != 'floci-event':
        raise ValueError('Only the forced event command is authorized')
    body = sys.stdin.buffer.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError('Oversized event')
    event = validate(json.loads(body))
    print(store(inbox, event), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='operation', required=True)
    receiver = sub.add_parser('receive')
    receiver.add_argument('--inbox', required=True)
    sender = sub.add_parser('deliver')
    sender.add_argument('--outbox', required=True)
    sender.add_argument('--ssh-config', required=True)
    sender.add_argument('--host', required=True)
    args = parser.parse_args()
    try:
        if args.operation == 'receive':
            receive(args.inbox)
        else:
            deliver(args.outbox, args.ssh_config, args.host)
    except Exception:
        print('Event transport failed; inspect private configuration/outbox.', file=sys.stderr)
        sys.exit(1)
