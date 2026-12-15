#!/usr/bin/env python3
"""Fixed read-only probe sent over authorized host SSH; no remote installation."""
import base64
import http.client
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import stat
import subprocess
import sys

PATHS = ('/', '/healthz', '/readyz', '/version', '/api/runtime')
EVENTS = {'http_request', 'server_starting', 'server_listening', 'worker_configured',
          'worker_starting', 'server_signal', 'worker_stopping', 'server_stopped'}


def sanitized_logs(text):
    """Do not export arbitrary messages, exceptions, headers, tokens or field names."""
    result = []
    for line in text.splitlines()[-40:]:
        try:
            row = json.loads(line)
        except ValueError:
            row = None
        safe = {'event': 'unstructured_or_unknown_event_omitted'}
        if isinstance(row, dict):
            if isinstance(row.get('event'), str) and row.get('event') in EVENTS:
                safe['event'] = row['event']
            if isinstance(row.get('level'), str) and row.get('level') in {'debug', 'info', 'warning', 'error', 'critical'}:
                safe['level'] = row['level']
            timestamp = row.get('timestamp')
            if isinstance(timestamp, str) and re.fullmatch(r'[0-9T:Z.+-]{1,40}', timestamp):
                safe['timestamp'] = timestamp
            if type(row.get('status')) is int and 100 <= row['status'] <= 599:
                safe['status'] = row['status']
            if isinstance(row.get('method'), str) and row.get('method') in {'GET', 'HEAD', 'POST', 'PUT', 'DELETE', 'OPTIONS'}:
                safe['method'] = row['method']
            if row.get('route') in PATHS:
                safe['route'] = row['route']
            duration = row.get('durationMs')
            if type(duration) in (int, float) and math.isfinite(duration) and 0 <= duration <= 3600000:
                safe['durationMs'] = duration
        result.append(safe)
    return result


def log_tail(path, expected_uid=10001):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        assert stat.S_ISREG(info.st_mode) and info.st_uid == expected_uid
        stream.seek(max(0, info.st_size - 16384))
        return sanitized_logs(stream.read(16384).decode('utf-8', errors='replace'))


def docker(*args):
    data = subprocess.check_output(['docker', *args], timeout=15)
    assert len(data) <= 1048576
    return json.loads(data)


def published(container):
    ports = {k: v for k, v in (container['NetworkSettings'].get('Ports') or {}).items() if v}
    for entries in ports.values():
        for entry in entries:
            assert ipaddress.ip_address(entry['HostIp']).is_loopback
    for port, entries in (container['HostConfig'].get('PortBindings') or {}).items():
        for entry in entries or []:
            assert port in ports
            assert not entry.get('HostIp') or ipaddress.ip_address(entry['HostIp']).is_loopback
    return ports


def probe(payload):
    control = docker('inspect', payload['controller'])[0]
    env = dict(x.split('=', 1) for x in control['Config']['Env'] if '=' in x)
    assert control['State']['Running'] and env.get('FLOCI_NETWORK_SECURITY_GROUP_ENFORCEMENT_ENABLED') == 'true'
    network_name = env['FLOCI_SERVICES_DOCKER_NETWORK']
    network = docker('network', 'inspect', network_name)[0]
    assert network['Options'].get('com.docker.network.bridge.host_binding_ipv4') == '127.0.0.1'
    assert control['NetworkSettings']['Networks'][network_name]['IPAddress'] == payload['connect_ip']
    namespace = env.get('FLOCI_DOCKER_RESOURCE_NAMESPACE', '')
    owner = (namespace + '/' if namespace else '') + '4566'
    instances = []
    for iid in payload['instance_ids']:
        ids = subprocess.check_output([
            'docker', 'ps', '-q', '--no-trunc', '--filter', 'label=io.floci.resource-id=' + iid,
            '--filter', 'label=io.floci.security-group.workload=true',
            '--filter', 'label=io.floci.owner=' + owner,
        ], text=True, timeout=15).split()
        assert len(ids) == 1
        guest = docker('inspect', ids[0])[0]
        assert guest['Config']['User'] == '10001:10001' and guest['State']['Running']
        assert not guest['HostConfig']['Privileged'] and not guest['HostConfig'].get('CapAdd')
        assert {'NET_ADMIN', 'NET_RAW'} <= set(guest['HostConfig'].get('CapDrop') or [])
        assert not guest['Mounts'] and not published(guest)
        assert guest['HostConfig']['NetworkMode'].startswith('container:')
        helper = docker('inspect', guest['HostConfig']['NetworkMode'].split(':', 1)[1])[0]
        assert helper['Config']['Labels'].get('io.floci.security-group.helper') == 'true'
        assert helper['NetworkSettings']['Networks'][network_name]['NetworkID'] == network['Id']
        assert helper['HostConfig']['NetworkMode'] in (network_name, network['Id'])
        ports = published(helper)
        assert set(ports) == {'22/tcp'}
        for item in (guest, helper):
            labels = item['Config']['Labels']
            assert labels.get('io.floci.owner') == owner and labels.get('floci_namespace', '') == namespace
            assert labels.get('io.floci.resource-id') == iid and labels.get('io.floci.region') == payload['region']
        # Internal code generated by the controller from this module's pure log helpers;
        # it is not a CLI/config/API value and accepts no caller-supplied command/path.
        code = payload['log_reader']
        data = subprocess.check_output([
            'docker', 'exec', '-i', '--user', '10001:10001', guest['Id'], 'python', '-c', code,
        ], timeout=15)
        assert len(data) <= 65536
        process = json.loads(data)
        assert process['uid'] == process['gid'] == 10001 and process['capabilities_zero']
        assert process['aws_keys'] == ['AWS_REGION'] and process['experiments_disabled']
        image = docker('image', 'inspect', payload['release']['image_digest'])[0]
        assert guest['Image'] == image['Id']
        image['Config'] = {k: image['Config'].get(k) for k in ('User', 'WorkingDir', 'Cmd', 'Entrypoint', 'Env', 'Labels')}
        image['Config']['Env'] = [x for x in image['Config']['Env'] if x.split('=', 1)[0] in {'APP_VERSION', 'GIT_SHA', 'BUILD_TIME'}]
        image['Config']['Labels'] = {k: v for k, v in (image['Config']['Labels'] or {}).items() if k in {
            'org.opencontainers.image.version', 'org.opencontainers.image.revision', 'org.opencontainers.image.created'}}
        image = {k: image.get(k) for k in ('Id', 'Os', 'Architecture', 'RepoDigests', 'Descriptor', 'Config')}
        instances.append({'instance_id': iid, 'image': image, 'process': process,
                          'unprivileged': True, 'helper_loopback_only': True})
    responses = {}
    for path in PATHS:
        connection = http.client.HTTPConnection(payload['connect_ip'], payload['port'], timeout=5)
        connection.request('GET', path, headers={'Host': payload['dns']})
        response = connection.getresponse()
        raw = response.read(16385)
        assert len(raw) <= 16384
        item = {'status': response.status}
        if path in ('/version', '/api/runtime') and response.status == 200:
            body = json.loads(raw)
            keys = ('version', 'gitSha', 'imageDigest', 'buildTime', 'environment') if path == '/version' else (
                'instanceId', 'respondingInstance', 'region', 'availabilityZone', 'environment')
            item['json'] = {k: body.get(k) for k in keys}
        responses[path] = item
        connection.close()
    return {'instances': instances, 'responses': responses, 'sg_enforcement': True,
            'helper_loopback_only': True}


if __name__ == '__main__':
    try:
        request = json.loads(base64.b64decode(sys.argv[1], validate=True))
        print(json.dumps(probe(request)))
    except (AssertionError, ValueError):
        print(json.dumps({'error': 'isolation_or_runtime_mismatch', 'diagnostics_complete': False}))
        sys.exit(4)
    except Exception:
        # Never export raw Docker/SSH/HTTP errors, environment, or log contents.
        print(json.dumps({'error': 'read_only_probe_failed', 'diagnostics_complete': False}))
        sys.exit(5)
