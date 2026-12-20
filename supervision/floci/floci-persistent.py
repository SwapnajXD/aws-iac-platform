#!/usr/bin/python3
"""Floci-only supervisor. No AWS APIs, creation, policy changes, or force kill.

Exit 78 latches configuration/health/maintenance failures. Exit 1 permits bounded
systemd retry on dependency timeout or unexpected container exit. CLI inventory
and check are read-only with respect to Docker, networking and emulator data.
"""
import argparse
import fcntl
import hashlib
import http.client
import ipaddress
import json
import os
from pathlib import Path
import re
import signal
import socket
import stat
import subprocess
import sys
import time

PERMANENT = 78
UNIT = 'floci-persistent.service'
STATE = Path('/var/lib/floci-persistent')
RUNTIME = Path('/run/floci-persistent')
OWNER_UID = 0
HOST_FIELDS = ('RestartPolicy', 'PortBindings', 'NetworkMode', 'Privileged',
               'CapAdd', 'CapDrop', 'SecurityOpt', 'Devices', 'DeviceRequests',
               'PidMode', 'IpcMode', 'UTSMode', 'UsernsMode', 'ReadonlyRootfs',
               'Binds', 'Tmpfs', 'Dns', 'ExtraHosts', 'CgroupnsMode')


class Failure(Exception):
    def __init__(self, reason, code=PERMANENT):
        super().__init__(reason)
        self.code = code


class Detached(Exception):
    def __init__(self, code=PERMANENT):
        self.code = code


def require(ok, reason):
    if not ok:
        raise Failure(reason)


def secure_read(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_uid == OWNER_UID
                and stat.S_IMODE(info.st_mode) == 0o600 and info.st_size <= 1048576,
                'private file ownership/mode/size mismatch')
        with os.fdopen(fd, closefd=False) as stream:
            return json.load(stream)
    finally:
        os.close(fd)


def write_private(path, value):
    # Parent directories are installed/managed by root; never follow a final symlink.
    tmp = path.with_name(path.name + '.new')
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(value, stream, sort_keys=True)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, path)
        parent = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(parent)
        finally:
            os.close(parent)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def spec_check(spec):
    require(spec['target'] == 'floci', 'Floci target required')
    for key in ('container_id', 'helper_network_id', 'catalog_sha256'):
        require(re.fullmatch(r'[0-9a-f]{64}', spec[key]), 'invalid pinned hash/ID')
    require(re.fullmatch(r'sha256:[0-9a-f]{64}', spec['image_id']), 'invalid image ID')
    require(re.fullmatch(r'[A-Za-z0-9_.-]+', spec['container_name']), 'invalid container name')
    require(ipaddress.ip_address(spec['tailscale_ip']) in ipaddress.ip_network('100.64.0.0/10'),
            'explicit Tailscale IPv4 required')
    require(ipaddress.ip_address(spec['helper_ip']).is_private, 'private helper IP required')
    for key in ('data_source', 'catalog_source'):
        require(Path(spec[key]).is_absolute(), 'absolute persistent path required')
    require(spec['security_reviewed'] is True and bool(spec['guard_tables']),
            'review all effective Floci/helper/observer guards before inventory approval')
    for family, name in spec['guard_tables']:
        require(family in ('inet', 'ip', 'ip6', 'bridge')
                and re.fullmatch(r'[A-Za-z0-9_]+', name), 'invalid guard table selector')
    require(re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', spec['health_version']), 'invalid health version')


def container_projection(c):
    env = sorted(c['Config']['Env'] or [])
    return {
        'Id': c['Id'], 'Image': c['Image'], 'Name': c['Name'],
        'HostConfig': {k: c['HostConfig'].get(k) for k in HOST_FIELDS},
        'Config': {k: c['Config'].get(k) for k in
                   ('Cmd', 'Entrypoint', 'User', 'WorkingDir', 'ExposedPorts', 'StopSignal', 'StopTimeout')},
        'environment_sha256': hashlib.sha256(json.dumps(env).encode()).hexdigest(),
        'Mounts': sorted(c['Mounts'], key=lambda x: x['Destination']),
        'Networks': {name: {'IPAMConfig': val.get('IPAMConfig'),
                            'Aliases': val.get('Aliases'), 'NetworkID': val['NetworkID']}
                     for name, val in c['NetworkSettings']['Networks'].items()},
    }


def network_projection(n):
    return {k: n.get(k) for k in ('Id', 'Name', 'Driver', 'Internal', 'EnableIPv6',
                                  'IPAM', 'Options', 'Scope', 'Attachable', 'Ingress')}


def stable_rules(value):
    """Exclude nft generation metadata, numeric handles and packet/byte counters."""
    if isinstance(value, list):
        return [stable_rules(x) for x in value if not (isinstance(x, dict) and 'metainfo' in x)]
    if isinstance(value, dict):
        return {k: ({name: item for name, item in v.items() if name not in ('packets', 'bytes')}
                    if k == 'counter' and isinstance(v, dict) else stable_rules(v))
                for k, v in value.items() if k != 'handle'}
    return value


class Host:
    clock = staticmethod(time.monotonic)
    sleep = staticmethod(time.sleep)

    def run(self, args, timeout=15, deadline=None):
        if deadline is not None:
            timeout = min(timeout, deadline - self.clock())
        if timeout <= 0:
            raise Failure('operation deadline exhausted', 1)
        try:
            result = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                    timeout=timeout, check=True)
            return result.stdout.decode()
        except (subprocess.SubprocessError, OSError, UnicodeError):
            # Never include inspect payload, subprocess stdout or environment in logs.
            raise Failure('host command failed: ' + args[0], 1) from None

    def js(self, args, deadline=None):
        try:
            return json.loads(self.run(args, deadline=deadline))
        except ValueError:
            raise Failure('malformed host response') from None

    def digest(self, path):
        p = Path(path)
        require(p.is_file() and not p.is_symlink(), 'catalog missing or symlinked')
        require(p.stat().st_size <= 1048576, 'catalog exceeds bound')
        return hashlib.sha256(p.read_bytes()).hexdigest()

    def data_check(self, path):
        p = Path(path)
        require(p.is_dir() and not p.is_symlink(), 'persistent data directory missing or symlinked')
        info = p.stat()
        return {'device': info.st_dev, 'inode': info.st_ino}

    def health(self, spec, deadline):
        timeout = min(5, deadline - self.clock())
        if timeout <= 0:
            return False
        # Socket timeouts alone do not bound a peer that trickles headers/body.
        # The supervisor runs in the main thread on Linux; bound the entire probe.
        def alarm(_signum, _frame):
            raise TimeoutError('health deadline')
        previous = signal.signal(signal.SIGALRM, alarm)
        signal.setitimer(signal.ITIMER_REAL, timeout)
        connection = http.client.HTTPConnection(spec['tailscale_ip'], 4566, timeout=timeout)
        try:
            connection.request('GET', '/_localstack/health')
            response = connection.getresponse()
            body = response.read(65537)
            if len(body) > 65536 or response.status != 200:
                return False
            result = json.loads(body)
            return (isinstance(result, dict) and result.get('status') == 'UP'
                    and result.get('version') == spec['health_version'])
        except (OSError, ValueError, http.client.HTTPException):
            return False
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, previous)
            connection.close()

    def notify(self, value):
        address = os.environ.get('NOTIFY_SOCKET')
        require(bool(address), 'systemd notification socket required')
        if address.startswith('@'):
            address = '\0' + address[1:]
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as channel:
            channel.connect(address)
            channel.sendall(value.encode())


class Supervisor:
    def __init__(self, profile, host=None, state=STATE, runtime=RUNTIME):
        self.profile = profile
        self.spec = profile['spec']
        spec_check(self.spec)
        self.host = host or Host()
        self.state, self.runtime = state, runtime
        self.lock = None

    def inspect(self, deadline=None):
        c = self.host.js(['docker', 'inspect', self.spec['container_id']], deadline)[0]
        require(c['Id'] == self.spec['container_id']
                and c['Name'] == '/' + self.spec['container_name']
                and c['Image'] == self.spec['image_id'], 'container identity mismatch')
        return c

    def anchors(self, c):
        s = self.spec
        require(c['HostConfig']['RestartPolicy'] == {'Name': 'no', 'MaximumRetryCount': 0},
                'Docker restart policy must remain no')
        require(c['Config'].get('StopSignal') in (None, '', 'SIGTERM', '15'),
                'graceful termination signal required')
        data_identity = self.host.data_check(s['data_source'])
        mounts = {x['Destination']: x for x in c['Mounts']}
        for destination, source, rw in (('/app/data', s['data_source'], True),
                                        ('/app/config/ec2-image-catalog.yaml', s['catalog_source'], False)):
            m = mounts.get(destination, {})
            require(m.get('Type') == 'bind' and m.get('Source') == source and m.get('RW') is rw,
                    'persistent mount mismatch')
        require(self.host.digest(s['catalog_source']) == s['catalog_sha256'], 'catalog hash mismatch')
        env = dict(x.split('=', 1) for x in c['Config']['Env'])
        require(env.get('FLOCI_SERVICES_DOCKER_NETWORK') == s['helper_network']
                and env.get('FLOCI_NETWORK_SECURITY_GROUP_ENFORCEMENT_ENABLED') == 'true',
                'Floci security/network setting mismatch')
        networks = c['NetworkSettings']['Networks']
        helper = networks.get(s['helper_network'], {})
        require(helper.get('NetworkID') == s['helper_network_id']
                and (helper.get('IPAMConfig') or {}).get('IPv4Address') == s['helper_ip'],
                'helper network/static IP mismatch')
        bindings = c['HostConfig']['PortBindings'] or {}
        require(bool(bindings), 'private API binding required')
        for items in bindings.values():
            require(bool(items), 'unbound publication forbidden')
            for binding in items:
                require(binding['HostIp'] in ('127.0.0.1', '::1', s['tailscale_ip']),
                        'nonprivate port publication forbidden')
        require({'HostIp': s['tailscale_ip'], 'HostPort': '4566'} in bindings.get('4566/tcp', []),
                'expected Tailscale API publication required')
        return data_identity

    def inventory(self, deadline=None):
        c = self.inspect(deadline)
        # Resolve the name too, preventing silent reuse of the name for another ID.
        named = self.host.js(['docker', 'inspect', self.spec['container_name']], deadline)[0]
        require(named['Id'] == c['Id'], 'container name reassigned')
        data_identity = self.anchors(c)
        nets = {}
        for name in sorted(c['NetworkSettings']['Networks']):
            n = self.host.js(['docker', 'network', 'inspect', name], deadline)[0]
            require(n['Id'] == c['NetworkSettings']['Networks'][name]['NetworkID'], 'network identity mismatch')
            nets[name] = network_projection(n)
        helper = nets[self.spec['helper_network']]
        require((helper['Options'] or {}).get('com.docker.network.bridge.host_binding_ipv4') == '127.0.0.1',
                'helper loopback guard mismatch')
        guards = []
        for family, name in self.spec['guard_tables']:
            rules = self.host.js(['nft', '-j', '-s', 'list', 'table', family, name], deadline)
            require(bool(rules.get('nftables')), 'empty guard response')
            guards.append(stable_rules(rules))
        return {'container': container_projection(c), 'data_directory': data_identity,
                'networks': nets, 'guards': guards}, c

    def verify(self, deadline=None):
        current, c = self.inventory(deadline)
        require(current == self.profile['inventory'], 'preservation guard drift')
        return c

    def dependencies(self):
        end = self.host.clock() + 120
        while True:
            try:
                self.host.run(['docker', 'info', '--format', '{{.ServerVersion}}'], deadline=end)
                status = self.host.js(['tailscale', 'status', '--json'], end)
                require(status.get('BackendState') == 'Running'
                        and self.spec['tailscale_ip'] in status.get('TailscaleIPs', []), 'Tailscale not ready')
                links = self.host.js(['ip', '-j', 'address', 'show', 'dev', 'tailscale0'], end)
                require(self.spec['tailscale_ip'] in
                        {x['local'] for link in links for x in link.get('addr_info', [])}, 'private bind not ready')
                self.verify(end)
                return
            except Failure as error:
                # Immutable mismatches must not be retried. Availability gates can wait.
                if error.code == PERMANENT and str(error) not in ('Tailscale not ready', 'private bind not ready'):
                    raise
                remaining = end - self.host.clock()
                if remaining <= 0:
                    raise Failure('dependency readiness timeout', 1) from None
                self.host.sleep(min(2, remaining))

    def budget(self):
        path = self.state / 'attempts.json'
        boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        now = self.host.clock()
        record = secure_read(path) if path.exists() else {'boot': boot, 'times': []}
        times = [x for x in record['times'] if now - 1800 < x <= now] if record['boot'] == boot else []
        require(len(times) < 3, 'retry budget exhausted; operator reconciliation required')
        write_private(path, {'boot': boot, 'times': times + [now]})

    def acquire(self):
        self.lock = os.open(self.runtime / 'owner.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Failure('supervisor already owns container') from None

    def maintenance(self):
        if (self.state / 'maintenance.json').exists():
            secure_read(self.state / 'maintenance.json')
            raise Failure('intentional maintenance blocks startup')

    def normal_stop_requested(self):
        try:
            token = secure_read(self.runtime / 'stopping.json')
            return (token['invocation'] == os.environ.get('INVOCATION_ID')
                    and token['container'] == self.spec['container_id']
                    and 0 <= self.host.clock() - token['at'] <= 120)
        except (OSError, Failure, KeyError, TypeError, ValueError):
            return False

    def acknowledge_stop(self, invocation):
        write_private(self.runtime / 'stopping.json', {'invocation': invocation,
                                                      'container': self.spec['container_id'],
                                                      'at': self.host.clock()})

    def supervise(self):
        self.acquire()
        self.maintenance()
        self.budget()
        self.dependencies()
        c = self.verify(self.host.clock() + 30)
        require(not c['State'].get('Paused') and not c['State'].get('Restarting'), 'unexpected Docker lifecycle state')
        adopted = self.state / 'adopted.json'
        if adopted.exists():
            require(secure_read(adopted) == {'container': self.spec['container_id']}, 'adoption ownership mismatch')
        if not c['State']['Running']:
            require(adopted.exists(), 'first activation requires a running container; refusing startup')
            self.maintenance()
            self.host.run(['docker', 'start', self.spec['container_id']], timeout=30)
        end = self.host.clock() + 180
        while True:
            if self.host.clock() >= end:
                raise Failure('initial health readiness timeout')
            try:
                c = self.verify(end)
            except Failure:
                if self.host.clock() >= end:
                    raise Failure('initial health readiness timeout') from None
                raise
            if not c['State']['Running']:
                raise Failure('unexpected container exit', 1)
            if self.host.health(self.spec, end):
                break
            remaining = end - self.host.clock()
            if remaining <= 0:
                raise Failure('initial health readiness timeout')
            self.host.sleep(min(2, remaining))
        invocation = os.environ.get('INVOCATION_ID', '')
        require(re.fullmatch(r'[0-9a-f]{32}', invocation), 'systemd invocation required')
        write_private(self.runtime / 'ready.json', {'invocation': invocation, 'container': self.spec['container_id']})
        write_private(adopted, {'container': self.spec['container_id']})
        self.host.notify('READY=1\nSTATUS=Existing Floci verified; supervisor ready')
        failures = 0
        while True:
            self.host.sleep(15)
            if self.normal_stop_requested():
                raise Detached(0)
            c = self.verify(self.host.clock() + 120)
            if not c['State']['Running']:
                raise Failure('unexpected container exit', 1)
            failures = 0 if self.host.health(self.spec, self.host.clock() + 5) else failures + 1
            require(failures < 3, 'running container unhealthy; manual diagnosis required')

    def token(self, mode):
        invocation = self.host.run(['systemctl', 'show', UNIT, '--property=InvocationID', '--value']).strip()
        require(re.fullmatch(r'[0-9a-f]{32}', invocation), 'active systemd invocation required')
        ready = secure_read(self.runtime / 'ready.json')
        require(ready == {'invocation': invocation, 'container': self.spec['container_id']}, 'ready ownership mismatch')
        write_private(self.runtime / 'stop-mode.json', {'invocation': invocation, 'mode': mode,
                                                     'at': self.host.clock()})

    def stop(self, result, invocation):
        # Failure cleanup NEVER stops the emulator. ExecStop can run after failure.
        if result != 'success':
            return 'failure cleanup: detached'
        ready = secure_read(self.runtime / 'ready.json')
        require(ready == {'invocation': invocation, 'container': self.spec['container_id']}, 'stop ownership mismatch')
        marker = self.runtime / 'stop-mode.json'
        mode = None
        if marker.exists():
            token = secure_read(marker)
            require(token['invocation'] == invocation and 0 <= self.host.clock() - token['at'] <= 120,
                    'stale stop marker; refusing shutdown')
            require(token['mode'] in ('detach', 'maintenance'), 'invalid stop marker')
            mode = token['mode']
            marker.unlink()
        self.acknowledge_stop(invocation)
        if mode == 'detach':
            return 'rollback: detached; container untouched'
        # Unmarked normal stops (including host shutdown) are graceful. Maintenance
        # is a durable latch created by the explicit maintenance CLI before stop.
        c = self.verify(self.host.clock() + 30)
        if c['State']['Running']:
            self.host.run(['docker', 'stop', '--time=-1', self.spec['container_id']], timeout=65)
        require(not self.inspect(self.host.clock() + 10)['State']['Running'], 'shutdown incomplete')
        return 'graceful shutdown complete'


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('snapshot', 'check', 'supervise', 'stop', 'detach', 'maintenance', 'resume'))
    parser.add_argument('--profile', default='/etc/floci-persistent/profile.json')
    parser.add_argument('--spec')
    parser.add_argument('--output')
    args = parser.parse_args(argv)
    require(os.geteuid() == 0, 'root required')
    if args.command == 'snapshot':
        require(bool(args.spec and args.output), 'snapshot requires spec and output')
        spec = secure_read(Path(args.spec))
        supervisor = Supervisor({'spec': spec})
        inventory, _ = supervisor.inventory(supervisor.host.clock() + 120)
        path = Path(args.output)
        require(not path.exists(), 'snapshot output already exists')
        write_private(path, {'spec': spec, 'inventory': inventory})
        print('Private snapshot written; independent review required before use')
        return 0
    supervisor = Supervisor(secure_read(Path(args.profile)))
    if args.command == 'check':
        supervisor.dependencies()
        print('PASS read-only identity, preservation and readiness checks')
    elif args.command == 'supervise':
        def detach_signal(_signum, _frame):
            raise Detached(0 if supervisor.normal_stop_requested() else PERMANENT)
        signal.signal(signal.SIGTERM, detach_signal)
        signal.signal(signal.SIGINT, detach_signal)
        signal.signal(signal.SIGHUP, detach_signal)
        supervisor.supervise()
    elif args.command == 'stop':
        print(supervisor.stop(os.environ.get('SERVICE_RESULT', ''), os.environ.get('INVOCATION_ID', '')))
    elif args.command == 'detach':
        supervisor.token('detach')
        print('Detach armed for this invocation for 120s; stop unit now')
    elif args.command == 'maintenance':
        supervisor.token('maintenance')
        write_private(STATE / 'maintenance.json', {'container': supervisor.spec['container_id']})
        print('Maintenance latched; stop unit now. Explicit resume required before startup')
    elif args.command == 'resume':
        # Does not reset retry budget, start the unit/container or alter ASG/state.
        supervisor.verify(supervisor.host.clock() + 120)
        marker = STATE / 'maintenance.json'
        require(secure_read(marker) == {'container': supervisor.spec['container_id']}, 'maintenance ownership mismatch')
        marker.unlink()
        print('Maintenance cleared; no start performed')
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Detached as detached:
        # A signal delivered directly to the supervisor is not permission to stop
        # Floci. A non-success result also prevents ExecStop failure cleanup from
        # treating an external SIGTERM as an intentional systemctl stop.
        print('Supervisor stop: ExecStop owns lifecycle' if detached.code == 0
              else 'Supervisor signal: detached; container untouched', file=sys.stderr)
        sys.exit(detached.code)
    except Failure as failure:
        print(str(failure), file=sys.stderr)
        sys.exit(failure.code)
    except (KeyError, IndexError, TypeError, ValueError, OSError):
        print('Invalid profile, missing evidence or local I/O failure; manual review required', file=sys.stderr)
        sys.exit(PERMANENT)
