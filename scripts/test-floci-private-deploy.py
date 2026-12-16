#!/usr/bin/env python3
"""Negative-path tests only; never calls Terraform, SSH, Docker or a cloud API."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import types
import unittest
from unittest.mock import patch, MagicMock
import yaml

spec = importlib.util.spec_from_file_location('deploy', Path(__file__).with_name('floci-private-deploy.py'))
deploy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(deploy)


class PrivateDeploymentTests(unittest.TestCase):
    def fixture(self, root):
        plan = root/'review.tfplan'
        plan.write_bytes(b'exact opaque plan')
        (root/'input').write_text('reviewed')
        release = {'image_digest': 'immutable'}
        state = {'serial': 10, 'lineage': 'lineage'}
        meta = dict(plan_sha256=deploy.sha(plan), config_sha256='config', commit='commit', release=release,
                    state=state, files={'input': deploy.sha(root/'input')}, created=90, expires=110)
        return meta, release, state

    def test_integrity_approval_and_freshness(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            meta, release, state = self.fixture(root)
            deploy.verify_metadata(meta, root, 'config', release, state, meta['plan_sha256'], 'commit', 100)
            for approval, clock, current_state, config, commit in (
                ('', 100, state, 'config', 'commit'), ('wrong', 100, state, 'config', 'commit'),
                (meta['plan_sha256'], 111, state, 'config', 'commit'),
                (meta['plan_sha256'], 89, state, 'config', 'commit'),
                (meta['plan_sha256'], 100, dict(state, serial=11), 'config', 'commit'),
                (meta['plan_sha256'], 100, dict(state, lineage='other'), 'config', 'commit'),
                (meta['plan_sha256'], 100, state, 'other', 'commit'),
                (meta['plan_sha256'], 100, state, 'config', 'other')):
                with self.subTest(approval=approval, clock=clock, state=current_state, config=config, commit=commit), self.assertRaises(ValueError):
                    deploy.verify_metadata(meta, root, config, release, current_state, approval, commit, clock)
            (root/'review.tfplan').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'checksum'):
                deploy.verify_metadata(meta, root, 'config', release, state, meta['plan_sha256'], 'commit', 100)

    def test_reviewed_input_tampering(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            meta, release, state = self.fixture(root)
            (root/'input').write_text('changed')
            with self.assertRaisesRegex(ValueError, 'input changed'):
                deploy.verify_metadata(meta, root, 'config', release, state, meta['plan_sha256'], 'commit', 100)

    def test_invalid_release_before_any_live_operation(self):
        with tempfile.TemporaryDirectory() as directory:
            bundle = Path(directory)
            (bundle/'SHA256SUMS').write_text('not authentic')
            with self.assertRaisesRegex(ValueError, 'Unapproved release'):
                deploy.check_bundle({'bundle': directory, 'checksums_sha256': 'wrong'}, {})
            sums = bundle/'SHA256SUMS'
            sums.write_text('a'*64+'  ../escape\n')
            with self.assertRaisesRegex(ValueError, 'checksum entry'):
                deploy.check_bundle({'bundle': directory, 'checksums_sha256': deploy.sha(sums)}, {})

    def test_bundle_release_and_qualification_pins(self):
        with tempfile.TemporaryDirectory() as directory:
            bundle = Path(directory)
            for name in ('release.json', 'image-manifest.json', 'dev.tfvars.json', 'user-data.py'):
                (bundle/name).write_text('{}')
            sums = bundle/'SHA256SUMS'
            sums.write_text(''.join(deploy.sha(p)+'  '+p.name+'\n' for p in sorted(bundle.iterdir())))
            qualification = bundle/'qualification'
            qualification.write_text('accepted historical evidence')
            entry = dict(bundle=directory, checksums_sha256=deploy.sha(sums), qualification_evidence=str(qualification), qualification_sha256='wrong')
            with self.assertRaisesRegex(ValueError, 'Qualification evidence'):
                deploy.check_bundle(entry, {})

    def document(self):
        release = {'image_digest': 'pinned'}
        variables = dict(target='floci', environment='dev', floci_mode=True, floci_deploylab=release,
                         floci_unprivileged_guests_confirmed=True, floci_suspended_processes=deploy.SUSPENSIONS)
        return release, dict(variables={k: {'value': v} for k,v in variables.items()}, resource_changes=[
            {'address': a, 'change': {'actions': ['update']}} for a in sorted(deploy.ALLOWED)])

    def test_only_existing_compute_in_place_updates(self):
        release, doc = self.document()
        self.assertEqual(deploy.review_plan(doc, release, deploy.SUSPENSIONS)['update'], 2)
        for actions in (['create'], ['delete'], ['delete','create'], ['create','delete']):
            bad = copy.deepcopy(doc)
            bad['resource_changes'][0]['change']['actions'] = actions
            with self.subTest(actions=actions), self.assertRaises(ValueError):
                deploy.review_plan(bad, release, deploy.SUSPENSIONS)
        doc['resource_changes'][0]['address'] = 'module.security.unexpected'
        with self.assertRaises(ValueError):
            deploy.review_plan(doc, release, deploy.SUSPENSIONS)

    def test_no_resumption_or_aws_in_plan(self):
        release, doc = self.document()
        for name, value in [('target', 'aws'), ('environment','prod'), ('floci_mode',False),
                            ('floci_suspended_processes',[]), ('floci_deploylab',{}), ('floci_unprivileged_guests_confirmed',False)]:
            bad = copy.deepcopy(doc)
            bad['variables'][name]['value'] = value
            with self.subTest(name=name), self.assertRaises(ValueError):
                deploy.review_plan(bad, release, deploy.SUSPENSIONS)

    def test_failed_verification_is_not_success(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'acceptance').mkdir()
            deploy.write(root/'acceptance/acceptance.json', {'status':'FAIL', 'exit_code':4})
            config = {k:'fixture' for k in ('endpoint','region','asg','alb','controller','alb_connect_ip','ssh_host','ssh_config')}
            instance = deploy.Deployment(config, root)
            with patch.object(instance, 'cmd', return_value=b''):
                with self.assertRaisesRegex(ValueError, 'acceptance failed'):
                    instance.verify(root)

    def test_transport_failure_no_success(self):
        with tempfile.TemporaryDirectory() as directory:
            instance = deploy.Deployment({}, Path(directory))
            with patch.object(deploy.subprocess, 'run', return_value=types.SimpleNamespace(returncode=1, stdout=b'sensitive')):
                with self.assertRaisesRegex(ValueError, 'Private command failed'):
                    instance.cmd(['not-executed'], 'fixture')

    def test_empty_missing_lock_response_preserves_fail_closed_checks(self):
        with tempfile.TemporaryDirectory() as directory:
            controller = deploy.Deployment(dict(endpoint='http://hermes:4566', region='ap-south-1',
                bucket='state', key='dev.tfstate', lock_table='locks'), Path(directory))
            with patch.object(controller, 'cmd', return_value=b''):
                self.assertEqual(controller.api('dynamodb', 'get-item'), {})
                with self.assertRaises(KeyError):
                    controller.state()  # The separate checksum item must still exist.
                with self.assertRaises(ValueError):
                    controller.api('autoscaling', 'describe-auto-scaling-groups')
            locked = {'Item': {'Info': {'S': 'owned by another operation'}}}
            with patch.object(controller, 'cmd', return_value=json.dumps(locked).encode()):
                self.assertEqual(controller.api('dynamodb', 'get-item'), locked)
                with self.assertRaisesRegex(ValueError, 'Active Terraform backend lock'):
                    controller.state()
            with patch.object(deploy.subprocess, 'run', return_value=types.SimpleNamespace(returncode=1, stdout=b'')):
                with self.assertRaisesRegex(ValueError, 'Private command failed'):
                    controller.api('dynamodb', 'get-item')

    def test_empty_asg_mutations_succeed_only_after_successful_cli_exit(self):
        with tempfile.TemporaryDirectory() as directory:
            controller = deploy.Deployment(dict(endpoint='http://hermes:4566', region='ap-south-1'), Path(directory))
            for operation in ('suspend-processes', 'resume-processes'):
                for body in (b'', b' \n', b'{}'):
                    with self.subTest(operation=operation, body=body), patch.object(deploy.subprocess, 'run', return_value=types.SimpleNamespace(returncode=0, stdout=body)):
                        self.assertEqual(controller.api('autoscaling', operation), {})

    def test_asg_mutations_reject_cli_errors_and_error_bodies(self):
        with tempfile.TemporaryDirectory() as directory:
            controller = deploy.Deployment(dict(endpoint='http://hermes:4566', region='ap-south-1'), Path(directory))
            for operation in ('suspend-processes', 'resume-processes'):
                for code in (1, 254, 255):
                    for body in (b'', b'{}', b'{"Error":{"Code":"Denied"}}'):
                        with self.subTest(operation=operation, code=code, body=body), patch.object(deploy.subprocess, 'run', return_value=types.SimpleNamespace(returncode=code, stdout=body)):
                            with self.assertRaisesRegex(ValueError, 'Private command failed'):
                                controller.api('autoscaling', operation)
                for body in (b'not JSON', b'null', b'[]', b'{"Error":{"Code":"Denied"}}', b'{"Errors":[]}', b'{"__type":"Denied"}', b'{"Code":"Denied","Message":"omitted"}', b'{"error":"denied"}'):
                    with self.subTest(operation=operation, body=body), patch.object(controller, 'cmd', return_value=body):
                        with self.assertRaises(ValueError):
                            controller.api('autoscaling', operation)

    def test_structured_operations_still_require_valid_json_objects(self):
        with tempfile.TemporaryDirectory() as directory:
            controller = deploy.Deployment(dict(endpoint='http://hermes:4566', region='ap-south-1', asg='fixture'), Path(directory))
            for service, operation in (('autoscaling','describe-auto-scaling-groups'), ('ec2','describe-instances'), ('elbv2','describe-target-health'), ('s3api','get-object'), ('ec2','terminate-instances'), ('elbv2','deregister-targets'), ('ec2','resume-processes')):
                for body in (b'', b' \n', b'{broken', b'null', b'[]', b'"text"', b'{"Error":{"Code":"Denied"}}'):
                    with self.subTest(service=service, operation=operation, body=body), patch.object(controller, 'cmd', return_value=body):
                        with self.assertRaises(ValueError):
                            controller.api(service, operation)
            with patch.object(controller, 'cmd', return_value=b'{}'):
                with self.assertRaises(KeyError):
                    controller.group()  # Valid JSON does not waive the required ASG schema.

    def test_suspension_postcondition_uses_actual_describe_response(self):
        with tempfile.TemporaryDirectory() as directory:
            controller = deploy.Deployment(dict(endpoint='http://hermes:4566', region='ap-south-1', asg='fixture'), Path(directory))
            for actual in ([], deploy.SUSPENSIONS):
                group = {'SuspendedProcesses':[{'ProcessName':name} for name in actual]}
                for expected in ([], deploy.SUSPENSIONS):
                    body = json.dumps({'AutoScalingGroups':[group]}).encode()
                    with self.subTest(actual=actual, expected=expected), patch.object(controller, 'cmd', return_value=body):
                        if actual==expected:
                            self.assertEqual(controller.suspensions(expected), group)
                        else:
                            with self.assertRaisesRegex(ValueError, 'Unexpected ASG suspensions'):
                                controller.suspensions(expected)

    def test_credentials_are_isolated(self):
        with patch.dict(deploy.os.environ, {'AWS_PROFILE':'real', 'AWS_SECRET_ACCESS_KEY':'secret', 'TF_CLI_ARGS_apply':'-lock=false', 'TF_VAR_target':'aws', 'GH_TOKEN':'github-secret'}):
            env = deploy.Deployment({}, Path('/tmp/private')).env
            self.assertEqual(env['AWS_SECRET_ACCESS_KEY'], 'test')
            self.assertNotIn('AWS_PROFILE', env)
            self.assertNotIn('TF_CLI_ARGS_apply', env)
            self.assertNotIn('TF_VAR_target', env)
            self.assertNotIn('GH_TOKEN', env)

    def test_apply_stops_without_approval_or_on_stale_state(self):
        for case in ('approval', 'stale', 'ci', 'template', 'resume_mismatch', 'success'):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as directory:
                base = Path(directory)
                base.chmod(0o700)
                run = base/'123-1'
                run.mkdir()
                meta, release, state = self.fixture(run)
                config = dict(target='floci', read_only_ssh_authorized=True, key='aws-iac-platform/dev/terraform.tfstate',
                              bucket='state', lock_table='locks', asg='fixture-asg', workspace=str(base), releases={'B': {}})
                config_path = base/'config'
                deploy.write(config_path, config)
                config_path.chmod(0o600)
                meta.update(created=0, expires=9999999999, config_sha256=deploy.sha(config_path))
                deploy.write(run/'metadata.private.json', meta)
                deploy.write(run/'template.private.json', {'user_data':'accepted'})
                deploy.write(base/'active.json', {'run':'123-1'})
                controller = MagicMock()
                controller.state.return_value = dict(state, serial=11) if case=='stale' else state
                # Full identity guard is reached only in the success/template cases.
                meta['state']['identities'] = {}
                state['identities'] = {}
                deploy.write(run/'metadata.private.json', meta)
                controller.template_gate.return_value = {'Version':'7'}
                group = dict(AutoScalingGroupARN='asg-1', LaunchTemplate={'Version':'6'}, TargetGroupARNs=['tg-1'], DesiredCapacity=1, MinSize=1, MaxSize=2, VPCZoneIdentifier='subnet', Instances=[{'InstanceId':'i-1'}])
                controller.suspensions.return_value = group
                if case=='resume_mismatch':
                    def mismatched_resume(expected):
                        if not expected:
                            raise ValueError('Unexpected ASG suspensions')
                        return group
                    controller.suspensions.side_effect = mismatched_resume
                controller.tf.return_value = {'terraform_version':'pinned'}
                meta.update(asg=deploy.asg_identity(group), terraform_version='pinned', checkout=str(deploy.ROOT), ci={'run_id':1})
                deploy.write(run/'metadata.private.json', meta)
                if case=='template':
                    controller.template_gate.side_effect = ValueError('unsafe template')
                args = types.SimpleNamespace(stage='apply', config=str(config_path), run='123-1', release='B',
                                             approved_sha256='' if case=='approval' else meta['plan_sha256'])
                with patch.object(deploy, 'check_bundle', return_value=(base,release)), patch.object(deploy, 'Deployment', return_value=controller), patch.object(deploy, 'verify_hosted_ci', side_effect=ValueError('CI rejected') if case=='ci' else None, return_value={'run_id':1}), patch.object(deploy.subprocess, 'check_output', side_effect=['commit','']):
                    if case=='success':
                        deploy.execute(args)
                        self.assertTrue((run/'applied.private.json').exists())
                        authorization = deploy.read(run/'operator-authorization.private.json')
                        self.assertEqual(authorization['plan_sha256'], meta['plan_sha256'])
                        self.assertEqual(authorization['source_commit'], 'commit')
                        self.assertFalse(authorization['independent_review_claimed'])
                    else:
                        with self.assertRaises(ValueError):
                            deploy.execute(args)
                if case in ('approval','stale','ci'):
                    controller.tf.assert_not_called()
                if case!='success':
                    resumed = any(call.args[1:2] == ('resume-processes',) for call in controller.api.call_args_list)
                    self.assertEqual(resumed, case=='resume_mismatch')
                    self.assertTrue((base/'active.json').exists())
                    self.assertFalse((run/'applied.private.json').exists())
                else:
                    calls = [call[0] for call in controller.method_calls]
                    self.assertLess(calls.index('tf'), calls.index('template_gate'))
                    self.assertTrue(any(call.args and call.args[0]=='apply' for call in controller.tf.call_args_list))
                    self.assertLess(calls.index('template_gate'), calls.index('api'))

    def test_failure_diagnostics_bounded_and_sanitized(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            instance = deploy.Deployment({'asg':'private'}, root)
            instance.group = MagicMock(return_value=dict(SuspendedProcesses=[{'ProcessName':'Launch'}, {'ProcessName':'secret'}],
                                                        Instances=[{'LifecycleState':'secret'}]*20, TargetGroupARNs=['private']))
            def api(service, operation, *args):
                if operation=='describe-target-health':
                    return {'TargetHealthDescriptions':[{'TargetHealth':{'State':'healthy', 'Description':'secret'}}]*20}
                return {'Activities':[{'StatusCode':'secret', 'Description':'secret'}]*20,
                        'InstanceRefreshes':[{'Status':'Failed', 'StatusReason':'secret'}]*20}
            with patch.object(instance, 'api', side_effect=api):
                instance.diagnostics('verify')
            report = deploy.read(root/'failure-sanitized.json')
            self.assertNotIn('secret', json.dumps(report))
            self.assertEqual(len(report['Activities']), 5)
            self.assertEqual(len(report['target_states']), 4)
            self.assertEqual(report['suspended_processes'], ['Launch'])

    def test_persistent_checkout_setup_is_repeatable(self):
        import os
        root = Path(__file__).resolve().parents[1]
        workflow = yaml.safe_load((root/'.github/workflows/floci-private-deploy.yml').read_text())
        setup = next(x['run'] for x in workflow['jobs']['plan']['steps'] if x['name'].startswith('Checkout')).split('git -c', 1)[0]
        env = dict(os.environ, REPOSITORY='owner/repo', GITHUB_REF='refs/heads/main', GIT_CONFIG_GLOBAL='/dev/null', GIT_CONFIG_NOSYSTEM='1')
        with tempfile.TemporaryDirectory() as directory:
            for _ in range(2):
                deploy.subprocess.run(['bash', '-e', '-c', setup], cwd=directory, env=env, check=True,
                                      stdout=deploy.subprocess.DEVNULL, stderr=deploy.subprocess.DEVNULL)
            url = deploy.subprocess.check_output(['git', '-C', str(Path(directory)/'source'), 'remote', 'get-url', 'origin'], text=True, env=env).strip()
            self.assertEqual(url, 'https://github.com/owner/repo.git')

    def ci_fixture(self):
        run = dict(id=123, run_attempt=1, head_sha='a'*40, head_branch='main', event='push',
                   path=deploy.CI_WORKFLOW, repository={'full_name':deploy.CI_REPOSITORY},
                   head_repository={'full_name':deploy.CI_REPOSITORY}, status='completed', conclusion='success')
        jobs = {'total_count':1, 'jobs':[dict(id=456, name='checks', head_sha='a'*40, run_id=123,
                status='completed', conclusion='success', labels=['ubuntu-24.04'])]}
        return run, jobs

    def test_hosted_ci_exact_source_and_success(self):
        run, jobs = self.ci_fixture()
        with patch.object(deploy, 'github_read', side_effect=[run,jobs]):
            evidence = deploy.verify_hosted_ci('a'*40, '123')
        self.assertEqual(evidence['job_id'], 456)
        for field, value in [('head_sha','b'*40), ('event','pull_request'), ('head_branch','feature'),
                             ('path','.github/workflows/other.yml'), ('conclusion','failure'),
                             ('status','in_progress'), ('repository',{'full_name':'other/repo'}),
                             ('head_repository',{'full_name':'fork/repo'})]:
            bad = dict(run, **{field:value})
            with self.subTest(field=field), patch.object(deploy, 'github_read', return_value=bad), self.assertRaises(ValueError):
                deploy.verify_hosted_ci('a'*40, '123')

    def test_hosted_ci_attempt_and_hosted_job_binding(self):
        run, jobs = self.ci_fixture()
        with patch.object(deploy, 'github_read', side_effect=[run,jobs]):
            evidence = deploy.verify_hosted_ci('a'*40, '123')
        with patch.object(deploy, 'github_read', side_effect=[dict(run,run_attempt=2),jobs]), self.assertRaises(ValueError):
            deploy.verify_hosted_ci('a'*40, '123', evidence)
        for field, value in [('labels',['self-hosted','ubuntu-24.04']), ('labels',[]),
                             ('conclusion','skipped'), ('name','other'), ('head_sha','b'*40)]:
            bad = copy.deepcopy(jobs)
            bad['jobs'][0][field] = value
            with self.subTest(field=field,value=value), patch.object(deploy, 'github_read', side_effect=[run,bad]), self.assertRaises(ValueError):
                deploy.verify_hosted_ci('a'*40, '123')
        with patch.object(deploy, 'github_read', side_effect=[run,dict(jobs,total_count=2)]), self.assertRaises(ValueError):
            deploy.verify_hosted_ci('a'*40, '123')

    def test_github_transport_failure_is_sanitized(self):
        with patch.object(deploy.subprocess, 'run', return_value=types.SimpleNamespace(returncode=1, stdout=b'secret')):
            with self.assertRaisesRegex(ValueError, 'Hosted CI evidence unavailable') as failure:
                deploy.github_read('read-only-path')
        self.assertNotIn('secret',str(failure.exception))

    def test_missing_maintenance_or_ci_fails_before_floci_or_lease(self):
        for authorized in (False,True):
            with self.subTest(authorized=authorized), tempfile.TemporaryDirectory() as directory:
                base = Path(directory)
                base.chmod(0o700)
                config = dict(target='floci',read_only_ssh_authorized=True,key='aws-iac-platform/dev/terraform.tfstate',
                              bucket='state',lock_table='locks',workspace=str(base),releases={'B':{}})
                path=base/'config';deploy.write(path,config);path.chmod(0o600)
                args=types.SimpleNamespace(stage='plan',config=str(path),release='B',run='123-1',
                                           authorize_maintenance=authorized,ci_run='123')
                with patch.object(deploy,'check_bundle',return_value=(base,{})), patch.object(deploy,'verify_hosted_ci',side_effect=ValueError('CI failed')) as ci, patch.object(deploy,'Deployment') as controller, patch.object(deploy.subprocess,'check_output',side_effect=['a'*40,'']):
                    with self.assertRaises(ValueError):
                        deploy.execute(args)
                    controller.assert_not_called()
                    self.assertEqual(ci.call_count, int(authorized))
                self.assertFalse((base/'active.json').exists())

    def test_workflow_trusted_manual_only(self):
        root = Path(__file__).resolve().parents[1]
        workflow = yaml.safe_load((root/'.github/workflows/floci-private-deploy.yml').read_text())
        self.assertEqual(set(workflow.get('on', workflow.get(True))), {'workflow_dispatch'})
        self.assertEqual(workflow['permissions'], {'contents':'read'})
        self.assertEqual(workflow['jobs']['plan']['permissions'], {'contents':'read', 'actions':'read'})
        self.assertEqual(workflow['jobs']['apply']['permissions'], {'contents':'read', 'actions':'read'})
        self.assertIn('ci_run', workflow.get('on', workflow.get(True))['workflow_dispatch']['inputs'])
        self.assertFalse(workflow['concurrency']['cancel-in-progress'])
        self.assertEqual(workflow['jobs']['apply']['environment'], 'floci-dev-deploy')
        self.assertEqual(workflow['jobs']['apply']['needs'], 'plan')
        self.assertEqual(workflow['jobs']['verify']['needs'], 'apply')
        for job in workflow['jobs'].values():
            self.assertIn("github.ref == 'refs/heads/main'", job['if'])
            self.assertEqual(job['runs-on']['group'], 'floci-trusted')
            for step in job['steps']:
                self.assertNotIn('uses', step)
                deploy.subprocess.run(['bash','-n'], input=step['run'].encode(), check=True)
                import re
                for code in re.finditer(r"<<'PY'\n(.*?)\nPY(?:\n|$)", step['run'], re.S):
                    compile(code.group(1), '<workflow-inline-python>', 'exec')
        self.assertIn('prevent_self_review', json.dumps(workflow['jobs']['plan']['steps'][0]))


if __name__ == '__main__':
    unittest.main()
