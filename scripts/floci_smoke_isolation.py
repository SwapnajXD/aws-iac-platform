#!/usr/bin/env python3
"""Read-only isolation/ownership guards shared by the smoke and scoped cleanup scripts."""
import ipaddress
import json
from pathlib import Path
import re
import subprocess
import sys
import uuid

NETWORK = 'floci-deploylab-smoke'
MARKER = 'io.floci.smoke.namespace'
OWNER = 'io.floci.owner'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def valid_namespace(namespace):
    prefix = 'deploylab-smoke-'
    require(namespace.startswith(prefix), 'not a smoke namespace')
    value = namespace[len(prefix):]
    parsed = uuid.UUID(value)
    require(str(parsed) == value and parsed.version == 4, 'namespace must contain a canonical UUID4')
    return namespace


def bindings(container):
    actual = container.get('NetworkSettings', {}).get('Ports') or {}
    published = {}
    for port, entries in actual.items():
        if not entries:
            continue
        for entry in entries:
            require(ipaddress.ip_address(entry.get('HostIp', '')).is_loopback,
                    'non-loopback published port: ' + port)
            require(str(entry.get('HostPort', '')).isdigit() and 1 <= int(entry['HostPort']) <= 65535,
                    'invalid published host port')
        published[port] = entries
    # Docker may retain an empty requested HostIp even after the bridge default resolves it.
    # Accept that only when NetworkSettings reports the actual loopback binding above.
    for port, entries in (container.get('HostConfig', {}).get('PortBindings') or {}).items():
        if entries:
            require(port in published, 'requested port has no verified effective binding: ' + port)
        for entry in entries or []:
            address = entry.get('HostIp')
            if address:
                require(ipaddress.ip_address(address).is_loopback, 'explicit non-loopback requested binding')
    return published


def validate_control(namespace, emulator, network, emulator_id, network_id):
    valid_namespace(namespace)
    require(re.fullmatch(r'[a-f0-9]{64}', emulator_id) and re.fullmatch(r'[a-f0-9]{64}', network_id), 'invalid recorded Docker IDs')
    require(emulator['Id'] == emulator_id and emulator['Name'] == '/' + NETWORK, 'emulator identity changed')
    require(emulator['State']['Running'] is True, 'recorded emulator is not running')
    require(emulator['Config'].get('Labels', {}).get(MARKER) == namespace, 'emulator namespace marker mismatch')
    env = dict(item.split('=', 1) for item in emulator['Config'].get('Env', []))
    for key, value in {'FLOCI_DOCKER_RESOURCE_NAMESPACE': namespace,
                       'FLOCI_SERVICES_DOCKER_NETWORK': NETWORK,
                       'FLOCI_NETWORK_SECURITY_GROUP_ENFORCEMENT_ENABLED': 'true'}.items():
        require(env.get(key) == value, 'unsafe emulator configuration: ' + key)
    require(env.get('FLOCI_PORT', '4566') == '4566', 'unexpected internal API port')
    require(emulator['HostConfig']['NetworkMode'] in (NETWORK, network_id), 'emulator on unexpected network')
    require(network['Id'] == network_id and network['Name'] == NETWORK, 'dedicated network identity changed')
    require(network.get('Labels', {}).get(MARKER) == namespace, 'network namespace marker mismatch')
    require(network['Driver'] == 'bridge' and network.get('Options', {}).get('com.docker.network.bridge.host_binding_ipv4') == '127.0.0.1', 'network lacks loopback default')
    require(emulator['NetworkSettings']['Networks'][NETWORK]['NetworkID'] == network_id, 'emulator network attachment mismatch')
    ports = bindings(emulator)
    require(set(ports) == {'4566/tcp'} and ports['4566/tcp'] == [{'HostIp': '127.0.0.1', 'HostPort': '14566'}], 'unexpected API publication')


def validate_children(namespace, guest, helper, children, network_id, instance_id, check_ports=True):
    owner = valid_namespace(namespace) + '/4566'
    require(re.fullmatch(r'i-(?:[a-f0-9]{8}|[a-f0-9]{17})', instance_id), 'invalid recorded instance ID')
    require(guest['Id'] != helper['Id'], 'guest and helper cannot be the same container')
    require(guest['HostConfig']['NetworkMode'] == 'container:' + helper['Id'], 'guest namespace-helper relationship changed')
    require(helper['HostConfig']['NetworkMode'] in (NETWORK, network_id), 'helper primary network mismatch')
    require(helper['NetworkSettings']['Networks'][NETWORK]['NetworkID'] == network_id, 'helper is outside the dedicated bridge')
    require(helper['Config']['Labels'].get('io.floci.security-group.helper') == 'true', 'referenced container is not the SG helper')
    require(guest['Config']['Labels'].get('io.floci.security-group.workload') == 'true', 'not an enforced workload')
    by_id = {item['Id']: item for item in children}
    require(len(by_id) == len(children) and guest['Id'] in by_id and helper['Id'] in by_id, 'incomplete child inventory')
    for item in [guest, helper] + children:
        labels = item['Config'].get('Labels') or {}
        require(labels.get('floci_namespace') == namespace and labels.get(OWNER) == owner,
                'child namespace/owner mismatch: ' + item['Id'])
        require(labels.get('io.floci.account') == '000000000000' and labels.get('io.floci.region') == 'ap-south-1', 'unexpected child account/region')
        if check_ports:
            bindings(item)
    for item in (guest, helper):
        labels = item['Config']['Labels']
        require(labels.get('io.floci.service') == 'ec2' and labels.get('io.floci.resource-id') == instance_id, 'EC2 helper/workload resource ownership mismatch')
    if check_ports:
        require(set(bindings(helper)) == {'22/tcp'}, 'unexpected helper port publication')
        require(not bindings(guest), 'application guest must not publish host ports')


def validate_resources(namespace, ids, instance_response, vpc_response, subnet_response, group_response):
    objects = [instance_response['Reservations'][0]['Instances'][0], vpc_response['Vpcs'][0],
               subnet_response['Subnets'][0], group_response['SecurityGroups'][0]]
    for item, key, recorded in zip(objects, ('InstanceId', 'VpcId', 'SubnetId', 'GroupId'),
                                   (ids['instance-id'], ids['vpc-id'], ids['subnet-id'], ids['security-group-id'])):
        require(item.get(key) == recorded, 'control-plane resource ID mismatch: ' + key)
        tags = {tag['Key']: tag['Value'] for tag in item.get('Tags', [])}
        require(tags.get('SmokeNamespace') == namespace, 'resource namespace tag mismatch: ' + key)
    instance, vpc, subnet, group = objects
    require(instance['VpcId'] == vpc['VpcId'] == subnet['VpcId'] == group['VpcId'], 'resources cross VPC ownership')
    require(instance['SubnetId'] == subnet['SubnetId'], 'instance subnet changed')
    require({item['GroupId'] for item in instance['SecurityGroups']} == {group['GroupId']}, 'instance security groups changed')
    require(not instance.get('IamInstanceProfile'), 'unexpected instance profile')


def read_ids(directory):
    ids = {}
    for key, prefix in [('instance-id', 'i'), ('vpc-id', 'vpc'), ('subnet-id', 'subnet'), ('security-group-id', 'sg')]:
        value = (directory / key).read_text().strip()
        require(re.fullmatch(prefix + r'-(?:[a-f0-9]{8}|[a-f0-9]{17})', value), 'invalid recorded resource ID: ' + key)
        ids[key] = value
    return ids


def inspect(kind, ids):
    command = ['docker', 'inspect'] if kind == 'container' else ['docker', 'network', 'inspect']
    return json.loads(subprocess.check_output(command + ids, text=True))


def snapshot(directory, full):
    namespace = valid_namespace((directory / 'namespace').read_text().strip())
    emulator_id = (directory / 'emulator-id').read_text().strip()
    network_id = (directory / 'network-id').read_text().strip()
    emulator = inspect('container', [emulator_id])[0]
    network = inspect('network', [network_id])[0]
    validate_control(namespace, emulator, network, emulator_id, network_id)
    data = {'namespace': namespace, 'emulator-id': emulator_id, 'network-id': network_id}
    if full:
        guest_id = (directory / 'guest-id').read_text().strip()
        require(re.fullmatch(r'[a-f0-9]{64}', guest_id), 'invalid recorded guest ID')
        guest = inspect('container', [guest_id])[0]
        mode = guest['HostConfig']['NetworkMode']
        require(re.fullmatch(r'container:[a-f0-9]{64}', mode), 'guest lacks a verified helper ID')
        helper = inspect('container', [mode.split(':', 1)[1]])[0]
        child_ids = subprocess.check_output(['docker', 'ps', '-aq', '--filter', 'label=floci_namespace=' + namespace, '--no-trunc'], text=True).split()
        require(child_ids, 'no namespaced children')
        children = inspect('container', child_ids)
        data.update(guest=guest, helper=helper, children=children)
    (directory / 'isolation-snapshot.json').write_text(json.dumps(dict(data, emulator=emulator, network=network), indent=2) + '\n')
    return data


def main():
    try:
        require(len(sys.argv) == 3 and sys.argv[1] in ('control', 'runtime', 'cleanup', 'ids'), 'usage: floci_smoke_isolation.py control|runtime|cleanup RESULTS')
        mode, directory = sys.argv[1], Path(sys.argv[2]).resolve()
        if mode == 'ids':
            valid_namespace((directory / 'namespace').read_text().strip())
            print(json.dumps(read_ids(directory), sort_keys=True))
            return 0
        data = snapshot(directory, mode != 'control')
        if mode != 'control':
            ids = read_ids(directory)
            validate_children(data['namespace'], data['guest'], data['helper'], data['children'], data['network-id'], ids['instance-id'], check_ports=mode == 'runtime')
            if mode == 'cleanup':
                validate_resources(data['namespace'], ids, *[json.loads((directory / name).read_text()) for name in (
                    'cleanup-instance.json', 'cleanup-vpc.json', 'cleanup-subnet.json', 'cleanup-security-group.json')])
                data.update(ids)
        print(json.dumps({key: value for key, value in data.items() if key not in ('guest', 'helper', 'children')}, sort_keys=True))
        return 0
    except (ValueError, KeyError, IndexError, TypeError, OSError, subprocess.CalledProcessError) as error:
        print('Smoke isolation rejected: ' + str(error), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
