"""Offline only: fake host commands, HTTP, time and notification; no service actions."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent
loader = importlib.util.spec_from_file_location('persistent', ROOT / 'floci-persistent.py')
m = importlib.util.module_from_spec(loader)
loader.loader.exec_module(m)
INVOCATION = 'a' * 32


class EndMonitor(Exception):
    pass


class FakeHost:
    def __init__(self):
        self.now = 0
        self.calls = []
        self.notices = []
        self.health_calls = []
        self.healthy = True
        self.docker_ready_at = 0
        self.tail_ready_at = 0
        self.end_monitor = False
        self.exit_after_ready = False
        self.exit_code = 0
        self.stop_timeout = False
        self.data = {'device': 1, 'inode': 100}
        self.spec = json.loads((ROOT / 'profile.spec.example.json').read_text())
        self.spec.update(security_reviewed=True, guard_tables=[['inet', 'test_guard']])
        s = self.spec
        self.c = {
            'Id': s['container_id'], 'Name': '/' + s['container_name'], 'Image': s['image_id'],
            'HostConfig': {'RestartPolicy': {'Name': 'no', 'MaximumRetryCount': 0},
                           'PortBindings': {'4566/tcp': [{'HostIp': s['tailscale_ip'], 'HostPort': '4566'}]}},
            'Config': {'Env': ['FLOCI_SERVICES_DOCKER_NETWORK=' + s['helper_network'],
                              'FLOCI_NETWORK_SECURITY_GROUP_ENFORCEMENT_ENABLED=true']},
            'Mounts': [{'Type': 'bind', 'Source': s['data_source'], 'Destination': '/app/data', 'RW': True},
                       {'Type': 'bind', 'Source': s['catalog_source'],
                        'Destination': '/app/config/ec2-image-catalog.yaml', 'RW': False}],
            'NetworkSettings': {'Networks': {s['helper_network']: {
                'NetworkID': s['helper_network_id'], 'IPAMConfig': {'IPv4Address': s['helper_ip']}}}},
            'State': {'Running': True, 'ExitCode': 0, 'StartedAt': 'unchanged'},
            'RestartCount': 0,
        }
        self.net = {'Id': s['helper_network_id'], 'Name': s['helper_network'],
                    'Options': {'com.docker.network.bridge.host_binding_ipv4': '127.0.0.1'}}
        self.rules = {'nftables': [{'table': {'family': 'inet', 'name': 'test_guard', 'handle': 4}},
                                 {'rule': {'expr': [{'drop': None}]}}]}

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds
        if self.notices:
            if self.exit_after_ready:
                self.c['State'].update(Running=False, ExitCode=self.exit_code)
            if self.end_monitor:
                raise EndMonitor()

    def digest(self, path):
        return self.spec['catalog_sha256']

    def data_check(self, path):
        return copy.deepcopy(self.data)

    def run(self, args, timeout=15, deadline=None):
        self.calls.append((list(args), timeout, deadline))
        if deadline is not None and self.now >= deadline:
            raise m.Failure('operation deadline exhausted', 1)
        if args[:2] == ['docker', 'info']:
            if self.now < self.docker_ready_at:
                raise m.Failure('host command failed: docker', 1)
            return '27.0.0'
        if args[:2] == ['docker', 'start']:
            self.c['State']['Running'] = True
            return self.spec['container_id']
        if args[:2] == ['docker', 'stop']:
            if self.stop_timeout:
                raise m.Failure('host command failed: docker', 1)
            self.c['State']['Running'] = False
            return self.spec['container_id']
        if args[:2] == ['systemctl', 'show']:
            return INVOCATION + '\n'
        raise AssertionError('unreviewed command: ' + repr(args))

    def js(self, args, deadline=None):
        self.calls.append((list(args), 15, deadline))
        if deadline is not None and self.now >= deadline:
            raise m.Failure('operation deadline exhausted', 1)
        if args[:2] == ['docker', 'inspect']:
            return [copy.deepcopy(self.c)]
        if args[:3] == ['docker', 'network', 'inspect']:
            return [copy.deepcopy(self.net)]
        if args[0] == 'nft':
            return copy.deepcopy(self.rules)
        if args[0] == 'tailscale':
            return {'BackendState': 'Running' if self.now >= self.tail_ready_at else 'Starting',
                    'TailscaleIPs': [self.spec['tailscale_ip']]}
        if args[0] == 'ip':
            return [{'addr_info': [{'local': self.spec['tailscale_ip']}]}]
        raise AssertionError('unreviewed command: ' + repr(args))

    def health(self, spec, deadline):
        self.health_calls.append(self.now)
        return self.healthy(self.now) if callable(self.healthy) else self.healthy

    def notify(self, value):
        self.notices.append(value)


class SupervisorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.owner = patch.object(m, 'OWNER_UID', os.getuid())
        self.owner.start()
        self.addCleanup(self.owner.stop)
        self.env = patch.dict(os.environ, INVOCATION_ID=INVOCATION)
        self.env.start()
        self.addCleanup(self.env.stop)
        self.host = FakeHost()
        self.supervisor = m.Supervisor({'spec': self.host.spec}, self.host, self.base, self.base)
        inventory, _ = self.supervisor.inventory()
        self.supervisor.profile['inventory'] = inventory
        self.host.calls.clear()

    def tearDown(self):
        if self.supervisor.lock is not None:
            os.close(self.supervisor.lock)

    def mutations(self):
        return [args for args, _, _ in self.host.calls if args[:2] in (['docker', 'start'], ['docker', 'stop'])]

    def ready(self):
        m.write_private(self.base / 'ready.json', {'invocation': INVOCATION,
                                                 'container': self.host.spec['container_id']})

    def test_adopt_running_without_mutation(self):
        before = copy.deepcopy(self.host.c)
        self.host.end_monitor = True
        with self.assertRaises(EndMonitor):
            self.supervisor.supervise()
        self.assertEqual(self.host.c, before)
        self.assertEqual(self.mutations(), [])
        self.assertEqual(len(self.host.notices), 1)
        self.assertIn('READY=1', self.host.notices[0])

    def test_start_stopped_container_only_by_full_id(self):
        m.write_private(self.base / 'adopted.json', {'container': self.host.spec['container_id']})
        self.host.c['State']['Running'] = False
        self.host.end_monitor = True
        with self.assertRaises(EndMonitor):
            self.supervisor.supervise()
        self.assertEqual(self.mutations(), [['docker', 'start', self.host.spec['container_id']]])

    def test_first_activation_refuses_stopped_container(self):
        self.host.c['State']['Running'] = False
        with self.assertRaisesRegex(m.Failure, 'first activation requires a running container'):
            self.supervisor.supervise()
        self.assertEqual(self.mutations(), [])

    def test_adoption_record_for_another_container_refuses_start(self):
        m.write_private(self.base / 'adopted.json', {'container': 'f' * 64})
        self.host.c['State']['Running'] = False
        with self.assertRaisesRegex(m.Failure, 'adoption ownership mismatch'):
            self.supervisor.supervise()
        self.assertEqual(self.mutations(), [])

    def test_delayed_dependencies_and_health_before_notification(self):
        self.host.docker_ready_at = 4
        self.host.tail_ready_at = 10
        self.host.healthy = lambda now: now >= 20
        self.host.end_monitor = True
        with self.assertRaises(EndMonitor):
            self.supervisor.supervise()
        self.assertGreaterEqual(self.host.health_calls[-1], 20)
        self.assertEqual(self.mutations(), [])

    def test_dependency_timeout_bounded_no_start(self):
        self.host.docker_ready_at = 1000
        with self.assertRaisesRegex(m.Failure, 'dependency readiness timeout') as failure:
            self.supervisor.supervise()
        self.assertEqual(failure.exception.code, 1)
        self.assertEqual(self.host.now, 120)
        self.assertEqual(self.mutations(), [])
        self.assertEqual(self.host.notices, [])

    def test_initial_health_timeout_latches_without_stop(self):
        self.host.healthy = False
        with self.assertRaisesRegex(m.Failure, 'initial health readiness timeout') as failure:
            self.supervisor.supervise()
        self.assertEqual(failure.exception.code, 78)
        self.assertEqual(self.host.now, 180)
        self.assertEqual(self.mutations(), [])
        self.assertTrue(self.host.c['State']['Running'])
        self.assertEqual(self.host.notices, [])

    def test_unexpected_exit_zero_and_nonzero_retry_without_stop(self):
        for code in (0, 255):
            with self.subTest(code=code):
                self.host.exit_code = code
                self.host.exit_after_ready = True
                self.host.c['State']['Running'] = True
                with self.assertRaisesRegex(m.Failure, 'unexpected container exit') as failure:
                    self.supervisor.supervise()
                self.assertEqual(failure.exception.code, 1)
                self.assertEqual(self.supervisor.stop('exit-code', INVOCATION), 'failure cleanup: detached')
                os.close(self.supervisor.lock)
                self.supervisor.lock = None
        self.assertEqual(self.mutations(), [])

    def test_runtime_health_failure_latches_no_stop(self):
        self.host.healthy = lambda now: now == 0
        with self.assertRaisesRegex(m.Failure, 'running container unhealthy') as failure:
            self.supervisor.supervise()
        self.assertEqual(failure.exception.code, 78)
        self.assertEqual(self.host.now, 45)
        self.supervisor.stop('exit-code', INVOCATION)
        self.assertEqual(self.mutations(), [])

    def test_retry_exhaustion_precedes_fourth_host_attempt(self):
        self.host.exit_after_ready = True
        for attempt in range(3):
            with self.assertRaisesRegex(m.Failure, 'unexpected container exit'):
                self.supervisor.supervise()
            os.close(self.supervisor.lock)
            self.supervisor.lock = None
            self.host.now += 15
        before = len(self.host.calls)
        with self.assertRaisesRegex(m.Failure, 'retry budget exhausted') as failure:
            self.supervisor.supervise()
        self.assertEqual(failure.exception.code, 78)
        self.assertEqual(len(self.host.calls), before)
        self.assertLessEqual(len(self.mutations()), 2)

    def test_budget_window_expires_and_is_not_reset_by_resume(self):
        for _ in range(3):
            self.supervisor.budget()
        with self.assertRaisesRegex(m.Failure, 'retry budget exhausted'):
            self.supervisor.budget()
        self.host.now = 1801
        self.supervisor.budget()
        self.assertEqual(m.secure_read(self.base / 'attempts.json')['times'], [1801])

    def test_intentional_maintenance_stop_and_hold(self):
        self.ready()
        self.supervisor.token('maintenance')
        m.write_private(self.base / 'maintenance.json', {'container': self.host.spec['container_id']})
        self.assertEqual(self.supervisor.stop('success', INVOCATION), 'graceful shutdown complete')
        self.assertEqual(self.mutations(), [['docker', 'stop', '--time=-1', self.host.spec['container_id']]])
        self.host.calls.clear()
        with self.assertRaisesRegex(m.Failure, 'intentional maintenance'):
            self.supervisor.supervise()
        self.assertEqual(self.host.calls, [])

    def test_identity_and_preservation_mismatch_never_mutate(self):
        changes = [lambda: self.host.c.update(Id='f' * 64),
                   lambda: self.host.c.update(Image='sha256:' + 'f' * 64),
                   lambda: self.host.c['HostConfig'].update(RestartPolicy={'Name': 'always'}),
                   lambda: self.host.c['Mounts'][0].update(Source='/different'),
                   lambda: self.host.c['Mounts'][1].update(RW=True),
                   lambda: self.host.c['Config']['Env'].append('UNEXPECTED_SETTING=true'),
                   lambda: self.host.c['Config'].update(StopSignal='SIGKILL'),
                   lambda: self.host.net['Options'].update({'com.docker.network.bridge.host_binding_ipv4': '0.0.0.0'}),
                   lambda: self.host.rules['nftables'].append({'rule': {'expr': [{'accept': None}]}})]
        original = copy.deepcopy((self.host.c, self.host.net, self.host.rules))
        for change in changes:
            with self.subTest(change=change):
                self.host.c, self.host.net, self.host.rules = copy.deepcopy(original)
                change()
                with self.assertRaises(m.Failure) as failure:
                    self.supervisor.dependencies()
                self.assertEqual(failure.exception.code, 78)
        self.assertEqual(self.mutations(), [])

    def test_catalog_change_and_public_bind_fail(self):
        with patch.object(self.host, 'digest', return_value='f' * 64):
            with self.assertRaisesRegex(m.Failure, 'catalog hash mismatch'):
                self.supervisor.verify()
        self.host.c['HostConfig']['PortBindings']['4566/tcp'][0]['HostIp'] = '0.0.0.0'
        with self.assertRaisesRegex(m.Failure, 'nonprivate port'):
            self.supervisor.verify()
        self.assertEqual(self.mutations(), [])

    def test_replaced_data_directory_latches_even_with_same_path(self):
        self.host.data['inode'] += 1
        with self.assertRaisesRegex(m.Failure, 'preservation guard drift') as failure:
            self.supervisor.dependencies()
        self.assertEqual(failure.exception.code, 78)
        self.assertEqual(self.mutations(), [])

    def test_detach_rollback_keeps_running_and_consumes_token(self):
        self.ready()
        self.supervisor.token('detach')
        before = copy.deepcopy(self.host.c)
        self.assertIn('container untouched', self.supervisor.stop('success', INVOCATION))
        self.assertEqual(self.host.c, before)
        self.assertEqual(self.mutations(), [])
        self.assertFalse((self.base / 'stop-mode.json').exists())

    def test_stale_or_other_invocation_detach_token_fails_closed(self):
        self.ready()
        for age, invocation in ((121, INVOCATION), (0, 'b' * 32)):
            m.write_private(self.base / 'stop-mode.json', {'mode': 'detach', 'invocation': invocation,
                                                        'at': self.host.now - age})
            with self.assertRaisesRegex(m.Failure, 'stale stop marker'):
                self.supervisor.stop('success', INVOCATION)
        self.assertEqual(self.mutations(), [])

    def test_failed_start_stop_timeout_does_not_touch_container(self):
        self.assertIn('detached', self.supervisor.stop('timeout', INVOCATION))
        self.assertEqual(self.mutations(), [])

    def test_stop_client_timeout_never_force_kills(self):
        self.ready()
        self.host.stop_timeout = True
        with self.assertRaises(m.Failure):
            self.supervisor.stop('success', INVOCATION)
        self.assertTrue(self.host.c['State']['Running'])
        self.assertEqual(self.mutations(), [['docker', 'stop', '--time=-1', self.host.spec['container_id']]])
        self.assertLessEqual(sum(timeout for args, timeout, _ in self.host.calls if args[:2] == ['docker', 'stop']), 65)

    def test_duplicate_owner_fails(self):
        self.supervisor.acquire()
        other = m.Supervisor(self.supervisor.profile, self.host, self.base, self.base)
        try:
            with self.assertRaisesRegex(m.Failure, 'already owns'):
                other.acquire()
        finally:
            os.close(other.lock)

    def test_private_files_reject_symlink_and_world_readable_mode(self):
        path = self.base / 'private.json'
        m.write_private(path, {'safe': True})
        path.chmod(0o644)
        with self.assertRaisesRegex(m.Failure, 'ownership/mode'):
            m.secure_read(path)
        link = self.base / 'link.json'
        link.symlink_to(path)
        with self.assertRaises(OSError):
            m.secure_read(link)

    def test_unreviewed_security_spec_is_rejected(self):
        spec = copy.deepcopy(self.host.spec)
        spec['security_reviewed'] = False
        with self.assertRaises(m.Failure):
            m.spec_check(spec)

    def test_maintenance_and_resume_cli_do_not_reset_budget_or_start(self):
        self.ready()
        self.supervisor.budget()
        before = m.secure_read(self.base / 'attempts.json')
        path = self.base / 'profile.json'
        m.write_private(path, self.supervisor.profile)
        with patch.object(m, 'Supervisor', return_value=self.supervisor), \
                patch.object(m.os, 'geteuid', return_value=0), patch.object(m, 'STATE', self.base), \
                patch('builtins.print'):
            m.main(['maintenance', '--profile', str(path)])
            self.assertTrue((self.base / 'maintenance.json').exists())
            self.supervisor.stop('success', INVOCATION)
            m.main(['resume', '--profile', str(path)])
        self.assertFalse((self.base / 'maintenance.json').exists())
        self.assertEqual(before, m.secure_read(self.base / 'attempts.json'))
        self.assertEqual(self.mutations(), [['docker', 'stop', '--time=-1', self.host.spec['container_id']]])

    def test_direct_supervisor_signal_detaches_without_docker_stop(self):
        path = self.base / 'profile.json'
        m.write_private(path, self.supervisor.profile)
        signals = (signal.SIGTERM, signal.SIGINT, signal.SIGHUP)
        previous = {sig: signal.getsignal(sig) for sig in signals}
        try:
            with patch.object(m, 'Supervisor', return_value=self.supervisor), \
                    patch.object(m.os, 'geteuid', return_value=0), \
                    patch.object(self.supervisor, 'supervise', side_effect=lambda: signal.raise_signal(signal.SIGTERM)):
                with self.assertRaises(m.Detached):
                    m.main(['supervise', '--profile', str(path)])
        finally:
            for sig, handler in previous.items():
                signal.signal(sig, handler)
        self.assertEqual(self.mutations(), [])

    def test_only_matching_execstop_acknowledgment_allows_clean_supervisor_exit(self):
        self.assertFalse(self.supervisor.normal_stop_requested())
        self.supervisor.acknowledge_stop(INVOCATION)
        self.assertTrue(self.supervisor.normal_stop_requested())
        self.host.now += 121
        self.assertFalse(self.supervisor.normal_stop_requested())
        self.supervisor.acknowledge_stop('b' * 32)
        self.assertFalse(self.supervisor.normal_stop_requested())

    def test_snapshot_cli_only_reads_host_and_preserves_existing_output(self):
        spec = self.base / 'spec.json'
        out = self.base / 'snapshot.json'
        m.write_private(spec, self.host.spec)
        with patch.object(m, 'Host', return_value=self.host), patch.object(m.os, 'geteuid', return_value=0), \
                patch('builtins.print'):
            m.main(['snapshot', '--spec', str(spec), '--output', str(out)])
            before = out.read_bytes()
            with self.assertRaisesRegex(m.Failure, 'already exists'):
                m.main(['snapshot', '--spec', str(spec), '--output', str(out)])
        self.assertEqual(out.read_bytes(), before)
        self.assertEqual(m.secure_read(out), self.supervisor.profile)
        self.assertEqual(self.mutations(), [])


class HostTests(unittest.TestCase):
    def test_host_command_timeout_and_sanitized_errors(self):
        host = m.Host()
        with patch.object(m.subprocess, 'run', side_effect=subprocess.TimeoutExpired('secret', 5)) as run:
            with self.assertRaises(m.Failure) as failure:
                host.run(['docker', 'inspect', 'secret'], deadline=host.clock() + 5)
            self.assertNotIn('secret', str(failure.exception))
            self.assertLessEqual(run.call_args.kwargs['timeout'], 5)

    def test_health_status_version_malformed_and_oversized(self):
        host = m.Host()
        spec = {'tailscale_ip': '100.64.0.10', 'health_version': '2.6.0'}
        for status, body, expected in [(200, b'{"status":"UP","version":"2.6.0"}', True),
                                       (302, b'{}', False), (200, b'not-json', False),
                                       (200, b'[]', False), (200, b'null', False),
                                       (200, b'{"status":"UP","version":"other"}', False),
                                       (200, b'x' * 65537, False)]:
            with self.subTest(status=status, body=body[:50]):
                with patch.object(m.http.client, 'HTTPConnection') as connection:
                    response = connection.return_value.getresponse.return_value
                    response.status = status
                    response.read.return_value = body
                    self.assertEqual(host.health(spec, host.clock() + 5), expected)
                    connection.return_value.request.assert_called_once_with('GET', '/_localstack/health')
                    connection.return_value.close.assert_called_once()

    def test_counter_and_handle_changes_do_not_weaken_rule_comparison(self):
        a = {'nftables': [{'metainfo': {'version': '1'}}, {'rule': {'handle': 1, 'counter': {'packets': 3}, 'drop': None}}]}
        b = {'nftables': [{'metainfo': {'version': '2'}}, {'rule': {'handle': 4, 'counter': {'packets': 5}, 'drop': None}}]}
        self.assertEqual(m.stable_rules(a), m.stable_rules(b))
        b['nftables'][1]['rule']['drop'] = 'changed'
        self.assertNotEqual(m.stable_rules(a), m.stable_rules(b))
        self.assertNotEqual(m.stable_rules({'quota': {'bytes': 100}}),
                            m.stable_rules({'quota': {'bytes': 200}}))

    def test_notification_uses_systemd_socket(self):
        with patch.dict(os.environ, NOTIFY_SOCKET='@isolated'), patch.object(m.socket, 'socket') as sock:
            m.Host().notify('READY=1')
            channel = sock.return_value.__enter__.return_value
            channel.connect.assert_called_once_with('\0isolated')
            channel.sendall.assert_called_once_with(b'READY=1')

    def test_guards_survive_optimized_python(self):
        # Only imports/checks a deliberately invalid local spec; no host command.
        source = "import runpy; m=runpy.run_path(%r); m['require'](False, 'guard active')" % str(ROOT / 'floci-persistent.py')
        result = subprocess.run(['/usr/bin/python3', '-B', '-O', '-c', source], capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b'guard active', result.stderr)

    def test_unit_has_matching_native_retry_and_readiness_limits(self):
        unit = (ROOT / 'floci-persistent.service').read_text()
        for setting in ('Type=notify', 'Restart=on-failure', 'RestartPreventExitStatus=78',
                        'RestartSec=15s', 'StartLimitIntervalSec=1800', 'StartLimitBurst=3',
                        'TimeoutStartSec=360s', 'TimeoutStopSec=110s'):
            self.assertIn(setting, unit)
        self.assertNotIn('PartOf=', unit)
        self.assertIn('Requires=docker.service tailscaled.service floci-observability-firewall.service', unit)


if __name__ == '__main__':
    unittest.main()
