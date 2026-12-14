"""Execute release/identity assertions offline; no inventory discovery, URI or Docker calls."""
import copy
import itertools
import os
from pathlib import Path
import subprocess
import tempfile

import yaml

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / 'roles/application/tasks'
COMMIT = 'a' * 40
DIGEST = 'sha256:' + 'b' * 64
HOSTS = itertools.count()
BASE = {
    'release_source_commit': COMMIT,
    'app_image': f'123456789012.dkr.ecr.ap-south-1.amazonaws.com/demo@{DIGEST}',
    'deployment_environment': 'dev', 'aws_region': 'ap-south-1',
    'app_environment': {
        'APP_VERSION': f'v0.0.0-sha.{COMMIT}', 'GIT_SHA': COMMIT,
        'IMAGE_DIGEST': DIGEST, 'APP_ENV': 'dev', 'AWS_REGION': 'ap-south-1',
        'PORT': '80', 'ENABLE_EXPERIMENTS': 'false',
    },
}


def expectation(name, tasks, variables, success):
    return {'name': name, 'hosts': f'fixture_{next(HOSTS)}', 'gather_facts': False, 'vars': variables,
            'tasks': [
                {'ansible.builtin.set_fact': {'contract_accepted': False}},
                {'block': tasks + [{'ansible.builtin.set_fact': {'contract_accepted': True}}],
                 'rescue': [{'ansible.builtin.debug': {'msg': 'Rejected fixture as expected'}}]},
                {'ansible.builtin.assert': {'that': [f'contract_accepted == {success}']}},
            ]}


def main():
    release = yaml.safe_load((TASKS / 'validate_release.yml').read_text())
    plays = [expectation('Valid immutable release', release, BASE, True)]
    cases = [
        ('missing environment', lambda v: v.pop('app_environment')),
        ('missing commit', lambda v: v.pop('release_source_commit')),
        ('malformed commit', lambda v: v.update(release_source_commit='bad')),
        ('tagged image', lambda v: v.update(app_image=v['app_image'].split('@')[0] + ':stable')),
        ('malformed digest', lambda v: v.update(app_image=v['app_image'][:-1])),
        ('missing version', lambda v: v['app_environment'].pop('APP_VERSION')),
        ('wrong version', lambda v: v['app_environment'].update(APP_VERSION='v1')),
        ('wrong source', lambda v: v['app_environment'].update(GIT_SHA='c' * 40)),
        ('wrong digest', lambda v: v['app_environment'].update(IMAGE_DIGEST='sha256:' + 'c' * 64)),
        ('wrong region', lambda v: v['app_environment'].update(AWS_REGION='us-east-1')),
        ('wrong registry region', lambda v: v.update(app_image=v['app_image'].replace('ap-south-1', 'us-east-1'))),
        ('wrong environment', lambda v: v['app_environment'].update(APP_ENV='prod')),
        ('static instance ID', lambda v: v['app_environment'].update(EC2_INSTANCE_ID='i-' + 'a' * 17)),
    ]
    for name, mutate in cases:
        values = copy.deepcopy(BASE)
        mutate(values)
        plays.append(expectation(name, release, values, False))

    metadata = yaml.safe_load((TASKS / 'discover_metadata.yml').read_text())
    # Run actual sanitization/fact tasks with mocked URI results; omit both HTTP requests.
    sanitize = [task for task in metadata if 'ansible.builtin.uri' not in task]
    identity = {'instanceId': 'i-' + 'a' * 17, 'region': 'ap-south-1', 'availabilityZone': 'ap-south-1a'}
    for name, document, expected, floci in [
        ('valid host identity', identity, {'EC2_INSTANCE_ID': identity['instanceId'], 'AWS_REGION': 'ap-south-1', 'AVAILABILITY_ZONE': 'ap-south-1a'}, False),
        ('unavailable metadata', {}, {}, False),
        ('wrong metadata types', {'instanceId': None, 'region': [], 'availabilityZone': 1}, {}, False),
        ('malformed metadata', {'instanceId': 'invalid', 'region': 'invalid', 'availabilityZone': 'invalid'}, {}, False),
        ('inconsistent AZ', dict(identity, availabilityZone='us-east-1a'), {'EC2_INSTANCE_ID': identity['instanceId'], 'AWS_REGION': 'ap-south-1'}, False),
        ('Floci clears stale identity', identity, {}, True),
    ]:
        values = dict(BASE, floci_mode=floci, application_imds_identity={'json': document},
                      application_discovered_environment={'EC2_INSTANCE_ID': 'stale'}, expected=expected)
        tasks = sanitize + [{'ansible.builtin.assert': {'that': ['application_discovered_environment == expected']}}]
        plays.append(expectation(name, tasks, values, True))
    values = dict(BASE, floci_mode=False, application_imds_identity={'json': dict(identity, region='us-east-1')})
    plays.append(expectation('host region mismatch', sanitize, values, False))

    main_tasks = yaml.safe_load((TASKS / 'main.yml').read_text())
    guard = [t for t in main_tasks if t['name'] == 'Prevent secrets from overriding trusted runtime fields']
    for secrets, success in [({'EXPERIMENT_TOKEN': 'example'}, True), ({'GIT_SHA': 'override'}, False),
                             ({'EC2_INSTANCE_ID': 'override'}, False), ({'AWS_SESSION_TOKEN': 'override'}, False)]:
        plays.append(expectation('secret field boundary', guard, dict(BASE, application_secret_environment=secrets), success))

    verify = yaml.safe_load((ROOT / 'playbooks/verify.yml').read_text())[0]['tasks']
    checks = [t for t in verify if 'ansible.builtin.assert' in t]
    for placement in ({}, {'AWS_REGION': 'ap-south-1', 'AVAILABILITY_ZONE': 'ap-south-1a', 'EC2_INSTANCE_ID': identity['instanceId']}):
        values = dict(BASE, application_discovered_environment=placement,
                      application_version={'json': {'version': BASE['app_environment']['APP_VERSION'], 'gitSha': COMMIT, 'imageDigest': DIGEST, 'environment': 'dev'}},
                      application_runtime={'json': {'region': 'ap-south-1', 'availabilityZone': placement.get('AVAILABILITY_ZONE'), 'instanceId': placement.get('EC2_INSTANCE_ID')}})
        plays.append(expectation('matching runtime identity', checks, values, True))
        wrong = copy.deepcopy(values)
        wrong['application_runtime']['json']['instanceId'] = 'i-' + 'c' * 17
        plays.append(expectation('mismatched runtime identity', checks, wrong, False))

    with tempfile.TemporaryDirectory(prefix='deploylab-contract-') as directory:
        playbook = Path(directory) / 'fixtures.yml'
        playbook.write_text(yaml.safe_dump(plays, sort_keys=False))
        env = dict(os.environ, ANSIBLE_LOCAL_TEMP=directory, ANSIBLE_REMOTE_TEMP=directory,
                   ANSIBLE_CONFIG=str(ROOT / 'ansible.cfg'), ANSIBLE_NOCOLOR='1')
        result = subprocess.run(['ansible-playbook', '-i', ','.join(p['hosts'] for p in plays) + ',', '-c', 'local', str(playbook)],
                                env=env, text=True, capture_output=True)
        if result.returncode:
            print(result.stdout[-14000:])
            print(result.stderr)
            raise SystemExit(result.returncode)
    print(f'{len(plays)} offline release/metadata/secret/runtime scenarios passed')


if __name__ == '__main__':
    main()
