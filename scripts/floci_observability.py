#!/usr/bin/env python3
"""Private, single-instance Floci observer. Explicit dummy credentials; no mutation APIs."""
import argparse
import base64
import copy
import fcntl
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import socket
import subprocess
import threading
import time
from urllib.parse import urlsplit

from floci_controller_events import atomic, encoded, read_owned, validate
from floci_controller_probe import published, sanitized_logs

CHUNK = 65536
FAMILIES = {'http_requests_total', 'http_request_errors_total', 'http_request_duration_seconds_bucket',
            'http_request_duration_seconds_sum', 'http_request_duration_seconds_count',
            'process_cpu_seconds_total', 'process_resident_memory_bytes', 'process_virtual_memory_bytes',
            'process_start_time_seconds', 'process_open_fds', 'process_max_fds'}
ROUTES = {'/', '/version', '/api/runtime', '/healthz', '/readyz', '/metrics', 'unmatched'}


def private_ip(value):
    address = ipaddress.ip_address(value)
    if address.is_unspecified or address.is_multicast or not (
            address.is_private or address.is_loopback or address in ipaddress.ip_network('100.64.0.0/10')):
        raise ValueError('Explicit private address required')
    return address


def configuration(value):
    if value['target'] != 'floci' or value['single_instance'] is not True:
        raise ValueError('Explicit single-instance Floci scope required')
    endpoint = urlsplit(value['endpoint'])
    if (endpoint.scheme != 'http' or endpoint.port != 4566 or endpoint.path not in ('', '/')
            or endpoint.username or endpoint.password or endpoint.query or endpoint.fragment):
        raise ValueError('Explicit Floci HTTP endpoint required')
    private_ip(endpoint.hostname)
    private_ip(value['bind_address'])
    private_ip(value['alb_connect_ip'])
    if not 1024 <= value['bind_port'] <= 65535:
        raise ValueError('Unprivileged port required')
    for key in ('asg', 'alb', 'region', 'controller'):
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}', value[key]):
            raise ValueError('Invalid resource selector')
    if not re.fullmatch(r'[a-z]{2}(?:-[a-z0-9]+)+-[0-9]+', value['region']):
        raise ValueError('Invalid region')
    for key in ('state_directory', 'event_inbox'):
        path = Path(value[key])
        checkout = Path(__file__).resolve().parents[1]
        if (not path.is_absolute() or path.is_symlink() or path.resolve() == checkout
                or checkout in path.resolve().parents):
            raise ValueError('Absolute non-symlink runtime paths required')
    if not 5 <= value.get('interval', 15) <= 60 or not 30 <= value.get('max_age', 60) <= 180:
        raise ValueError('Invalid polling/freshness interval')
    if not 1048576 <= value.get('spool_bytes', 33554432) <= 268435456:
        raise ValueError('Invalid spool bound')
    return value


def application_metrics(text):
    """Parse only bounded known metrics/labels, never proxy arbitrary exporter text."""
    result = []
    for line in text.splitlines():
        if not line or line.startswith('#'):
            continue
        match = re.fullmatch(r'([a-zA-Z_:][a-zA-Z0-9_:]*)(\{.*\})?\s+([^\s]+)', line)
        if not match:
            raise ValueError('Malformed application metrics')
        name, labels, number = match.groups()
        if name not in FAMILIES:
            continue
        if not math.isfinite(float(number)) or float(number) < 0:
            raise ValueError('Invalid sample')
        values = {}
        if labels:
            inner = labels[1:-1]
            fields = re.findall(r'(\w+)=("(?:\\.|[^"\\])*")', inner)
            if ','.join(k + '=' + v for k, v in fields) != inner:
                raise ValueError('Malformed sample labels')
            for key, raw in fields:
                if key in values:
                    raise ValueError('Duplicate label')
                values[key] = json.loads(raw)
        expected = {'method', 'route', 'status'} if name.startswith('http_') else set()
        if name.endswith('_bucket'):
            expected.add('le')
        if set(values) != expected:
            raise ValueError('Unexpected sample labels')
        if name.startswith('http_'):
            if (values['method'] not in {'GET', 'HEAD', 'POST', 'OPTIONS', 'OTHER'}
                    or values['route'] not in ROUTES or not re.fullmatch(r'[1-5][0-9]{2}', values['status'])):
                raise ValueError('Unbounded request labels')
        if 'le' in values and values['le'] != '+Inf' and (not math.isfinite(float(values['le'])) or float(values['le']) < 0):
            raise ValueError('Invalid histogram boundary')
        values['scope'] = 'single_instance'
        rendered = ','.join(k + '=' + json.dumps(v) for k, v in sorted(values.items()))
        result.append('floci_deploylab_' + name + '{' + rendered + '} ' + number)
        if len(result) > 1000:
            raise ValueError('Application series budget exceeded')
    if not any(x.startswith('floci_deploylab_process_start_time_seconds{') for x in result):
        raise ValueError('Missing process metrics')
    return result


class Spool:
    """Publish deterministic immutable batches before atomically advancing cursors."""
    def __init__(self, directory, max_bytes=33554432, max_files=2048, max_age=604800):
        self.root = Path(directory)
        self.root.mkdir(mode=0o750, parents=True, exist_ok=True)
        if self.root.is_symlink() or self.root.stat().st_uid != os.getuid() or self.root.stat().st_mode & 0o022:
            raise ValueError('Unsafe state directory')
        self.logs = self.root / 'application'
        self.logs.mkdir(mode=0o750, exist_ok=True)
        if self.logs.is_symlink():
            raise ValueError('Unsafe spool directory')
        self.path = self.root / 'cursors.json'
        self.state = json.loads(read_owned(self.path, 262144)) if self.path.exists() else {
            'sources': {}, 'gaps': 0, 'dropped_bytes': 0, 'evicted_batches': 0}
        if set(self.state) != {'sources', 'gaps', 'dropped_bytes', 'evicted_batches'}:
            raise ValueError('Invalid cursor state; do not reset')
        if (not isinstance(self.state['sources'], dict) or len(self.state['sources']) > 64
                or any(type(self.state[k]) is not int or self.state[k] < 0
                       for k in ('gaps', 'dropped_bytes', 'evicted_batches'))):
            raise ValueError('Invalid cursor state; do not reset')
        for cursor in self.state['sources'].values():
            if (not re.fullmatch(r'[0-9]+:[0-9]+', cursor['identity'])
                    or any(type(cursor[k]) is not int or cursor[k] < 0 for k in ('offset', 'size'))):
                raise ValueError('Invalid persisted cursor')
        self.max_bytes, self.max_files, self.max_age = max_bytes, max_files, max_age

    def save(self):
        atomic(self.path, json.dumps(self.state, sort_keys=True).encode(), 0o600)

    def offset(self, source):
        return self.state['sources'].get(source, {}).get('offset', 0)

    def ingest(self, source, reply, now=None):
        now = time.time() if now is None else now
        old = self.state['sources'].get(source)
        start = reply['offset']
        raw = base64.b64decode(reply['data'], validate=True)
        if (len(raw) > CHUNK or type(reply['size']) is not int or reply['size'] < start + len(raw)
                or type(start) is not int or start < 0 or not re.fullmatch(r'[0-9]+:[0-9]+', reply['identity'])):
            raise ValueError('Invalid log read')
        reset = old and (reply['identity'] != old['identity'] or reply['size'] < old['offset'])
        if reset and start != 0:
            raise ValueError('Log identity changed; reread from zero')
        if not reset and start != self.offset(source):
            raise ValueError('Cursor mismatch')
        state = copy.deepcopy(self.state)
        if source not in state['sources'] and len(state['sources']) >= 64:
            retired = [k for k in state['sources'] if state['sources'][k].get('retired')]
            if not retired:
                raise ValueError('Cursor source bound exceeded')
            del state['sources'][min(retired, key=lambda k: state['sources'][k]['last_seen'])]
        if reset:
            state['gaps'] += 1
            state['dropped_bytes'] += max(0, old['size'] - old['offset'])
        discard = bool(old and not reset and old.get('discard'))
        consumed = 0
        records = []
        for line in raw.splitlines(keepends=True):
            complete = line.endswith(b'\n')
            if discard or len(line) > 8192:
                state['dropped_bytes'] += len(line)
                consumed += len(line)
                discard = not complete
                continue
            if not complete:
                break  # Retry an unfinished line; never persist unsanitized partial content.
            safe = sanitized_logs(line.decode('utf-8', errors='replace'))[0]
            safe.update(service='deploylab', environment='dev', source='application')
            records.append(json.dumps(safe, sort_keys=True, allow_nan=False))
            consumed += len(line)
        body = ('\n'.join(records) + ('\n' if records else '')).encode()
        if body:
            key = hashlib.sha256((source + ':' + reply['identity'] + ':' + str(start)).encode() + body).hexdigest()
            path = self.logs / (key + '.jsonl')
            if path.exists():
                if read_owned(path, 262144) != body:
                    raise ValueError('Spool collision')
            else:
                atomic(path, body)
        state['sources'][source] = {'identity': reply['identity'], 'offset': start + consumed,
                                    'size': reply['size'], 'discard': discard, 'last_seen': now, 'retired': False}
        self.state = state
        self.save()  # On crash retrying the same batch never rewrites its file.
        self.rotate(now)

    def retire(self, current):
        for source, cursor in self.state['sources'].items():
            if source not in current and not cursor.get('retired'):
                cursor['retired'] = True
                self.state['gaps'] += 1  # Unknown terminal-write loss, even if prior offset reached EOF.
                self.state['dropped_bytes'] += max(0, cursor['size'] - cursor['offset'])
        if len(self.state['sources']) > 64:
            for source, _ in sorted(self.state['sources'].items(), key=lambda x: x[1]['last_seen']):
                if len(self.state['sources']) <= 64:
                    break
                if self.state['sources'][source].get('retired'):
                    del self.state['sources'][source]
        self.save()

    def rotate(self, now):
        # A killed writer can leave sanitized temporary batches. Only this
        # collector owns this directory and the process lock excludes writers.
        for path in self.logs.glob('.*'):
            if not re.fullmatch(r'\.[0-9a-f]{64}\.jsonl\.[A-Za-z0-9_\-]+', path.name) or path.is_symlink():
                raise ValueError('Unexpected spool temporary file')
            path.unlink()
        files = sorted(self.logs.glob('*.jsonl'), key=lambda p: p.lstat().st_mtime)
        total = sum(p.lstat().st_size for p in files)
        count = len(files)
        for path in files:
            info = path.lstat()
            if now - info.st_mtime <= self.max_age and total <= self.max_bytes and count <= self.max_files:
                continue
            if path.is_symlink() or not re.fullmatch(r'[0-9a-f]{64}\.jsonl', path.name):
                raise ValueError('Unsafe rotation candidate')
            path.unlink()
            total -= info.st_size
            count -= 1
            self.state['evicted_batches'] += 1
        self.save()


LOG_READER = '''import base64,json,os,stat,sys
p='/tmp/deploylab/application.log'
fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
with os.fdopen(fd,'rb') as f:
 s=os.fstat(f.fileno());assert stat.S_ISREG(s.st_mode) and s.st_uid==s.st_gid==10001
 identity=str(s.st_dev)+':'+str(s.st_ino);offset=int(sys.argv[1])
 if identity!=sys.argv[2] or s.st_size<offset:offset=0
 f.seek(offset);data=f.read(min(65536,s.st_size-offset))
 print(json.dumps({'identity':identity,'offset':offset,'size':s.st_size,'data':base64.b64encode(data).decode()}))
'''


class Transport:
    def __init__(self, config):
        self.c = config
        self.env = {'PATH': '/usr/local/bin:/usr/bin:/bin', 'HOME': '/nonexistent',
                    'AWS_ACCESS_KEY_ID': 'test', 'AWS_SECRET_ACCESS_KEY': 'test', 'AWS_SESSION_TOKEN': 'test',
                    'AWS_CONFIG_FILE': '/dev/null', 'AWS_SHARED_CREDENTIALS_FILE': '/dev/null',
                    'AWS_EC2_METADATA_DISABLED': 'true', 'AWS_PAGER': ''}

    def command(self, argv):
        result = subprocess.run(argv, env=self.env, capture_output=True, timeout=10)
        if result.returncode or len(result.stdout) > 1048576:
            raise ValueError('Read-only command failed')
        return json.loads(result.stdout)

    def api(self, service, operation, *arguments):
        allowed = {('autoscaling', 'describe-auto-scaling-groups'), ('elbv2', 'describe-load-balancers'),
                   ('elbv2', 'describe-listeners'), ('elbv2', 'describe-target-health')}
        if (service, operation) not in allowed:
            raise ValueError('Mutation or unsupported API denied')
        value = self.command(['aws', '--endpoint-url', self.c['endpoint'], '--region', self.c['region'],
                              service, operation, *arguments, '--output', 'json'])
        if not isinstance(value, dict) or value.keys() & {'Error', 'Errors', '__type'}:
            raise ValueError('Invalid API response')
        return value

    def get(self, address, port, path, host=None):
        private_ip(address)
        connection = http.client.HTTPConnection(address, port, timeout=3)
        try:
            connection.request('GET', path, headers={'Host': host or address})
            response = connection.getresponse()
            data = response.read(131073)
            if len(data) > 131072:
                raise ValueError('Oversized HTTP response')
            return response.status, data
        finally:
            connection.close()

    def discovery(self):
        endpoint = urlsplit(self.c['endpoint'])
        status, raw = self.get(endpoint.hostname, endpoint.port, '/_localstack/health')
        health = json.loads(raw)
        if status != 200 or health.get('version') != '2.6.0' or health.get('status') != 'UP':
            raise ValueError('Explicit Floci 2.6.0 health gate failed')
        groups = self.api('autoscaling', 'describe-auto-scaling-groups', '--auto-scaling-group-names', self.c['asg'])['AutoScalingGroups']
        if len(groups) != 1 or len(groups[0]['TargetGroupARNs']) != 1:
            raise ValueError('Unexpected ASG topology')
        group = groups[0]
        target = self.api('elbv2', 'describe-target-health', '--target-group-arn', group['TargetGroupARNs'][0])['TargetHealthDescriptions']
        lbs = self.api('elbv2', 'describe-load-balancers', '--names', self.c['alb'])['LoadBalancers']
        if len(lbs) != 1 or not re.fullmatch(r'[A-Za-z0-9.-]+\.elb\.floci', lbs[0]['DNSName']):
            raise ValueError('Unexpected private ALB identity')
        listeners = self.api('elbv2', 'describe-listeners', '--load-balancer-arn', lbs[0]['LoadBalancerArn'])['Listeners']
        http = [x for x in listeners if x['Protocol'] == 'HTTP']
        if len(http) != 1:
            raise ValueError('Unexpected ALB listener')
        return group, target, lbs[0]['DNSName'], http[0]['Port']

    def log(self, iid, cursor):
        if not re.fullmatch(r'i-(?:[0-9a-f]{8}|[0-9a-f]{17})', iid):
            raise ValueError('Invalid instance identity')
        control = self.command(['docker', 'inspect', self.c['controller']])[0]
        env = dict(x.split('=', 1) for x in control['Config']['Env'] if '=' in x)
        if env.get('FLOCI_NETWORK_SECURITY_GROUP_ENFORCEMENT_ENABLED') != 'true':
            raise ValueError('SG enforcement required')
        ns = env.get('FLOCI_DOCKER_RESOURCE_NAMESPACE', '')
        owner = (ns + '/' if ns else '') + '4566'
        rows = self.command(['docker', 'container', 'ls', '--format', '{{json .}}', '--filter',
                             'label=io.floci.resource-id=' + iid, '--filter', 'label=io.floci.owner=' + owner,
                             '--filter', 'label=io.floci.security-group.workload=true'])
        guest = self.command(['docker', 'inspect', rows['ID']])[0]
        labels = guest['Config']['Labels']
        if (labels.get('io.floci.resource-id') != iid or labels.get('io.floci.owner') != owner
                or labels.get('io.floci.region') != self.c['region'] or labels.get('floci_namespace', '') != ns
                or guest['Config']['User'] != '10001:10001' or guest['HostConfig']['Privileged']
                or guest['Mounts'] or guest['HostConfig'].get('CapAdd') or published(guest)
                or not {'NET_ADMIN', 'NET_RAW'} <= set(guest['HostConfig'].get('CapDrop') or [])):
            raise ValueError('Guest ownership/security mismatch')
        return self.command(['docker', 'exec', '--user', '10001:10001', guest['Id'], 'python', '-c',
                             LOG_READER, str(cursor.get('offset', 0)), cursor.get('identity', '')])


class Collector:
    def __init__(self, config, transport=None):
        self.c = configuration(config)
        self.transport = transport or Transport(config)
        self.spool = Spool(config['state_directory'], max_bytes=config.get('spool_bytes', 33554432))
        self.lock = threading.Lock()
        self.snapshot = {'attempt': 0, 'success': {}, 'values': {}, 'app': []}
        self.event = None
        path = self.spool.root / 'deployment.json'
        if path.exists():
            self.event = validate(json.loads(read_owned(path)))

    def collect(self, now=None):
        now = time.time() if now is None else now
        with self.lock:
            snap = copy.deepcopy(self.snapshot)
        snap.update(attempt=now, app=[], values={})
        snap['ok'] = {'api': 0, 'readiness': 0, 'application': 0, 'logs': 0, 'events': 0}
        try:
            group, targets, host, port = self.transport.discovery()
            ids = {x['InstanceId'] for x in group['Instances']}
            if len(ids) > 4:
                raise ValueError('Observation membership bound exceeded')
            healthy = sum(x['TargetHealth']['State'] == 'healthy' for x in targets)
            single = group['DesiredCapacity'] == len(ids) == 1
            snap['values'] = {'desired': group['DesiredCapacity'], 'in_service': sum(x['LifecycleState'] == 'InService' for x in group['Instances']),
                              'healthy_targets': healthy, 'scope_valid': int(single), 'registered_targets': len(targets),
                              'target_membership_valid': int(len(targets) == len(ids)
                                  and {x['Target']['Id'] for x in targets} == ids
                                  and all(x['Target'].get('Port') == 8080 for x in targets))}
            snap['ok']['api'] = 1
            if single:
                try:
                    status, body = self.transport.get(self.c['alb_connect_ip'], port, '/readyz', host)
                    snap['values']['ready'] = int(status == 200 and json.loads(body).get('status') == 'ready')
                    snap['ok']['readiness'] = 1
                    status, body = self.transport.get(self.c['alb_connect_ip'], port, '/metrics', host)
                    if status != 200:
                        raise ValueError('Metrics unavailable')
                    snap['app'] = application_metrics(body.decode())
                    snap['ok']['application'] = 1
                except Exception:
                    snap['values'].setdefault('ready', 0)
                    snap['app'] = []
            try:
                for iid in ids:
                    cursor = self.spool.state['sources'].get(iid, {})
                    self.spool.ingest(iid, self.transport.log(iid, cursor), now)
                self.spool.retire(ids)
                snap['ok']['logs'] = 1
            except Exception:
                pass
        except Exception:
            pass
        try:
            inbox = Path(self.c['event_inbox'])
            if not inbox.is_dir() or inbox.is_symlink() or inbox.stat().st_mode & 0o022:
                raise ValueError('Event inbox unavailable')
            files = list(inbox.glob('*.jsonl'))
            if len(files) > 1024:
                raise ValueError('Event inbox exceeds bound')
            events = []
            for path in files:
                info = path.lstat()
                if info.st_uid != inbox.stat().st_uid or info.st_mode & 0o022:
                    raise ValueError('Unsafe event ownership/permissions')
                raw = read_owned(path)
                if path.name != hashlib.sha256(raw).hexdigest() + '.jsonl':
                    raise ValueError('Event identity mismatch')
                events.append(validate(json.loads(raw), now))
            if events:
                latest = max(events, key=lambda x: x['time'])
                if self.event is None or latest['time'] > self.event['time']:
                    atomic(self.spool.root / 'deployment.json', encoded(latest), 0o600)
                    self.event = latest
            snap['ok']['events'] = 1
        except Exception:
            pass
        for component, success in snap['ok'].items():
            if success:
                snap['success'][component] = now
        with self.lock:
            self.snapshot = snap

    def metrics(self, now=None):
        now = time.time() if now is None else now
        with self.lock:
            snap = copy.deepcopy(self.snapshot)
        lines = ['floci_observer_last_attempt_timestamp_seconds ' + str(snap['attempt'])]
        fresh = {}
        for component in ('api', 'readiness', 'application', 'logs', 'events'):
            last = snap['success'].get(component, 0)
            fresh[component] = bool(last and 0 <= now - last <= self.c.get('max_age', 60))
            good = int(fresh[component] and snap.get('ok', {}).get(component, 0))
            lines += [f'floci_observer_collection_success{{component="{component}"}} {good}',
                      f'floci_observer_last_success_timestamp_seconds{{component="{component}"}} {last}']
        values = snap['values']
        for key in ('desired', 'in_service', 'healthy_targets', 'registered_targets', 'target_membership_valid', 'scope_valid'):
            value = values.get(key, 'NaN') if fresh['api'] else 'NaN'
            lines.append('floci_observer_' + key + ' ' + str(value))
        lines.append('floci_observer_ready ' + str(values.get('ready', 0) if fresh['readiness'] else 0))
        if fresh['application'] and snap.get('ok', {}).get('application'):
            lines += snap['app']
        for field in ('gaps', 'dropped_bytes', 'evicted_batches'):
            lines.append('floci_observer_log_' + field + '_total ' + str(self.spool.state[field]))
        current = [x for x in self.spool.state['sources'].values() if not x.get('retired')]
        lines += ['floci_observer_log_backlog_bytes ' + str(sum(max(0, x['size']-x['offset']) for x in current)),
                  'floci_observer_log_source_bytes ' + str(sum(x['size'] for x in current))]
        event = self.event
        active = bool(event and event['status'] in {'started', 'planned', 'applied'})
        lines += ['floci_observer_deployment_active ' + str(int(active)),
                  'floci_observer_deployment_failed ' + str(int(bool(event and event['status'] == 'failed'))),
                  'floci_observer_deployment_last_event_timestamp_seconds ' + str(event['time'] if event else 0),
                  'floci_observer_deployment_deadline_timestamp_seconds ' + str(event['deadline'] if active else 0)]
        return '\n'.join(lines) + '\n'


def serve(config):
    os.umask(0o027)
    observer = Collector(config)
    # Lock the collector independently of the controller maintenance lease.
    with (observer.spool.root / '.collector.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)

        class Handler(BaseHTTPRequestHandler):
            def setup(self):
                super().setup()
                self.connection.settimeout(5)

            def do_GET(self):
                if self.path != '/metrics':
                    self.send_error(404)
                    return
                data = observer.metrics().encode()
                self.send_response(200)
                self.send_header('Content-Type', 'text/plain; version=0.0.4; charset=utf-8')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        def poll():
            while True:
                observer.collect()
                time.sleep(config.get('interval', 15))

        class Server(ThreadingHTTPServer):
            address_family = socket.AF_INET6 if ':' in config['bind_address'] else socket.AF_INET
            daemon_threads = True

        server = Server((config['bind_address'], config['bind_port']), Handler)
        threading.Thread(target=poll, daemon=True).start()
        server.serve_forever()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    try:
        config_path = Path(args.config)
        if config_path.stat().st_mode & 0o077:
            raise ValueError('Private configuration required')
        serve(configuration(json.loads(read_owned(config_path, 16384))))
    except Exception:
        raise SystemExit('Floci observer stopped; inspect private configuration and ownership.')
