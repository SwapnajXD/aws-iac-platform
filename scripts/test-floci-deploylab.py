#!/usr/bin/env python3
"""New offline catalog and startup tests. Synthetic fixtures are not publication evidence."""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('catalog', ROOT / 'scripts/generate-floci-catalog.py')
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)


def fixtures():
    release = {'image_digest': 'ghcr.io/swapnajxd/deploylab@sha256:' + 'b' * 64,
               'source_commit': 'a' * 40, 'version': 'v0.0.0-sha.' + 'a' * 40,
               'build_time': '2026-12-15T00:00:00Z', 'architecture': 'amd64', 'image_id': 'sha256:' + 'c' * 64}
    labels = {'org.opencontainers.image.' + key: release[field] for key, field in [('version', 'version'), ('revision', 'source_commit'), ('created', 'build_time')]}
    image = [{'Id': release['image_id'], 'Architecture': 'amd64', 'Os': 'linux',
              'RepoDigests': [release['image_digest']], 'Config': {
                  'User': '10001:10001', 'WorkingDir': '/app', 'Cmd': ['python', '-m', 'deploylab'],
                  'Entrypoint': None, 'Labels': labels,
                  'Env': [key + '=' + release[field] for key, field in [('APP_VERSION', 'version'), ('GIT_SHA', 'source_commit'), ('BUILD_TIME', 'build_time')]]}}]
    run = {'id': 1, 'status': 'completed', 'conclusion': 'success', 'event': 'push', 'head_branch': 'main',
           'head_sha': release['source_commit'], 'repository': {'full_name': 'SwapnajXD/DeployLab'}, 'path': '.github/workflows/ci.yml'}
    return release, image, run


class CatalogTests(unittest.TestCase):
    def test_exact_bundle_and_determinism(self):
        release, _, _ = fixtures()
        self.assertEqual(hashlib.sha256(generator.BUNDLED.read_bytes()).hexdigest(), generator.BUNDLED_SHA256)
        first = generator.catalog(release)
        self.assertEqual(first, generator.catalog(release))
        import yaml
        bundled = yaml.safe_load(generator.BUNDLED.read_text())
        self.assertEqual(first['images'][:-1], bundled['images'])
        self.assertEqual(first['defaultDockerImage'], bundled['defaultDockerImage'])
        self.assertEqual(first, generator.catalog(release, first))

    def test_retains_releases_for_rollback(self):
        release, _, _ = fixtures()
        previous = generator.catalog(release)
        newer = dict(release, image_digest=release['image_digest'].replace('b' * 64, 'd' * 64))
        current = generator.catalog(newer, previous)
        self.assertEqual(current['images'][:-1], previous['images'])
        self.assertEqual(current, generator.catalog(release, current))
        self.assertNotEqual(generator.ami_id(release), generator.ami_id(newer))

    def test_rejects_catalog_tampering_and_collisions(self):
        release, _, _ = fixtures()
        previous = generator.catalog(release)
        for change in ('base', 'default', 'mapping', 'duplicate', 'alias', 'provenance'):
            value = copy.deepcopy(previous)
            if change == 'base': value['images'][0]['name'] = 'changed'
            if change == 'default': value['defaultDockerImage'] = 'changed'
            if change == 'mapping': value['images'][-1]['dockerImage'] = 'changed'
            if change == 'duplicate': value['images'].append(copy.deepcopy(value['images'][-1]))
            if change == 'alias': value['images'][-1]['aliases'] = ['ami-amazonlinux2023']
            if change == 'provenance': value['images'][-1]['provenance'] = '{}'
            with self.subTest(change=change), self.assertRaises((ValueError, KeyError)):
                generator.catalog(release, value)
        with self.assertRaises(ValueError):
            generator.catalog(dict(release, build_time='2026-12-16T00:00:00Z'), previous)

    def test_evidence_and_metadata_fail_closed(self):
        release, image, run = fixtures()
        self.assertEqual(generator.verify_evidence(release, image, run), release)
        for change in ('tag', 'commit', 'version', 'time', 'arch', 'user', 'labels', 'env', 'entrypoint', 'digest', 'ci', 'branch', 'repo', 'workflow', 'image_id'):
            r, i, c = copy.deepcopy((release, image, run))
            if change == 'tag': r['image_digest'] = 'ghcr.io/swapnajxd/deploylab:latest'
            if change == 'commit': r['source_commit'] = 'bad'
            if change == 'version': r['version'] = 'v1'
            if change == 'time': r['build_time'] = '2026-12-15T00:00:00'
            if change == 'arch': i[0]['Architecture'] = 'arm64'
            if change == 'user': i[0]['Config']['User'] = '0'
            if change == 'labels': i[0]['Config']['Labels'] = {}
            if change == 'env': i[0]['Config']['Env'] = []
            if change == 'entrypoint': i[0]['Config']['Entrypoint'] = ['/bin/sh']
            if change == 'digest': i[0]['RepoDigests'] = []
            if change == 'ci': c['conclusion'] = 'failure'
            if change == 'branch': c['head_branch'] = 'untrusted'
            if change == 'repo': c['repository']['full_name'] = 'someone/else'
            if change == 'workflow': c['path'] = '.github/workflows/other.yml'
            if change == 'image_id': i[0]['Id'] = 'sha256:' + 'd' * 64
            with self.subTest(change=change), self.assertRaises(ValueError):
                generator.verify_evidence(r, i, c)

    def test_manifest_based_docker_id_requires_matching_raw_evidence(self):
        release, image, run = fixtures()
        self.assertEqual(generator.verify_evidence(release, image, run), release)
        manifest = json.dumps({'schemaVersion': 2, 'mediaType': 'application/vnd.docker.distribution.manifest.v2+json',
                               'config': {'digest': release['image_id']}, 'layers': []}, separators=(',', ':')).encode()
        digest = 'sha256:' + hashlib.sha256(manifest).hexdigest()
        release['image_digest'] = 'ghcr.io/swapnajxd/deploylab@' + digest
        image[0].update(Id=digest, Descriptor={'digest': digest}, RepoDigests=[release['image_digest']])
        self.assertEqual(generator.verify_evidence(release, image, run, manifest), release)
        for evidence in (None, manifest + b'\n', manifest.replace(b'"config"', b'"wrong"')):
            with self.subTest(evidence=evidence), self.assertRaises(ValueError):
                generator.verify_evidence(release, image, run, evidence)
        image[0]['Descriptor']['digest'] = 'sha256:' + 'd' * 64
        with self.assertRaises(ValueError):
            generator.verify_evidence(release, image, run, manifest)

    def test_cli_bundle_repeatability_and_no_overwrite(self):
        release, image, run = fixtures()
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            for name, value in [('release', release), ('inspect', image), ('run', run)]:
                (directory / name).write_text(json.dumps(value))
            command = ['python3', str(ROOT / 'scripts/generate-floci-catalog.py'), '--initial-catalog', '--release', str(directory / 'release'),
                       '--image-inspect', str(directory / 'inspect'), '--ci-run', str(directory / 'run')]
            omitted = [part for part in command if part != '--initial-catalog']
            self.assertNotEqual(subprocess.run(omitted + ['--output-dir', str(directory / 'omitted')], capture_output=True).returncode, 0)
            self.assertFalse((directory / 'omitted').exists())
            for name in ('one', 'two'):
                subprocess.run(command + ['--output-dir', str(directory / name)], check=True, capture_output=True)
            for path in (directory / 'one').iterdir():
                self.assertEqual(path.read_bytes(), (directory / 'two' / path.name).read_bytes())
            self.assertNotEqual(subprocess.run(command + ['--output-dir', str(directory / 'one')], capture_output=True).returncode, 0)
            compile((directory / 'one/user-data.py').read_text(), 'rendered', 'exec')


class DevInputTests(unittest.TestCase):
    def test_dev_guards_without_provider_or_backend(self):
        release = fixtures()[0]
        selected = dict(release, ami_id=generator.ami_id(release))
        defaults = {'target': 'floci', 'floci_mode': True, 'ttl': '2026-12-31',
                    'floci_unprivileged_guests_confirmed': True, 'floci_deploylab': selected,
                    'floci_alb_source_cidr': '172.28.15.2/32'}
        cases = [
            ('valid_dev', {}, False),
            ('unconfirmed', {'floci_unprivileged_guests_confirmed': False}, True),
            ('wrong_port', {'app_port': 80}, True),
            ('wrong_readiness', {'health_check_path': '/unavailable'}, True),
            ('monitoring', {'enable_host_metrics': True}, True),
            ('wrong_ami', {'ami_id': 'ami-0abcdef1234567893'}, True),
            ('wrong_version', {'floci_deploylab': dict(selected, version='wrong')}, True),
            ('wrong_mapping', {'floci_deploylab': dict(selected, ami_id='ami-00000000000000000')}, True),
            ('wrong_arch', {'floci_deploylab': dict(selected, architecture='arm64')}, True),
            ('aws_rejected', {'target': 'aws', 'floci_mode': False, 'floci_alb_source_cidr': '',
                              'app_image': '123456789012.dkr.ecr.ap-south-1.amazonaws.com/demo@sha256:' + 'b' * 64,
                              'ecr_registry': '123456789012.dkr.ecr.ap-south-1.amazonaws.com',
                              'ecr_repository_arn': 'arn:aws:ecr:ap-south-1:123456789012:repository/demo',
                              'release_source_commit': 'a' * 40, 'ansible_artifact_bucket': 'example-artifacts',
                              'ansible_artifact_key': 'releases/ansible/v1/ansible.tar.gz',
                              'ansible_artifact_sha256': 'c' * 64}, True),
            ('fallback_preserved', {'floci_deploylab': None, 'floci_alb_source_cidr': ''}, False),
        ]
        text = 'variables {\n' + ''.join(key + ' = ' + json.dumps(value) + '\n' for key, value in defaults.items()) + '}\n'
        for name, overrides, invalid in cases:
            text += 'run "' + name + '" {\n command = plan\n'
            if overrides:
                text += ' variables {\n' + ''.join(key + ' = ' + json.dumps(value) + '\n' for key, value in overrides.items()) + '}\n'
            if invalid:
                text += 'expect_failures = [var.floci_deploylab]\n'
            text += '}\n'
        with tempfile.TemporaryDirectory(prefix='floci-dev-inputs-') as directory:
            directory = Path(directory)
            (directory / 'variables.tf').write_text((ROOT / 'environments/dev/variables.tf').read_text())
            (directory / 'tests').mkdir()
            (directory / 'tests/dev.tftest.hcl').write_text(text)
            result = subprocess.run(['terraform', '-chdir=' + str(directory), 'test', '-no-color'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_proxy_source_is_deploylab_only_and_one_private_host(self):
        release = fixtures()[0]
        defaults = {'target': 'floci', 'floci_mode': True, 'ttl': '2026-12-31',
                    'floci_unprivileged_guests_confirmed': True,
                    'floci_deploylab': dict(release, ami_id=generator.ami_id(release)),
                    'floci_alb_source_cidr': '172.28.15.2/32'}
        aws = {'target': 'aws', 'floci_mode': False, 'floci_deploylab': None,
               'floci_alb_source_cidr': '',
               'app_image': '123456789012.dkr.ecr.ap-south-1.amazonaws.com/demo@sha256:' + 'b' * 64,
               'ecr_registry': '123456789012.dkr.ecr.ap-south-1.amazonaws.com',
               'ecr_repository_arn': 'arn:aws:ecr:ap-south-1:123456789012:repository/demo',
               'release_source_commit': 'a' * 40, 'ansible_artifact_bucket': 'example-artifacts',
               'ansible_artifact_key': 'releases/ansible/v1/ansible.tar.gz', 'ansible_artifact_sha256': 'c' * 64}
        cases = [
            ('floci_enabled', {}, False),
            ('missing_host', {'floci_alb_source_cidr': ''}, True),
            ('subnet', {'floci_alb_source_cidr': '172.28.15.0/24'}, True),
            ('public_host', {'floci_alb_source_cidr': '8.8.8.8/32'}, True),
            ('ipv6', {'floci_alb_source_cidr': 'fd00::2/128'}, True),
            ('nginx_unchanged', {'floci_deploylab': None, 'floci_alb_source_cidr': ''}, False),
            ('nginx_rejects_proxy', {'floci_deploylab': None}, True),
            ('aws_unchanged', aws, False),
            ('aws_rejects_proxy', dict(aws, floci_alb_source_cidr='172.28.15.2/32'), True),
        ]
        text = 'variables {\n' + ''.join(key + ' = ' + json.dumps(value) + '\n' for key, value in defaults.items()) + '}\n'
        for name, overrides, invalid in cases:
            text += 'run "' + name + '" {\n command = plan\n'
            if overrides:
                text += ' variables {\n' + ''.join(key + ' = ' + json.dumps(value) + '\n' for key, value in overrides.items()) + '}\n'
            if invalid:
                text += 'expect_failures = [var.floci_alb_source_cidr]\n'
            text += '}\n'
        with tempfile.TemporaryDirectory(prefix='floci-proxy-inputs-') as directory:
            directory = Path(directory)
            (directory / 'variables.tf').write_text((ROOT / 'environments/dev/variables.tf').read_text())
            (directory / 'tests').mkdir()
            (directory / 'tests/proxy.tftest.hcl').write_text(text)
            result = subprocess.run(['terraform', '-chdir=' + str(directory), 'test', '-no-color'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class StartupTests(unittest.TestCase):
    def setUp(self):
        self.release = dict(fixtures()[0], region='ap-south-1')
        self.namespace = {'__name__': 'offline_fixture'}
        exec(compile(generator.render_startup(fixtures()[0], 'ap-south-1'), 'adapter', 'exec'), self.namespace)
        self.environment = {'APP_VERSION': self.release['version'], 'GIT_SHA': self.release['source_commit'],
                            'BUILD_TIME': self.release['build_time'], 'AWS_ACCESS_KEY_ID': 'test',
                            'AWS_SECRET_ACCESS_KEY': 'test', 'AWS_ENDPOINT_URL': 'http://emulator',
                            'EXPERIMENT_TOKEN': 'untrusted', 'ENABLE_EXPERIMENTS': 'true',
                            'HTTP_PROXY': 'http://untrusted', 'PYTHONPATH': '/untrusted',
                            'AWS_EC2_INSTANCE_ID': 'i-' + 'a' * 17}

    def env(self):
        with patch('os.getuid', return_value=10001), patch('os.getgid', return_value=10001), patch.object(Path, 'read_text', return_value='CapEff:\t0000000000000000\n'):
            return self.namespace['child_environment'](self.release)

    def test_sanitizes_credentials_preserves_baked_metadata(self):
        with patch.dict(os.environ, self.environment, clear=True):
            result = self.env()
        self.assertEqual(result['PORT'], '8080')
        self.assertEqual(result['ENABLE_EXPERIMENTS'], 'false')
        self.assertEqual(result['EC2_INSTANCE_ID'], self.environment['AWS_EC2_INSTANCE_ID'])
        for key in ('AWS_ACCESS_KEY_ID', 'AWS_SECRET_ACCESS_KEY', 'AWS_ENDPOINT_URL', 'EXPERIMENT_TOKEN', 'HTTP_PROXY', 'PYTHONPATH', 'AVAILABILITY_ZONE'):
            self.assertNotIn(key, result)
        for key in ('APP_VERSION', 'GIT_SHA', 'BUILD_TIME'):
            self.assertEqual(result[key], self.environment[key])

    def test_rejects_wrong_baked_release_and_identity(self):
        for key in ('APP_VERSION', 'GIT_SHA', 'BUILD_TIME', 'AWS_EC2_INSTANCE_ID'):
            with patch.dict(os.environ, dict(self.environment, **{key: 'bad'}), clear=True), self.assertRaises(ValueError):
                self.env()
        with patch.dict(os.environ, {k: v for k, v in self.environment.items() if k != 'AWS_EC2_INSTANCE_ID'}, clear=True):
            self.assertNotIn('EC2_INSTANCE_ID', self.env())

    def test_rejects_root_or_effective_capabilities(self):
        with patch('os.getuid', return_value=0), self.assertRaises(ValueError):
            self.namespace['child_environment'](self.release)
        with patch('os.getuid', return_value=10001), patch('os.getgid', return_value=10001), patch.object(Path, 'read_text', return_value='CapEff:\t0000000000000001\n'), self.assertRaises(ValueError):
            self.namespace['child_environment'](self.release)

    def test_detaches_nonroot_python_and_records_release(self):
        with tempfile.TemporaryDirectory() as directory:
            process = Mock(pid=9999)
            process.poll.return_value = None
            with patch.dict(self.namespace, {'child_environment': Mock(return_value={'PORT': '8080'}), 'probe': Mock()}), patch('subprocess.Popen', return_value=process) as popen:
                self.namespace['start'](self.release, Path(directory))
            kwargs = popen.call_args.kwargs
            self.assertTrue(kwargs['start_new_session'])
            self.assertTrue(kwargs['close_fds'])
            self.assertEqual(kwargs['cwd'], '/app')
            self.assertEqual(popen.call_args.args[0][1:], ['-m', 'deploylab'])
            self.assertEqual(json.loads((Path(directory) / 'process.json').read_text())['release'], self.release)

    def test_failed_startup_terminates_only_the_new_process(self):
        with tempfile.TemporaryDirectory() as directory:
            process = Mock(pid=9999)
            process.poll.return_value = None
            with patch.dict(self.namespace, {'child_environment': Mock(return_value={}), 'probe': Mock(side_effect=ValueError('bad release'))}), patch('subprocess.Popen', return_value=process), patch('time.monotonic', side_effect=[0, 1, 100]), patch('time.sleep'), patch('os.killpg') as kill:
                with self.assertRaises(ValueError):
                    self.namespace['start'](self.release, Path(directory))
            kill.assert_called_once_with(9999, self.namespace['signal'].SIGTERM)
            self.assertFalse((Path(directory) / 'process.json').exists())

    def test_bad_runtime_release_is_rejected(self):
        opener = Mock()
        response = Mock(status=200)
        response.read.return_value = b'{"version":"wrong"}'
        opener.open.return_value.__enter__ = Mock(return_value=response)
        opener.open.return_value.__exit__ = Mock(return_value=False)
        with patch('urllib.request.build_opener', return_value=opener), self.assertRaises(ValueError):
            self.namespace['probe'](self.release)


if __name__ == '__main__':
    unittest.main()
