#!/usr/bin/env python3
"""Offline tests: no emulator, credentials, Docker or SSH required."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import types
import unittest
from unittest.mock import patch
import floci_controller_probe as probe

spec = importlib.util.spec_from_file_location('verify', Path(__file__).with_name('verify-floci-controller.py'))
verify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify)


class ControllerTests(unittest.TestCase):
    def test_sanitizer_removes_secrets(self):
        row = {'event': 'http_request', 'level': 'info', 'status': 200, 'route': '/readyz',
               'message': 'secret', 'Authorization': 'secret', 'exception': 'secret', 'token': 'secret'}
        safe = probe.sanitized_logs(json.dumps(row))[0]
        self.assertEqual(safe, {k: row[k] for k in ('event', 'level', 'status', 'route')})
        self.assertNotIn('secret', json.dumps(safe))

    def test_unknown_and_malformed_fields(self):
        for row in ([], None, {'event': [], 'level': {}, 'method': [], 'route': []},
                    {'event': 'secret', 'timestamp': 'secret', 'durationMs': float('inf'), 'status': True}):
            self.assertEqual(probe.sanitized_logs(json.dumps(row)), [{'event': 'unstructured_or_unknown_event_omitted'}])
        self.assertEqual(len(probe.sanitized_logs('secret\n' * 100)), 40)

    def test_log_bounds_and_owner(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/'log'
            path.write_text(json.dumps({'event': 'http_request'}) + '\n' + 'secret\n'*5000)
            self.assertEqual(len(probe.log_tail(path, os.getuid())), 40)
            with self.assertRaises(AssertionError):
                probe.log_tail(path, os.getuid()+1)

    def test_log_symlink_and_fifo_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/'log'
            path.write_text('secret')
            link = Path(root)/'link'
            link.symlink_to(path)
            with self.assertRaises(OSError):
                probe.log_tail(link, os.getuid())
            fifo = Path(root)/'fifo'
            os.mkfifo(fifo)
            with self.assertRaises(AssertionError):
                probe.log_tail(fifo, os.getuid())

    def test_loopback_only(self):
        container = {'NetworkSettings': {'Ports': {'22/tcp': [{'HostIp': '127.0.0.1'}]}}, 'HostConfig': {}}
        probe.published(container)
        container['NetworkSettings']['Ports']['22/tcp'][0]['HostIp'] = '0.0.0.0'
        with self.assertRaises(AssertionError):
            probe.published(container)

    def test_explicit_endpoint_and_authorization(self):
        for endpoint, authorized in (('https://ec2.ap-south-1.amazonaws.com', True), ('http://hermes:4566', False), ('http://user:pass@hermes:4566', True)):
            with self.assertRaises(verify.Failure) as failure:
                verify.validate_inputs(types.SimpleNamespace(endpoint=endpoint, authorize_read_only_ssh=authorized))
            self.assertEqual(failure.exception.code, 2)

    def test_aws_dummy_environment_and_endpoint(self):
        args = types.SimpleNamespace(endpoint='http://hermes:4566', region='ap-south-1')
        with patch.object(verify, 'command', return_value=types.SimpleNamespace(returncode=0, stdout=b'{}')) as call:
            verify.aws(args, 'ec2', 'describe-instances')
        argv, env = call.call_args.args
        self.assertIn(args.endpoint, argv)
        self.assertEqual(env['AWS_SECRET_ACCESS_KEY'], 'test')
        self.assertEqual(env['AWS_CONFIG_FILE'], '/dev/null')
        self.assertNotIn('AWS_PROFILE', env)

    def test_transport_failure_exit(self):
        with patch.object(verify.subprocess, 'run', side_effect=subprocess.TimeoutExpired('secret', 1)):
            with self.assertRaises(verify.Failure) as failure:
                verify.command(['ssh'])
        self.assertEqual(failure.exception.code, 3)
        self.assertNotIn('secret', str(failure.exception))

    def test_probe_bound_exit(self):
        with patch.object(verify.subprocess, 'run', return_value=types.SimpleNamespace(stdout=b'x'*1048577)):
            with self.assertRaises(verify.Failure) as failure:
                verify.command(['ssh'])
        self.assertEqual(failure.exception.code, 5)

    def test_alb_identity_and_release(self):
        release = dict(version='v1', source_commit='commit', build_time='time', image_digest='repo@sha256:digest')
        responses = {p: {'status': 200} for p in probe.PATHS}
        responses['/version']['json'] = dict(version='v1', gitSha='commit', buildTime='time', imageDigest='sha256:digest', environment='dev')
        responses['/api/runtime']['json'] = dict(instanceId='i-1', respondingInstance='i-1', region='ap-south-1', availabilityZone='ap-south-1a', environment='dev')
        instances = [{'InstanceId': 'i-1', 'Placement': {'AvailabilityZone': 'ap-south-1a'}}]
        verify.verify_application(responses, release, instances, 'ap-south-1')
        responses['/api/runtime']['json']['instanceId'] = 'invented'
        with self.assertRaises(verify.Failure) as failure:
            verify.verify_application(responses, release, instances, 'ap-south-1')
        self.assertEqual(failure.exception.code, 4)

    def test_membership_and_target_fail_closed(self):
        import copy
        lt = {'LaunchTemplateId': 'lt-1', 'Version': '6'}
        group = dict(DesiredCapacity=1, SuspendedProcesses=[], LaunchTemplate=lt,
                     VPCZoneIdentifier='subnet-1', Instances=[dict(InstanceId='i-1', LifecycleState='InService', HealthStatus='Healthy', LaunchTemplate=lt)])
        instance = dict(InstanceId='i-1', State={'Name': 'running'}, ImageId='ami-1', VpcId='vpc-1', SubnetId='subnet-1')
        template = dict(ImageId='ami-1', MetadataOptions={'HttpTokens': 'required', 'HttpPutResponseHopLimit': 1})
        lb = dict(VpcId='vpc-1', State={'Code': 'active'})
        target = dict(Target={'Id': 'i-1', 'Port': 8080}, TargetHealth={'State': 'healthy'})
        verify.verify_discovery(group, [instance], template, lb, [target], {'ami_id': 'ami-1'})
        for changed, key, value in ((group, 'SuspendedProcesses', [{}]), (template, 'ImageId', 'wrong'),
                                    (template, 'IamInstanceProfile', {'Name': 'unexpected'}),
                                    (instance, 'PublicIpAddress', 'unexpected'), (target, 'TargetHealth', {'State': 'unhealthy'})):
            original = copy.deepcopy(changed)
            changed[key] = value
            with self.assertRaises(verify.Failure):
                verify.verify_discovery(group, [instance], template, lb, [target], {'ami_id': 'ami-1'})
            changed.clear()
            changed.update(original)

    def test_guest_program_compiles(self):
        compile(verify.guest_reader(), '<guest-read-only>', 'exec')

    def test_private_failure_report(self):
        with tempfile.TemporaryDirectory() as root:
            out = Path(root)/'new'
            argv = ['verify']
            for name in ('endpoint','region','asg','alb','controller','alb-connect-ip','ssh-host','release','image-manifest'):
                argv += ['--'+name, 'unused']
            argv += ['--output-dir', str(out)]
            with patch('sys.argv', argv), patch.object(verify, 'run', side_effect=verify.Failure(4, 'Identity mismatch')):
                self.assertEqual(verify.main(), 4)
            report = json.loads((out/'acceptance.json').read_text())
            self.assertEqual(report['status'], 'FAIL')
            self.assertEqual((out/'acceptance.json').stat().st_mode & 0o077, 0)
            with patch('sys.argv', argv), patch.object(verify, 'run') as run:
                self.assertEqual(verify.main(), 2)
                run.assert_not_called()
            self.assertEqual(json.loads((out/'acceptance.json').read_text()), report)


if __name__ == '__main__':
    unittest.main()
