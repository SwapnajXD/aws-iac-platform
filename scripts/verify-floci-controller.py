#!/usr/bin/env python3
"""Controller verification only. Read-only Floci APIs and explicitly authorized host SSH."""
import argparse
import base64
from datetime import datetime, timezone
import importlib.util
import inspect
import ipaddress
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
from urllib.parse import urlsplit

import floci_controller_probe as probe
from floci_image_evidence import verify_image


class Failure(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def require(condition, message, code=4):
    if not condition:
        raise Failure(code, message)


def validate_inputs(args):
    url = urlsplit(args.endpoint)
    require(url.scheme in ('http', 'https') and url.hostname and url.port == 4566
            and not url.username and not url.password and not url.query and not url.fragment
            and url.path in ('', '/') and 'amazonaws.com' not in url.hostname,
            'An explicit Floci endpoint on port 4566 is required', 2)
    require(args.authorize_read_only_ssh, 'Read-only controller SSH must be explicitly authorized', 2)
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.@-]{0,127}', args.ssh_host), 'Invalid SSH destination', 2)
    for name in (args.asg, args.alb, args.controller):
        require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}', name), 'Invalid resource name', 2)
    require(args.environment == 'dev' and re.fullmatch(r'[a-z]{2}(?:-[a-z0-9]+)+-\d+', args.region),
            'Only explicitly selected dev Floci is supported', 2)
    address = ipaddress.IPv4Address(args.alb_connect_ip)
    require(any(address in ipaddress.ip_network(cidr) for cidr in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16')),
            'ALB connection must use the private controller helper address', 2)
    spec = importlib.util.spec_from_file_location('catalog', Path(__file__).with_name('generate-floci-catalog.py'))
    catalog = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(catalog)
    release = json.loads(Path(args.release).read_text())
    normalized = catalog.validate_release({k: v for k, v in release.items() if k != 'ami_id'})
    require(release.get('ami_id') == catalog.ami_id(normalized), 'Release AMI/digest mismatch', 2)
    manifest = Path(args.image_manifest).read_bytes()
    require(len(manifest) <= 65536, 'Manifest exceeds limit', 2)
    require('sha256:' + __import__('hashlib').sha256(manifest).hexdigest() == release['image_digest'].split('@')[1],
            'Manifest digest mismatch', 2)
    return release, manifest


def command(argv, env=None, input_data=None):
    try:
        result = subprocess.run(argv, env=env, input=input_data, capture_output=True, timeout=45)
    except (OSError, subprocess.TimeoutExpired):
        raise Failure(3, 'Read-only transport/API command failed') from None
    require(len(result.stdout) <= 1048576, 'Read-only response exceeds bound', 5)
    # Raw stderr can contain identities, environment or log text; never persist it.
    return result


def aws(args, service, *operation):
    environment = {'HOME': os.environ.get('HOME', '/tmp'), 'PATH': os.environ['PATH'],
                   'AWS_ACCESS_KEY_ID': 'test', 'AWS_SECRET_ACCESS_KEY': 'test', 'AWS_SESSION_TOKEN': 'test',
                   'AWS_CONFIG_FILE': '/dev/null', 'AWS_SHARED_CREDENTIALS_FILE': '/dev/null',
                   'AWS_EC2_METADATA_DISABLED': 'true', 'AWS_PAGER': ''}
    result = command(['aws', '--endpoint-url', args.endpoint, '--region', args.region,
                      service, *operation, '--output', 'json'], environment)
    require(result.returncode == 0, 'Floci read API failed: ' + operation[0], 3)
    return json.loads(result.stdout)


def verify_discovery(group, instances, template, lb, targets, release):
    require(0 < group['DesiredCapacity'] <= 4 and len(group['Instances']) == group['DesiredCapacity'], 'ASG capacity is not stable')
    require(not group.get('SuspendedProcesses'), 'ASG maintenance processes remain suspended')
    version = group['LaunchTemplate']['Version']
    require(version.isdigit(), 'ASG must reference a numeric template version')
    require(template['ImageId'] == release['ami_id'] and not template.get('IamInstanceProfile'), 'Template AMI/profile mismatch')
    require(template['MetadataOptions']['HttpTokens'] == 'required' and template['MetadataOptions']['HttpPutResponseHopLimit'] == 1,
            'Template IMDS controls mismatch')
    expected = {x['InstanceId'] for x in group['Instances']}
    require(len(expected) == len(instances) and {x['InstanceId'] for x in instances} == expected, 'EC2 membership mismatch')
    for member in group['Instances']:
        require(member['LifecycleState'] == 'InService' and member['HealthStatus'] == 'Healthy', 'ASG member is not healthy')
        require(member['LaunchTemplate'] == group['LaunchTemplate'], 'Member launch-template reference mismatch')
    for instance in instances:
        require(instance['State']['Name'] == 'running' and instance['ImageId'] == release['ami_id'], 'Instance state/AMI mismatch')
        require(not instance.get('IamInstanceProfile') and not instance.get('PublicIpAddress') and not instance.get('KeyName'),
                'Guest profile/public-IP/SSH-key isolation mismatch')
        require(instance['VpcId'] == lb['VpcId'] and instance['SubnetId'] in group['VPCZoneIdentifier'].split(','), 'Instance placement mismatch')
    require(lb['State']['Code'] == 'active', 'ALB is not active')
    require(len(targets) == len(expected) and {x['Target']['Id'] for x in targets} == expected,
            'Missing or unexpected target registration')
    require(all(x['Target']['Port'] == 8080 and x['TargetHealth']['State'] == 'healthy' for x in targets), 'Target is not healthy on 8080')


def verify_application(responses, release, instances, region):
    require(set(responses) == set(probe.PATHS) and all(x['status'] == 200 for x in responses.values()), 'ALB endpoint failure')
    version = responses['/version']['json']
    for key, expected in {'version': release['version'], 'gitSha': release['source_commit'], 'buildTime': release['build_time'],
                          'imageDigest': release['image_digest'].split('@')[1], 'environment': 'dev'}.items():
        require(version.get(key) == expected, 'ALB release mismatch: ' + key)
    runtime = responses['/api/runtime']['json']
    by_id = {x['InstanceId']: x for x in instances}
    require(runtime.get('instanceId') in by_id and runtime.get('respondingInstance') == runtime['instanceId'], 'ALB instance identity mismatch')
    require(runtime.get('region') == region and runtime.get('availabilityZone') == by_id[runtime['instanceId']]['Placement']['AvailabilityZone']
            and runtime.get('environment') == 'dev', 'ALB placement/environment mismatch')


def guest_reader():
    helpers = inspect.getsource(probe.sanitized_logs) + '\n' + inspect.getsource(probe.log_tail)
    return ('import os,json,stat,math,re\nfrom pathlib import Path\n'
            + 'PATHS=' + repr(probe.PATHS) + '\nEVENTS=' + repr(probe.EVENTS) + '\n' + helpers + '''
with open('/tmp/deploylab/process.json') as stream:
    raw = stream.read(8193)
assert len(raw) <= 8192
state = json.loads(raw)
assert type(state['pid']) is int and state['pid'] > 1
proc = Path('/proc') / str(state['pid'])
status = {x.split(':',1)[0]:x.split(':',1)[1].strip() for x in (proc/'status').read_text().splitlines() if ':' in x}
env = dict(x.split('=',1) for x in (proc/'environ').read_text().split(chr(0)) if '=' in x)
assert {int(x) for x in status['Uid'].split()} == {10001} and {int(x) for x in status['Gid'].split()} == {10001}
keys = sorted(x for x in env if x.startswith('AWS_'))
print(json.dumps({'uid':10001,'gid':10001,'capabilities_zero':int(status['CapEff'],16)==int(status['CapPrm'],16)==0,
 'aws_keys':['AWS_REGION'] if keys==['AWS_REGION'] else ['unexpected_variables_omitted'],
 'experiments_disabled':env.get('ENABLE_EXPERIMENTS')=='false' and 'EXPERIMENT_TOKEN' not in env,
 'logs':log_tail('/tmp/deploylab/application.log')}))
''')


def run(args, report):
    report['phase'] = 'inputs'
    release, manifest = validate_inputs(args)
    report['phase'] = 'discovery'
    group = aws(args, 'autoscaling', 'describe-auto-scaling-groups', '--auto-scaling-group-names', args.asg)['AutoScalingGroups']
    require(len(group) == 1, 'Expected one ASG')
    group = group[0]
    ids = [x['InstanceId'] for x in group['Instances']]
    require(0 < len(ids) <= 4 and all(re.fullmatch(r'i-[0-9a-f]{8,17}', x) for x in ids), 'Missing/invalid/beyond-limit ASG membership')
    instances = [x for r in aws(args, 'ec2', 'describe-instances', '--instance-ids', *ids)['Reservations'] for x in r['Instances']]
    template = aws(args, 'ec2', 'describe-launch-template-versions', '--launch-template-id', group['LaunchTemplate']['LaunchTemplateId'],
                   '--versions', group['LaunchTemplate']['Version'])['LaunchTemplateVersions'][0]['LaunchTemplateData']
    lb = aws(args, 'elbv2', 'describe-load-balancers', '--names', args.alb)['LoadBalancers'][0]
    require(len(group['TargetGroupARNs']) == 1, 'Expected one ASG target group')
    tg = group['TargetGroupARNs'][0]
    targets = aws(args, 'elbv2', 'describe-target-health', '--target-group-arn', tg)['TargetHealthDescriptions']
    listeners = aws(args, 'elbv2', 'describe-listeners', '--load-balancer-arn', lb['LoadBalancerArn'])['Listeners']
    http = [x for x in listeners if x['Protocol'] == 'HTTP']
    require(len(http) == 1, 'Expected one HTTP ALB listener')
    active = set()
    for action in http[0]['DefaultActions']:
        if action['Type'] == 'forward':
            if action.get('TargetGroupArn'):
                active.add(action['TargetGroupArn'])
            active.update(x['TargetGroupArn'] for x in action.get('ForwardConfig', {}).get('TargetGroups', []) if x.get('Weight', 1) > 0)
    require(active == {tg}, 'ALB forward action does not select the ASG target group')
    activities = aws(args, 'autoscaling', 'describe-scaling-activities', '--auto-scaling-group-name', args.asg, '--max-records', '5')
    refreshes = aws(args, 'autoscaling', 'describe-instance-refreshes', '--auto-scaling-group-name', args.asg)
    # Diagnostic text fields are deliberately omitted; only bounded known status values.
    report['diagnostics'] = {'activities': [{'status': x.get('StatusCode') if x.get('StatusCode') in ('Successful', 'Failed', 'InProgress') else 'other'}
                                           for x in activities.get('Activities', [])[:5]],
                             'refreshes': [{'status': x.get('Status') if x.get('Status') in ('Successful', 'Failed', 'InProgress', 'Cancelled') else 'other'}
                                           for x in refreshes.get('InstanceRefreshes', [])[:5]]}
    payload = {'controller': args.controller, 'connect_ip': args.alb_connect_ip, 'port': http[0]['Port'], 'dns': lb['DNSName'],
               'instance_ids': ids, 'region': args.region, 'release': release, 'log_reader': guest_reader()}
    encoded = base64.b64encode(json.dumps(payload).encode()).decode()
    ssh = ['ssh', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=8']
    if args.ssh_config:
        ssh.extend(['-F', str(Path(args.ssh_config).expanduser().resolve())])
    report['phase'] = 'authorized_read_only_probe'
    result = command(ssh + ['--', args.ssh_host, 'python3', '-', shlex.quote(encoded)],
                     input_data=Path(probe.__file__).read_bytes())
    if result.returncode in (4, 5):
        raise Failure(result.returncode, 'Read-only guest isolation/runtime/log probe failed')
    require(result.returncode == 0, 'Authorized SSH transport failed', 3)
    remote = json.loads(result.stdout)
    require(not remote.get('error'), 'Incomplete read-only probe', 5)
    require({x['instance_id'] for x in remote['instances']} == set(ids), 'Probe membership mismatch')
    report['diagnostics']['application_logs'] = [
        {'instance_id': x['instance_id'], 'events': x['process']['logs']} for x in remote['instances']]
    report['phase'] = 'membership_and_targets'
    verify_discovery(group, instances, template, lb, targets, release)
    report['phase'] = 'immutable_image'
    try:
        for instance in remote['instances']:
            verify_image(release, [instance['image']], manifest)
    except ValueError:
        raise Failure(4, 'Running image does not match immutable publisher contract') from None
    report['phase'] = 'actual_alb_release_and_identity'
    verify_application(remote['responses'], release, instances, args.region)
    report.update(phase='complete', instance_ids=ids, launch_template_version=group['LaunchTemplate']['Version'],
                  release={k: release[k] for k in ('ami_id', 'source_commit', 'version', 'image_digest', 'build_time')},
                  http_statuses={k: v['status'] for k, v in remote['responses'].items()},
                  checks={'asg_membership_ami_and_health': True, 'immutable_image': True,
                          'healthy_target_registration': True, 'all_five_actual_alb_endpoints': True,
                          'release_and_runtime_identity': True, 'nonroot_and_credential_isolation': True,
                          'sg_enforcement_and_loopback_helpers': True, 'bounded_sanitized_logs': True})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('endpoint', 'region', 'asg', 'alb', 'controller', 'alb-connect-ip', 'ssh-host', 'release', 'image-manifest', 'output-dir'):
        parser.add_argument('--' + name, required=True)
    parser.add_argument('--environment', default='dev')
    parser.add_argument('--ssh-config', default='')
    parser.add_argument('--authorize-read-only-ssh', action='store_true')
    args = parser.parse_args()
    report = {'schema_version': 1, 'status': 'FAIL', 'exit_code': 2,
              'checked_at_utc': datetime.now(timezone.utc).isoformat()}
    created = False
    try:
        output = Path(args.output_dir)
        require(not output.exists() and not output.is_symlink(), 'Output directory must be new', 2)
        output.mkdir(parents=True, mode=0o700)
        created = True
        os.umask(0o077)
        run(args, report)
        report.update(status='PASS', exit_code=0)
    except Failure as error:
        report.update(exit_code=error.code, error=str(error))
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        report.update(exit_code=2, error='Invalid input or incomplete verification response')
    if created:
        (output/'acceptance.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'status': report['status'], 'exit_code': report['exit_code']}))
    return report['exit_code']


if __name__ == '__main__':
    sys.exit(main())
