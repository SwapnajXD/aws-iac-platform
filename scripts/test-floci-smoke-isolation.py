#!/usr/bin/env python3
"""Pure fixture/static smoke-isolation regressions; never invokes Docker or AWS."""
import copy
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('isolation', ROOT / 'scripts/floci_smoke_isolation.py')
isolation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(isolation)
NS = 'deploylab-smoke-11111111-1111-4111-8111-111111111111'
IID = 'i-' + '1' * 17
VPC = 'vpc-' + '2' * 17
SUBNET = 'subnet-' + '3' * 17
SG = 'sg-' + '4' * 17
EMU, NET, GUEST, HELPER = [char * 64 for char in 'abcd']


def fixtures():
    bridge = isolation.NETWORK
    emulator = {'Id': EMU, 'Name': '/' + bridge, 'State': {'Running': True},
                'Config': {'Labels': {isolation.MARKER: NS}, 'Env': [
                    'FLOCI_DOCKER_RESOURCE_NAMESPACE=' + NS, 'FLOCI_SERVICES_DOCKER_NETWORK=' + bridge,
                    'FLOCI_NETWORK_SECURITY_GROUP_ENFORCEMENT_ENABLED=true']},
                'HostConfig': {'NetworkMode': bridge, 'PortBindings': {'4566/tcp': [{'HostIp': '127.0.0.1', 'HostPort': '14566'}]}},
                'NetworkSettings': {'Networks': {bridge: {'NetworkID': NET}}, 'Ports': {'4566/tcp': [{'HostIp': '127.0.0.1', 'HostPort': '14566'}]}}}
    network = {'Id': NET, 'Name': bridge, 'Driver': 'bridge', 'Labels': {isolation.MARKER: NS},
               'Options': {'com.docker.network.bridge.host_binding_ipv4': '127.0.0.1'}}
    labels = {'floci_namespace': NS, 'io.floci.owner': NS + '/4566', 'io.floci.service': 'ec2',
              'io.floci.resource-id': IID, 'io.floci.account': '000000000000', 'io.floci.region': 'ap-south-1'}
    helper = {'Id': HELPER, 'Config': {'Labels': dict(labels, **{'io.floci.security-group.helper': 'true'})},
              'HostConfig': {'NetworkMode': bridge, 'PortBindings': {'22/tcp': [{'HostIp': '', 'HostPort': '2200'}]}},
              'NetworkSettings': {'Networks': {bridge: {'NetworkID': NET}}, 'Ports': {'22/tcp': [{'HostIp': '127.0.0.1', 'HostPort': '2200'}]}}}
    guest = {'Id': GUEST, 'Config': {'Labels': dict(labels, **{'io.floci.security-group.workload': 'true'})},
             'HostConfig': {'NetworkMode': 'container:' + HELPER, 'PortBindings': {}}, 'NetworkSettings': {'Ports': {}}}
    return emulator, network, guest, helper, [guest, helper]


def resources():
    tag = [{'Key': 'SmokeNamespace', 'Value': NS}]
    ids = {'instance-id': IID, 'vpc-id': VPC, 'subnet-id': SUBNET, 'security-group-id': SG}
    instance = {'Reservations': [{'Instances': [{'InstanceId': IID, 'VpcId': VPC, 'SubnetId': SUBNET,
                 'SecurityGroups': [{'GroupId': SG}], 'Tags': copy.deepcopy(tag)}]}]}
    vpc = {'Vpcs': [{'VpcId': VPC, 'Tags': copy.deepcopy(tag)}]}
    subnet = {'Subnets': [{'SubnetId': SUBNET, 'VpcId': VPC, 'Tags': copy.deepcopy(tag)}]}
    group = {'SecurityGroups': [{'GroupId': SG, 'VpcId': VPC, 'Tags': copy.deepcopy(tag)}]}
    return ids, instance, vpc, subnet, group


class IsolationTests(unittest.TestCase):
    def test_valid_effective_bindings_and_owner(self):
        emulator, network, guest, helper, children = fixtures()
        isolation.validate_control(NS, emulator, network, EMU, NET)
        isolation.validate_children(NS, guest, helper, children, NET, IID)
        helper['NetworkSettings']['Ports']['22/tcp'].append({'HostIp': '::1', 'HostPort': '2200'})
        isolation.validate_children(NS, guest, helper, children, NET, IID)

    def test_uuid_is_fresh_per_execution(self):
        source = (ROOT / 'scripts/floci-deploylab-smoke.sh').read_text()
        expression = re.search(r"smoke_namespace=\$\(python3 -c '([^']+)'\)", source)[1]
        first, second = [subprocess.check_output(['python3', '-c', expression], text=True).strip() for _ in range(2)]
        isolation.valid_namespace(first)
        isolation.valid_namespace(second)
        self.assertNotEqual(first, second)
        for invalid in ('4566', 'deploylab-smoke', NS.upper(), 'deploylab-smoke-11111111-1111-1111-8111-111111111111'):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError): isolation.valid_namespace(invalid)

    def test_rejects_control_namespace_network_and_identity_changes(self):
        for change in ('owner', 'namespace_env', 'service_network', 'sg_disabled', 'network_default', 'network_label', 'emulator_id', 'network_id', 'api_host', 'api_port'):
            emulator, network, *_ = fixtures()
            if change == 'owner': emulator['Config']['Labels'][isolation.MARKER] = 'other'
            if change == 'namespace_env': emulator['Config']['Env'][0] = 'FLOCI_DOCKER_RESOURCE_NAMESPACE='
            if change == 'service_network': emulator['Config']['Env'][1] = 'FLOCI_SERVICES_DOCKER_NETWORK=bridge'
            if change == 'sg_disabled': emulator['Config']['Env'][2] = 'FLOCI_NETWORK_SECURITY_GROUP_ENFORCEMENT_ENABLED=false'
            if change == 'network_default': network['Options'] = {}
            if change == 'network_label': network['Labels'][isolation.MARKER] = 'other'
            if change == 'emulator_id': emulator['Id'] = 'e' * 64
            if change == 'network_id': network['Id'] = 'e' * 64
            if change == 'api_host': emulator['NetworkSettings']['Ports']['4566/tcp'][0]['HostIp'] = '0.0.0.0'
            if change == 'api_port': emulator['NetworkSettings']['Ports']['4566/tcp'][0]['HostPort'] = '4566'
            with self.subTest(change=change), self.assertRaises(ValueError):
                isolation.validate_control(NS, emulator, network, EMU, NET)

    def test_rejects_any_nonloopback_effective_helper_binding(self):
        for address in ('', '0.0.0.0', '::', '192.168.1.10', 'not-an-ip'):
            _, _, guest, helper, children = fixtures()
            helper['NetworkSettings']['Ports']['22/tcp'].append({'HostIp': address, 'HostPort': '2200'})
            with self.subTest(address=address), self.assertRaises(ValueError):
                isolation.validate_children(NS, guest, helper, children, NET, IID)

    def test_requested_bindings_require_effective_loopback_proof(self):
        for change in ('unresolved', 'explicit_wildcard', 'application_port'):
            _, _, guest, helper, children = fixtures()
            if change == 'unresolved': helper['NetworkSettings']['Ports'] = {}
            if change == 'explicit_wildcard': helper['HostConfig']['PortBindings']['22/tcp'][0]['HostIp'] = '0.0.0.0'
            if change == 'application_port': guest['NetworkSettings']['Ports'] = {'8080/tcp': [{'HostIp': '127.0.0.1', 'HostPort': '30000'}]}
            with self.subTest(change=change), self.assertRaises(ValueError):
                isolation.validate_children(NS, guest, helper, children, NET, IID)

    def test_rejects_helper_workload_and_extra_child_ownership_mismatch(self):
        for change in ('helper_owner', 'guest_namespace', 'missing_owner', 'resource_id', 'helper_network', 'guest_relation', 'extra_child'):
            _, _, guest, helper, children = fixtures()
            if change == 'helper_owner': helper['Config']['Labels']['io.floci.owner'] = '4566'
            if change == 'guest_namespace': guest['Config']['Labels']['floci_namespace'] = 'other'
            if change == 'missing_owner': helper['Config']['Labels'].pop('io.floci.owner')
            if change == 'resource_id': helper['Config']['Labels']['io.floci.resource-id'] = 'i-' + '9' * 17
            if change == 'helper_network': helper['NetworkSettings']['Networks'][isolation.NETWORK]['NetworkID'] = 'e' * 64
            if change == 'guest_relation': guest['HostConfig']['NetworkMode'] = 'container:' + 'e' * 64
            if change == 'extra_child':
                extra = copy.deepcopy(helper); extra['Id'] = 'e' * 64; extra['Config']['Labels']['io.floci.owner'] = '4566'; children.append(extra)
            with self.subTest(change=change), self.assertRaises(ValueError):
                isolation.validate_children(NS, guest, helper, children, NET, IID)

    def test_cleanup_can_remove_owned_binding_violation_but_not_foreign_helper(self):
        _, _, guest, helper, children = fixtures()
        helper['NetworkSettings']['Ports']['22/tcp'][0]['HostIp'] = '0.0.0.0'
        isolation.validate_children(NS, guest, helper, children, NET, IID, check_ports=False)
        helper['Config']['Labels']['io.floci.owner'] = '4566'
        with self.assertRaises(ValueError):
            isolation.validate_children(NS, guest, helper, children, NET, IID, check_ports=False)

    def test_resource_ownership_is_required_for_every_cleanup_target(self):
        isolation.validate_resources(NS, *resources())
        for index in range(1, 5):
            args = list(copy.deepcopy(resources()))
            objects = [args[1]['Reservations'][0]['Instances'][0], args[2]['Vpcs'][0], args[3]['Subnets'][0], args[4]['SecurityGroups'][0]]
            objects[index - 1]['Tags'] = []
            with self.subTest(index=index), self.assertRaises(ValueError):
                isolation.validate_resources(NS, *args)

    def test_cleanup_rejects_cross_resource_relationships(self):
        for change in ('instance', 'vpc', 'subnet', 'group', 'profile'):
            args = list(copy.deepcopy(resources()))
            instance = args[1]['Reservations'][0]['Instances'][0]
            if change == 'instance': instance['InstanceId'] = 'i-' + '9' * 17
            if change == 'vpc': args[3]['Subnets'][0]['VpcId'] = 'vpc-' + '9' * 17
            if change == 'subnet': instance['SubnetId'] = 'subnet-' + '9' * 17
            if change == 'group': instance['SecurityGroups'] = [{'GroupId': 'sg-' + '9' * 17}]
            if change == 'profile': instance['IamInstanceProfile'] = {'Arn': 'unexpected'}
            with self.subTest(change=change), self.assertRaises(ValueError):
                isolation.validate_resources(NS, *args)

    def test_recorded_ids_fail_before_docker_or_api_access(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            for key, value in resources()[0].items(): (directory / key).write_text(value)
            self.assertEqual(isolation.read_ids(directory), resources()[0])
            (directory / 'instance-id').write_text('--endpoint-url')
            with self.assertRaises(ValueError): isolation.read_ids(directory)

    def test_shell_guards_precede_mutation_and_acceptance(self):
        smoke = (ROOT / 'scripts/floci-deploylab-smoke.sh').read_text()
        cleanup = (ROOT / 'scripts/floci-deploylab-cleanup.sh').read_text()
        self.assertIn('--opt com.docker.network.bridge.host_binding_ipv4=127.0.0.1', smoke)
        for setting in ('FLOCI_DOCKER_RESOURCE_NAMESPACE=$smoke_namespace', 'FLOCI_SERVICES_DOCKER_NETWORK=floci-deploylab-smoke', 'FLOCI_NETWORK_SECURITY_GROUP_ENFORCEMENT_ENABLED=true'):
            self.assertIn(setting, smoke)
        self.assertLess(smoke.index('floci_smoke_isolation.py" control'), smoke.index('floci_aws ec2 create-vpc'))
        self.assertLess(smoke.index('floci_smoke_isolation.py" runtime'), smoke.index('healthy=false'))
        self.assertGreater(smoke.rindex('floci_smoke_isolation.py" runtime'), smoke.index('repeated-startup.log'))
        for resource in ('vpc', 'subnet', 'security-group', 'instance'):
            self.assertIn('ResourceType=' + resource + ',Tags=[{Key=SmokeNamespace,Value=$smoke_namespace}]', smoke)
        self.assertLess(cleanup.index('floci_smoke_isolation.py" control'), cleanup.index('floci_aws ec2 describe-instances'))
        self.assertLess(cleanup.index('floci_smoke_isolation.py" cleanup'), cleanup.index('floci_aws ec2 terminate-instances'))
        self.assertIn('set -euo pipefail', cleanup)
        self.assertIn('docker rm "${plan[4]}"', cleanup)
        self.assertIn('docker network rm "${plan[5]}"', cleanup)
        self.assertNotRegex(cleanup, r'docker (?:container |network )?prune')


if __name__ == '__main__':
    unittest.main()
