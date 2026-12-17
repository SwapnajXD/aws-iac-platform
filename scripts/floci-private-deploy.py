#!/usr/bin/env python3
"""Trusted private controller only: saved-plan deployment, never invoked by PR CI."""
import argparse
import base64
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import types

from floci_controller_events import record as observer_event

ROOT = Path(__file__).resolve().parents[1]
SUSPENSIONS = sorted('Launch Terminate AddToLoadBalancer AlarmNotification AZRebalance HealthCheck InstanceRefresh ReplaceUnhealthy ScheduledActions'.split())
CI_REPOSITORY = 'SwapnajXD/aws-iac-platform'
CI_WORKFLOW = '.github/workflows/pull-request.yml'
ALLOWED = {'module.compute.aws_launch_template.this', 'module.compute.aws_autoscaling_group.this'}
spec = importlib.util.spec_from_file_location('controller', ROOT/'scripts/verify-floci-controller.py')
controller = importlib.util.module_from_spec(spec)
spec.loader.exec_module(controller)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    Path(path).write_text(json.dumps(value, sort_keys=True, indent=2)+'\n')


def github_read(path):
    # Read GitHub only; deployment subprocesses never inherit this token/config.
    env = {k: os.environ[k] for k in ('HOME', 'PATH', 'GH_TOKEN', 'GITHUB_TOKEN') if k in os.environ}
    result = subprocess.run(['gh', 'api', '--hostname', 'github.com', path], env=env,
                            capture_output=True, timeout=20)
    require(result.returncode == 0 and len(result.stdout) <= 1048576, 'Hosted CI evidence unavailable')
    return json.loads(result.stdout)


def verify_hosted_ci(commit, run_id, expected=None):
    require(str(run_id).isdigit() and int(run_id) > 0, 'An explicit successful hosted CI run ID is required')
    run = github_read(f'repos/{CI_REPOSITORY}/actions/runs/{run_id}')
    require(run['id'] == int(run_id) and run['head_sha'] == commit and run['head_branch'] == 'main'
            and run['event'] == 'push' and run['path'] == CI_WORKFLOW
            and run['repository']['full_name'].lower() == CI_REPOSITORY.lower()
            and run['head_repository']['full_name'].lower() == CI_REPOSITORY.lower()
            and run['status'] == 'completed' and run['conclusion'] == 'success',
            'Hosted CI must pass for this exact reviewed main source commit')
    attempt = run['run_attempt']
    require(type(attempt) is int and attempt > 0, 'Invalid hosted CI attempt')
    jobs = github_read(f'repos/{CI_REPOSITORY}/actions/runs/{run_id}/attempts/{attempt}/jobs?per_page=100')
    require(jobs['total_count'] == len(jobs['jobs']) == 1, 'Expected one complete hosted checks job')
    job = jobs['jobs'][0]
    require(job['name'] == 'checks' and job['head_sha'] == commit and job['run_id'] == int(run_id)
            and job['status'] == 'completed' and job['conclusion'] == 'success'
            and 'ubuntu-24.04' in job['labels'] and 'self-hosted' not in job['labels'], 'Hosted checks job mismatch')
    evidence = dict(repository=CI_REPOSITORY, workflow=CI_WORKFLOW, run_id=int(run_id), attempt=attempt,
                    source_commit=commit, job_id=job['id'])
    require(expected is None or expected == evidence, 'Hosted CI evidence changed after plan review')
    return evidence


def check_bundle(entry, config):
    bundle = Path(entry['bundle']).resolve()
    require(sha(bundle/'SHA256SUMS') == entry['checksums_sha256'], 'Unapproved release checksums')
    names = set()
    for line in (bundle/'SHA256SUMS').read_text().splitlines():
        digest, name = line.split('  ')
        require(re.fullmatch(r'[0-9a-f]{64}', digest) and re.fullmatch(r'[a-zA-Z0-9_.-]+', name), 'Invalid bundle checksum entry')
        require(name not in names and not (bundle/name).is_symlink() and sha(bundle/name) == digest, 'Bundle integrity failure')
        names.add(name)
    require({'release.json', 'image-manifest.json', 'dev.tfvars.json', 'user-data.py'} <= names, 'Incomplete bundle')
    require(sha(entry['qualification_evidence']) == entry['qualification_sha256'], 'Qualification evidence changed')
    args = types.SimpleNamespace(endpoint=config['endpoint'], region=config['region'], asg=config['asg'], alb=config['alb'],
                                 controller=config['controller'], environment='dev', alb_connect_ip=config['alb_connect_ip'],
                                 ssh_host=config['ssh_host'], authorize_read_only_ssh=True,
                                 release=str(bundle/'release.json'), image_manifest=str(bundle/'image-manifest.json'))
    release, _ = controller.validate_inputs(args)
    require(read(bundle/'dev.tfvars.json') == {'floci_deploylab': release}, 'Bundle Terraform release mismatch')
    return bundle, release


def review_plan(document, release, suspended):
    require(document.get('errored') is not True, 'Plan is not applyable')
    variables = {k: v['value'] for k, v in document['variables'].items()}
    require(variables['target'] == 'floci' and variables['environment'] == 'dev' and variables['floci_mode'] is True,
            'Wrong Terraform deployment target')
    require(variables['floci_deploylab'] == release and variables['floci_unprivileged_guests_confirmed'] is True,
            'Plan release or unprivileged qualification mismatch')
    require(sorted(variables['floci_suspended_processes']) == suspended, 'Plan suspension mismatch')
    changes = []
    for resource in document.get('resource_changes', []):
        if resource.get('mode') == 'data':
            continue
        actions = resource['change']['actions']
        require(actions == ['no-op'] or (actions == ['update'] and resource['address'] in ALLOWED),
                'Unexpected change, addition, deletion or replacement')
        if actions == ['update']:
            changes.append(resource['address'])
    return {'add': 0, 'delete': 0, 'replace': 0, 'update': len(changes), 'changes': sorted(changes)}


def verify_metadata(meta, directory, config_hash, release, state, approval, commit, now=None):
    now = time.time() if now is None else now
    require(approval and approval == meta['plan_sha256'], 'Explicit approval must match the reviewed plan SHA256')
    require(meta['created'] <= now <= meta['expires'], 'Saved plan expired or clock moved backwards')
    require(meta['config_sha256'] == config_hash and meta['commit'] == commit and meta['release'] == release,
            'Plan source/config/release mismatch')
    require(meta['plan_sha256'] == sha(directory/'review.tfplan'), 'Saved plan checksum mismatch')
    require(meta['state'] == state, 'State changed since planning')
    for name, digest in meta['files'].items():
        require(sha(directory/name) == digest, 'Reviewed private input changed')


def asg_identity(group):
    return {k: group[k] for k in ('AutoScalingGroupARN', 'LaunchTemplate', 'TargetGroupARNs',
                                  'DesiredCapacity', 'MinSize', 'MaxSize', 'VPCZoneIdentifier')} | {
        'instances': sorted(x['InstanceId'] for x in group['Instances'])}


class Deployment:
    def __init__(self, config, directory):
        self.c = config
        self.d = directory
        # Do not inherit cloud identities, TF_VARs, CLI flags, proxies or backend settings.
        self.env = {k: os.environ[k] for k in ('HOME', 'PATH', 'SSH_AUTH_SOCK') if k in os.environ}
        self.env.update(AWS_ACCESS_KEY_ID='test', AWS_SECRET_ACCESS_KEY='test', AWS_SESSION_TOKEN='test',
                        AWS_CONFIG_FILE='/dev/null', AWS_SHARED_CREDENTIALS_FILE='/dev/null', AWS_EC2_METADATA_DISABLED='true',
                        AWS_PAGER='', CHECKPOINT_DISABLE='1', TF_IN_AUTOMATION='1', TF_INPUT='0', TF_DATA_DIR=str(directory/'tfdata'),
                        ANSIBLE_CONFIG=str(ROOT/'ansible/ansible.cfg'), ANSIBLE_HOME=str(directory/'ansible-home'),
                        ANSIBLE_LOCAL_TEMP=str(directory/'ansible-local'), ANSIBLE_REMOTE_TEMP=str(directory/'ansible-remote'))

    def cmd(self, argv, name, json_result=False):
        # Raw output remains private, bounded diagnostics exported separately.
        with (self.d/(name+'.private.log')).open('wb') as log:
            result = subprocess.run(argv, env=self.env, stdout=subprocess.PIPE, stderr=log, timeout=600)
            require(len(result.stdout) <= 32*1024*1024, 'Command output exceeds limit')
            log.write(result.stdout)
        require(result.returncode == 0, 'Private command failed: '+name)
        return json.loads(result.stdout) if json_result else result.stdout

    def api(self, service, operation, *args):
        raw = self.cmd(['aws', '--endpoint-url', self.c['endpoint'], '--region', self.c['region'], service,
                        operation, *args, '--output', 'json'], operation)
        # cmd requires exit 0 before parsing. Only these operations permit no body:
        # a missing DynamoDB item, and the two ASG process mutations with void output.
        if not raw.strip():
            require((service, operation) in {
                ('dynamodb', 'get-item'), ('autoscaling', 'suspend-processes'),
                ('autoscaling', 'resume-processes'),
            }, 'Empty structured API response: ' + operation)
            return {}
        response = json.loads(raw)
        require(isinstance(response, dict), 'Expected API JSON object: ' + operation)
        require(not (response.keys() & {'Error', 'Errors', '__type', 'error', 'errors'})
                and not {'Code', 'Message'} <= response.keys(), 'API error response: ' + operation)
        return response

    def tf(self, *args, name='terraform', json_result=False):
        return self.cmd(['terraform', '-chdir='+str(ROOT/'environments/dev'), *args], name, json_result)

    def group(self):
        groups = self.api('autoscaling', 'describe-auto-scaling-groups', '--auto-scaling-group-names', self.c['asg'])['AutoScalingGroups']
        require(len(groups) == 1, 'Expected existing ASG')
        return groups[0]

    def suspensions(self, expected):
        group = self.group()
        require(sorted(x['ProcessName'] for x in group['SuspendedProcesses']) == expected, 'Unexpected ASG suspensions')
        return group

    def state(self):
        # Verify raw remote object checksum against Floci DynamoDB checksum and absence of a lease.
        identity = self.c['bucket']+'/'+self.c['key']
        for suffix in ('', '-md5'):
            result = self.api('dynamodb', 'get-item', '--consistent-read', '--table-name', self.c['lock_table'],
                              '--key', json.dumps({'LockID': {'S': identity+suffix}}))
            if not suffix:
                require(not result.get('Item'), 'Active Terraform backend lock')
            else:
                digest = result['Item']['Digest']['S']
        raw_path = self.d/'remote-state.private.json'
        self.api('s3api', 'get-object', '--bucket', self.c['bucket'], '--key', self.c['key'], str(raw_path))
        raw = raw_path.read_bytes()
        require(hashlib.md5(raw, usedforsecurity=False).hexdigest() == digest, 'Backend state checksum mismatch')
        pulled = self.tf('state', 'pull', name='state-pull', json_result=True)
        state = json.loads(raw)
        require((pulled['serial'], pulled['lineage']) == (state['serial'], state['lineage']), 'State changed during snapshot')
        identities = {r.get('module', '')+'.'+r['type']+'.'+r['name']: [i['attributes'].get('id') for i in r['instances']]
                      for r in state.get('resources', []) if r['mode'] == 'managed'}
        return {'serial': state['serial'], 'lineage': state['lineage'], 'sha256': hashlib.sha256(raw).hexdigest(), 'identities': identities}

    def initialize(self):
        backend = dict(bucket=self.c['bucket'], key=self.c['key'], region=self.c['region'], encrypt=True,
                       dynamodb_table=self.c['lock_table'], endpoints={'s3': self.c['endpoint'], 'dynamodb': self.c['endpoint']},
                       access_key='test', secret_key='test', skip_credentials_validation=True, skip_region_validation=True,
                       skip_requesting_account_id=True, skip_metadata_api_check=True, use_path_style=True)
        write(self.d/'backend.private.json', backend)
        self.tf('init', '-reconfigure', '-input=false', '-lockfile=readonly', '-backend-config='+str(self.d/'backend.private.json'), name='init')
        actual = read(self.d/'tfdata/terraform.tfstate')['backend']['config']
        for key, value in backend.items():
            require(({k: v for k, v in actual.get(key, {}).items() if v is not None} if key == 'endpoints' else actual.get(key)) == value, 'Initialized backend mismatch')
        require(not actual.get('use_lockfile'), 'Floci requires DynamoDB locking')

    def inputs(self, bundle, suspended):
        values = dict(read(bundle/'dev.tfvars.json'), target='floci', environment='dev', floci_mode=True,
                      aws_region=self.c['region'], floci_endpoint=self.c['endpoint'], floci_unprivileged_guests_confirmed=True,
                      floci_alb_source_cidr=self.c['alb_connect_ip']+'/32', floci_suspended_processes=suspended)
        write(self.d/'deployment.private.tfvars.json', values)

    def plan(self, bundle, release, suspended, filename):
        self.inputs(bundle, suspended)
        self.tf('plan', '-input=false', '-lock=true', '-lock-timeout=0s', '-var-file='+str(self.d/'deployment.private.tfvars.json'),
                '-out='+str(self.d/filename), name='plan')
        doc = self.tf('show', '-json', str(self.d/filename), name='plan-json', json_result=True)
        summary = review_plan(doc, release, suspended)
        require(doc['variables']['floci_endpoint']['value'] == self.c['endpoint']
                and doc['variables']['aws_region']['value'] == self.c['region']
                and doc['variables']['floci_alb_source_cidr']['value'] == self.c['alb_connect_ip']+'/32', 'Plan endpoint/region/source mismatch')
        return doc, summary

    def template_gate(self, expected, userdata):
        group = self.suspensions(SUSPENSIONS)
        ref = group['LaunchTemplate']
        require(ref['Version'].isdigit(), 'Numeric launch-template version required before resume')
        template = self.api('ec2', 'describe-launch-template-versions', '--launch-template-id', ref['LaunchTemplateId'],
                            '--versions', ref['Version'])['LaunchTemplateVersions'][0]['LaunchTemplateData']
        require(template['ImageId'] == expected['ami_id'] and not template.get('IamInstanceProfile'), 'Template AMI/profile mismatch')
        require(template['UserData'] == userdata, 'Live user data differs from reviewed adapter')
        require(template['MetadataOptions']['HttpTokens'] == 'required' and template['MetadataOptions']['HttpPutResponseHopLimit'] == 1,
                'Live IMDS controls mismatch')
        return ref

    def verify(self, bundle, output='acceptance'):
        variables = dict(floci_verify_read_only_ssh_authorized=True, floci_endpoint=self.c['endpoint'], floci_region=self.c['region'],
                         floci_asg_name=self.c['asg'], floci_alb_name=self.c['alb'], floci_controller_container=self.c['controller'],
                         floci_alb_connect_ip=self.c['alb_connect_ip'], floci_ssh_host=self.c['ssh_host'],
                         floci_verify_ssh_config_file=self.c['ssh_config'], floci_release_file=str(bundle/'release.json'),
                         floci_image_manifest_file=str(bundle/'image-manifest.json'), floci_acceptance_directory=str(self.d/output))
        write(self.d/'verification.private.json', variables)
        self.cmd(['ansible-playbook', str(ROOT/'ansible/playbooks/verify-floci.yml'), '-i', 'localhost,',
                  '-e', '@'+str(self.d/'verification.private.json')], 'ansible')
        report = read(self.d/output/'acceptance.json')
        require(report['status'] == 'PASS' and report['exit_code'] == 0 and report.get('checks') and all(report['checks'].values()),
                'Post-deployment acceptance failed')
        return report

    def diagnostics(self, phase):
        safe = {'status': 'FAIL', 'phase': phase, 'automatic_recovery': False}
        for operation, key in [('describe-scaling-activities', 'Activities'), ('describe-instance-refreshes', 'InstanceRefreshes')]:
            try:
                rows = self.api('autoscaling', operation, '--auto-scaling-group-name', self.c['asg']).get(key, [])[:5]
                safe[key] = [x.get('Status', x.get('StatusCode')) if x.get('Status', x.get('StatusCode')) in
                             ('Successful', 'Failed', 'InProgress', 'Cancelled', 'Pending') else 'other' for x in rows]
            except Exception:
                safe[key] = ['unavailable']
        try:
            group = self.group()
            safe['suspended_processes'] = sorted(x['ProcessName'] for x in group['SuspendedProcesses'] if x.get('ProcessName') in SUSPENSIONS)
            safe['member_states'] = [x['LifecycleState'] if x.get('LifecycleState') in ('Pending', 'InService', 'Terminating', 'Standby') else 'other'
                                     for x in group['Instances'][:4]]
            targets = self.api('elbv2', 'describe-target-health', '--target-group-arn', group['TargetGroupARNs'][0])['TargetHealthDescriptions'][:4]
            safe['target_states'] = [x['TargetHealth']['State'] if x['TargetHealth'].get('State') in
                                     ('initial', 'healthy', 'unhealthy', 'unused', 'draining', 'unavailable') else 'other' for x in targets]
        except Exception:
            safe['target_diagnostics'] = 'unavailable'
        write(self.d/'failure-sanitized.json', safe)


def execute(args):
    os.umask(0o077)
    config_path = Path(args.config).resolve()
    require(config_path.stat().st_mode & 0o077 == 0, 'Private config permissions must be 0600')
    config = read(config_path)
    require(config['target'] == 'floci' and config['read_only_ssh_authorized'] is True, 'Explicit Floci target/SSH authorization required')
    require(config['key'] == 'aws-iac-platform/dev/terraform.tfstate', 'Existing dev state key required')
    for name in ('bucket', 'lock_table'):
        require(re.fullmatch(r'[A-Za-z0-9_.-]+', config[name]), 'Invalid backend name')
    bundle, release = check_bundle(config['releases'][args.release], config)
    require(re.fullmatch(r'[0-9]+-[0-9]+', args.run), 'Invalid private run ID')
    base = Path(config['workspace']).resolve()
    require(base.is_dir() and base.stat().st_mode & 0o077 == 0, 'Private workspace must exist with mode 0700')
    require(not (base == ROOT or ROOT in base.parents), 'Private plans must be outside the checkout')
    directory = base/args.run
    with (base/'controller.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        active = base/'active.json'
        commit = subprocess.check_output(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip()
        require(not subprocess.check_output(['git', '-C', str(ROOT), 'status', '--porcelain', '--untracked-files=normal']), 'Reviewed clean checkout required')
        if args.stage == 'plan':
            require(args.authorize_maintenance, 'Explicit local maintenance authorization is required')
            ci = verify_hosted_ci(commit, args.ci_run)
            require(not active.exists(), 'Another deployment owns the maintenance lease; operator recovery required')
            directory.mkdir(mode=0o700)
            write(active, {'run': args.run})
        else:
            require(read(active) == {'run': args.run}, 'Deployment lease mismatch')
            if args.stage == 'apply':
                meta = read(directory/'metadata.private.json')
                verify_metadata(meta, directory, sha(config_path), release, meta['state'], args.approved_sha256, commit)
                verify_hosted_ci(commit, meta['ci']['run_id'], meta['ci'])
        deploy = Deployment(config, directory)
        try:
            if args.stage != 'verify':
                observer_event(config, args.run, args.release, commit, args.stage, 'started',
                               deadline=time.time() + (1800 if args.stage == 'plan' else 900))
            if args.stage == 'plan':
                deploy.initialize()
                state = deploy.state()
                group = deploy.suspensions([])
                require(group['DesiredCapacity'] == 1 and len(group['Instances']) == 1
                        and all(x['HealthStatus'] == 'Healthy' and x['LifecycleState'] == 'InService' for x in group['Instances']), 'Existing ASG is not stable')
                reference = group['LaunchTemplate']
                require(reference['Version'].isdigit(), 'Current ASG must use a numeric launch template')
                current_ami = deploy.api('ec2', 'describe-launch-template-versions', '--launch-template-id', reference['LaunchTemplateId'],
                                         '--versions', reference['Version'])['LaunchTemplateVersions'][0]['LaunchTemplateData']['ImageId']
                candidates = [entry for entry in config['releases'].values() if read(Path(entry['bundle'])/'release.json')['ami_id'] == current_ami]
                require(len(candidates) == 1, 'Current ASG release is not uniquely qualified in private registry')
                current_bundle, current_release = check_bundle(candidates[0], config)
                _, convergence = deploy.plan(current_bundle, current_release, [], 'baseline.tfplan')
                require(convergence['update'] == 0, 'Baseline has actionable drift')
                deploy.verify(current_bundle, 'baseline-acceptance')
                images = deploy.api('ec2', 'describe-images', '--image-ids', release['ami_id'])['Images']
                require(len(images) == 1 and images[0]['ImageId'] == release['ami_id'] and images[0]['State'] == 'available', 'Qualified AMI is unavailable')
                deploy.api('autoscaling', 'suspend-processes', '--auto-scaling-group-name', config['asg'], '--scaling-processes', *SUSPENSIONS)
                deploy.suspensions(SUSPENSIONS)
                doc, summary = deploy.plan(bundle, release, SUSPENSIONS, 'review.tfplan')
                require(deploy.state() == state, 'State changed while planning')
                template = next(x['values'] for m in doc['planned_values']['root_module']['child_modules'] if m['address'] == 'module.compute'
                                for x in m['resources'] if x['address'] == 'module.compute.aws_launch_template.this')
                userdata = template['user_data']
                # Match the repository's adapter with the exact Terraform JSON-encoded release payload.
                payload = {k: v for k, v in release.items() if k != 'ami_id'} | {'region': config['region']}
                expected = (ROOT/'modules/compute/floci_deploylab.py.tftpl').read_text().replace('${release_b64}',
                           base64.b64encode(json.dumps(payload, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).decode())
                require(base64.b64decode(userdata).decode() == expected, 'Plan startup adapter mismatch')
                require(template['image_id'] == release['ami_id'] and not template.get('iam_instance_profile'), 'Plan template release/profile mismatch')
                write(directory/'template.private.json', {'user_data': userdata})
                meta = dict(ci=ci, plan_sha256=sha(directory/'review.tfplan'), state=state, release=release, commit=commit, checkout=str(ROOT), terraform_version=deploy.tf('version', '-json', name='version', json_result=True)['terraform_version'],
                            config_sha256=sha(config_path), created=time.time(), expires=time.time()+1800,
                            old_instances=[x['InstanceId'] for x in group['Instances']], old_template=group['LaunchTemplate'], asg=asg_identity(group), summary=summary,
                            files={name: sha(directory/name) for name in ('template.private.json', 'deployment.private.tfvars.json', 'backend.private.json', 'tfdata/terraform.tfstate')})
                write(directory/'metadata.private.json', meta)
                write(directory/'review-sanitized.json', dict(summary, plan_sha256=meta['plan_sha256'], expires=meta['expires'], release_digest=release['image_digest']))
                observer_event(config, args.run, args.release, commit, 'plan', 'planned', deadline=meta['expires'])
                print(json.dumps({'plan_sha256': meta['plan_sha256'], 'counts': summary}))
            elif args.stage == 'apply':
                meta = read(directory/'metadata.private.json')
                require(meta['checkout'] == str(ROOT), 'Saved plan checkout path changed')
                require(args.approved_sha256 and args.approved_sha256 == meta['plan_sha256'], 'Missing exact-plan approval')
                verify_metadata(meta, directory, sha(config_path), release, meta['state'], args.approved_sha256, commit)
                require(deploy.state() == meta['state'], 'State changed since planning')
                require(asg_identity(deploy.suspensions(SUSPENSIONS)) == meta['asg'], 'Live ASG changed after review')
                require(deploy.tf('version', '-json', name='version-apply', json_result=True)['terraform_version'] == meta['terraform_version'], 'Terraform executable version changed')
                write(directory/'operator-authorization.private.json', dict(kind='explicit_saved_plan_hash',
                      plan_sha256=args.approved_sha256, source_commit=commit, ci=meta['ci'], authorized_at=time.time(),
                      independent_review_claimed=False))
                # No regeneration/reinitialization: reuse the exact private plan and isolated TF_DATA_DIR.
                deploy.tf('apply', '-input=false', '-lock=true', '-lock-timeout=0s', str(directory/'review.tfplan'), name='apply')
                applied_state = deploy.state()
                require(applied_state['lineage'] == meta['state']['lineage'] and applied_state['identities'] == meta['state']['identities'], 'Infrastructure identities changed')
                write(directory/'applied-state.private.json', applied_state)
                ref = deploy.template_gate(release, read(directory/'template.private.json')['user_data'])
                write(directory/'resume-gate.private.json', {'template': ref, 'started': time.time(), 'release': release})
                deploy.api('autoscaling', 'resume-processes', '--auto-scaling-group-name', config['asg'], '--scaling-processes', *SUSPENSIONS)
                deploy.suspensions([])
                write(directory/'applied.private.json', {'approved_sha256': args.approved_sha256, 'template': ref})
                observer_event(config, args.run, args.release, commit, 'apply', 'applied',
                               deadline=read(directory/'resume-gate.private.json')['started']+300)
            else:
                meta = read(directory/'metadata.private.json')
                require(meta['checkout'] == str(ROOT), 'Saved plan checkout path changed')
                require(read(directory/'applied.private.json')['approved_sha256'] == meta['plan_sha256'], 'Apply gate missing')
                require(meta['config_sha256'] == sha(config_path) and meta['release'] == release and meta['commit'] == commit, 'Verification source/release mismatch')
                gate = read(directory/'resume-gate.private.json')
                start = gate['started']
                observer_event(config, args.run, args.release, commit, 'verify', 'started', deadline=start+300)
                while time.time()-start < 300:
                    group = deploy.suspensions([])
                    members = group['Instances']
                    health = deploy.api('elbv2', 'describe-target-health', '--target-group-arn', group['TargetGroupARNs'][0])['TargetHealthDescriptions']
                    expected = {x['InstanceId'] for x in members}
                    if group['LaunchTemplate'] == gate['template'] and all(x.get('LaunchTemplate') == gate['template'] for x in members) and len(members) == group['DesiredCapacity'] == 1 and all(x['LifecycleState'] == 'InService' and x['HealthStatus'] == 'Healthy' for x in members) and len(health) == 1 and {x['Target']['Id'] for x in health} == expected and all(x['TargetHealth']['State'] == 'healthy' for x in health):
                        break
                    time.sleep(3)
                else:
                    raise ValueError('ASG/target reconciliation exceeded 300 seconds; diagnose before corrective action')
                report = deploy.verify(bundle)
                old = set(meta['old_instances']) - set(report['instance_ids'])
                if gate['template']['Version'] != meta['old_template']['Version']:
                    require(not set(meta['old_instances']) & set(report['instance_ids']), 'Expected ASG-managed instance replacement missing')
                if old:
                    instances = deploy.api('ec2', 'describe-instances', '--instance-ids', *sorted(old))['Reservations']
                    require(all(x['State']['Name'] == 'terminated' for r in instances for x in r['Instances']), 'Old ASG instance not terminated')
                _, convergence = deploy.plan(bundle, release, [], 'convergence.tfplan')
                require(convergence['update'] == 0, 'Unexpected post-resume convergence changes; do not apply')
                require(deploy.state() == read(directory/'applied-state.private.json'), 'State changed after apply/resume')
                write(directory/'result-sanitized.json', {'source_commit': meta['commit'], 'hosted_ci': meta['ci'], 'authorization': 'explicit_saved_plan_hash',
                                                         'independent_review_claimed': False, 'functional_status': 'PASS', 'status': 'PASS' if time.time()-start <= 300 else 'FAIL', 'convergence': convergence, 'recovery_budget_passed': time.time()-start <= 300,
                                                         'functional_recovery_seconds': round(time.time()-start, 3),
                                                         'release_digest': release['image_digest'], 'all_five_alb_endpoints': True})
                require(time.time()-start <= 300, 'Functional acceptance passed but 300-second recovery budget breached')
                active.unlink()
                observer_event(config, args.run, args.release, commit, 'verify', 'accepted')
                print(json.dumps({'status': 'PASS'}))
        except Exception:
            observer_event(config, args.run, args.release, commit, args.stage, 'failed')
            deploy.diagnostics(args.stage)
            raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['plan', 'apply', 'verify'])
    parser.add_argument('--config', required=True)
    parser.add_argument('--run', required=True)
    parser.add_argument('--release', required=True)
    parser.add_argument('--approved-sha256', default='')
    parser.add_argument('--ci-run', default='', help='Successful hosted main-push CI run for this exact source commit (plan only)')
    parser.add_argument('--authorize-maintenance', action='store_true', help='Explicitly authorize planning to suspend the ASG')
    try:
        execute(parser.parse_args())
    except Exception:
        # Never echo private subprocess/config/state/endpoint data into hosted logs.
        print('Private Floci deployment stopped; check source/CI/authorization inputs and any private stage diagnostics. No automatic recovery.', file=sys.stderr)
        sys.exit(1)
