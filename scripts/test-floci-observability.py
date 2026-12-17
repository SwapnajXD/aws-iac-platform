#!/usr/bin/env python3
"""Offline observer/event tests. Never invokes cloud APIs, Docker, SSH or a service."""
import base64
import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import time
import types
import unittest
from unittest.mock import patch

import floci_controller_events as events
import floci_observability as obs


def event(status='accepted', stage='verify', clock=100):
    return dict(schema=1, run='100-1', release='A', source_commit='a'*40, stage=stage,
                status=status, time=clock, deadline=clock+300 if status=='started' else 0)


def reply(raw, offset=0, identity='1:1', size=None):
    return dict(data=base64.b64encode(raw).decode(), offset=offset, identity=identity,
                size=offset+len(raw) if size is None else size)


METRICS = 'process_start_time_seconds 10\nhttp_requests_total{method="GET",route="/",status="200"} 2\n'
ROW = b'{"event":"http_request","status":200,"route":"/","token":"NEVER_EXPORT","message":"NEVER_EXPORT"}\n'


class FakeTransport:
    def discovery(self):
        return ({'DesiredCapacity': 1, 'Instances': [{'InstanceId': 'i-12345678', 'LifecycleState': 'InService'}]},
                [{'TargetHealth': {'State': 'healthy'}, 'Target': {'Id': 'i-12345678', 'Port': 8080}}], 'test.elb.floci', 80)

    def get(self, address, port, path, host):
        return (200, b'{"status":"ready"}') if path=='/readyz' else (200, METRICS.encode())

    def log(self, iid, cursor):
        return reply(b'', offset=cursor.get('offset', 0))


class ObserverTests(unittest.TestCase):
    def collector(self, root, transport=None):
        inbox = root/'inbox'
        inbox.mkdir(exist_ok=True)
        return obs.Collector(dict(target='floci', single_instance=True, endpoint='http://127.0.0.1:4566',
                                  bind_address='127.0.0.1', bind_port=19090, alb_connect_ip='127.0.0.1',
                                  asg='test-asg', alb='test-alb', controller='test-floci', region='ap-south-1',
                                  state_directory=str(root/'state'), event_inbox=str(inbox)), transport or FakeTransport())

    def test_private_configuration_and_mutation_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=self.collector(Path(tmp))
            for changes in [{'target':'aws'}, {'single_instance':False}, {'bind_address':'0.0.0.0'},
                            {'endpoint':'https://ec2.amazonaws.com'}, {'bind_address':'::'}, {'bind_port':80}]:
                with self.subTest(changes=changes), self.assertRaises(ValueError):
                    obs.configuration(dict(c.c, **changes))
            with self.assertRaises(ValueError):
                obs.Transport(c.c).api('autoscaling','resume-processes')

    def test_metrics_sanitization_and_bounds(self):
        parsed=obs.application_metrics(METRICS)
        self.assertIn('scope="single_instance"',parsed[0])
        self.assertTrue(all(x.startswith('floci_deploylab_') for x in parsed))
        for text in [METRICS+'process_open_fds{secret="bad"} 1\n',
                     METRICS+'http_requests_total{method="GET",route="/secret?token=x",status="200"} 1\n',
                     METRICS+'process_open_fds NaN\n',METRICS*501,'garbage']:
            with self.subTest(text=text[:40]), self.assertRaises(ValueError):obs.application_metrics(text)

    def test_collection_and_staleness_remove_cached_application_samples(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=self.collector(Path(tmp));c.collect(100)
            self.assertIn('floci_observer_ready 1',c.metrics(101))
            self.assertIn('floci_deploylab_http_requests_total',c.metrics(101))
            stale=c.metrics(161)
            self.assertIn('floci_observer_ready 0',stale)
            self.assertNotIn('floci_deploylab_http_requests_total',stale)
            self.assertIn('floci_observer_healthy_targets NaN',stale)

    def test_api_failure_and_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=self.collector(Path(tmp));c.collect(100)
            with patch.object(c.transport,'discovery',side_effect=ValueError('PRIVATE_ERROR')):c.collect(110)
            metrics=c.metrics(111)
            self.assertIn('component="api"} 0',metrics)
            self.assertNotIn('PRIVATE_ERROR',metrics)
            self.assertNotIn('floci_deploylab_http_requests_total',metrics)
            c.collect(120);self.assertIn('component="api"} 1',c.metrics(121))

    def test_http_failure_and_log_failure_are_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=self.collector(Path(tmp))
            with patch.object(c.transport,'get',side_effect=OSError()),patch.object(c.transport,'log',side_effect=OSError()):c.collect(100)
            metrics=c.metrics(100)
            self.assertIn('component="api"} 1',metrics)
            self.assertIn('component="application"} 0',metrics)
            self.assertIn('component="logs"} 0',metrics)

    def test_multiple_instances_disable_alb_application_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=self.collector(Path(tmp));group,targets,host,port=c.transport.discovery()
            group['DesiredCapacity']=2;group['Instances'].append({'InstanceId':'i-87654321','LifecycleState':'InService'})
            with patch.object(c.transport,'discovery',return_value=(group,targets,host,port)),patch.object(c.transport,'get') as get:
                c.collect(100);get.assert_not_called()
            self.assertIn('floci_observer_scope_valid 0',c.metrics(100))

    def test_incremental_cursor_recovery_and_sanitization(self):
        with tempfile.TemporaryDirectory() as tmp:
            spool=obs.Spool(tmp);spool.ingest('one',reply(ROW));offset=spool.offset('one')
            self.assertEqual(offset,len(ROW));spool=obs.Spool(tmp)
            spool.ingest('one',reply(ROW,offset=offset))
            contents=b''.join(p.read_bytes() for p in spool.logs.glob('*.jsonl'))
            self.assertNotIn(b'NEVER_EXPORT',contents);self.assertEqual(contents.count(b'http_request'),2)

    def test_crash_after_publish_does_not_duplicate_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            spool=obs.Spool(tmp)
            with patch.object(spool,'save',side_effect=OSError('disk')):
                with self.assertRaises(OSError):spool.ingest('one',reply(ROW))
            before={p.name:p.stat().st_mtime_ns for p in spool.logs.glob('*.jsonl')}
            recovered=obs.Spool(tmp);recovered.ingest('one',reply(ROW))
            self.assertEqual(before,{p.name:p.stat().st_mtime_ns for p in recovered.logs.glob('*.jsonl')})
            self.assertEqual(recovered.offset('one'),len(ROW))

    def test_partial_line_and_oversize_drop_reporting(self):
        with tempfile.TemporaryDirectory() as tmp:
            spool=obs.Spool(tmp);spool.ingest('one',reply(ROW[:-1]));self.assertEqual(spool.offset('one'),0)
            spool.ingest('one',reply(ROW));self.assertEqual(spool.offset('one'),len(ROW))
            raw=b'x'*obs.CHUNK
            spool.ingest('two',reply(raw));self.assertEqual(spool.state['dropped_bytes'],len(raw))
            spool.ingest('two',reply(b'x\n'+ROW,offset=len(raw)))
            self.assertEqual(spool.state['dropped_bytes'],len(raw)+2)

    def test_inode_change_truncation_and_replacement_gaps(self):
        with tempfile.TemporaryDirectory() as tmp:
            spool=obs.Spool(tmp);spool.ingest('one',reply(ROW))
            spool.ingest('one',reply(ROW,identity='1:2'));self.assertEqual(spool.state['gaps'],1)
            spool.ingest('one',reply(b'',identity='1:2'));self.assertEqual(spool.state['gaps'],2)
            spool.ingest('two',reply(ROW));spool.retire({'two'});self.assertEqual(spool.state['gaps'],3)
            spool.retire({'two'});self.assertEqual(spool.state['gaps'],3)

    def test_rotation_and_corrupt_cursor_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            spool=obs.Spool(tmp,max_files=1);spool.ingest('one',reply(ROW));spool.ingest('one',reply(ROW,offset=len(ROW)))
            self.assertEqual(len(list(spool.logs.glob('*.jsonl'))),1)
            self.assertEqual(spool.state['evicted_batches'],1)
            spool.path.write_text('{broken')
            with self.assertRaises(ValueError):obs.Spool(tmp)

    def test_rotation_age_and_size_limits(self):
        for options in [{'max_bytes':1},{'max_age':-1}]:
            with self.subTest(options=options), tempfile.TemporaryDirectory() as tmp:
                spool=obs.Spool(tmp,**options);spool.ingest('one',reply(ROW))
                self.assertEqual(list(spool.logs.glob('*.jsonl')),[])
                self.assertEqual(spool.state['evicted_batches'],1)

    def test_guest_ownership_violation_never_executes_reader(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=self.collector(Path(tmp));transport=obs.Transport(c.c)
            control={'Config':{'Env':['FLOCI_NETWORK_SECURITY_GROUP_ENFORCEMENT_ENABLED=true']}}
            guest={'Config':{'Labels':{'io.floci.resource-id':'i-87654321'},'User':'10001:10001'}}
            with patch.object(transport,'command',side_effect=[[control],{'ID':'container'},[guest]]) as command:
                with self.assertRaises(ValueError):transport.log('i-12345678',{})
                self.assertEqual(command.call_count,3)

    def test_invalid_source_payload_and_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            spool=obs.Spool(tmp)
            for bad in [reply(ROW,offset=1),dict(reply(ROW),size=1),dict(reply(ROW),identity='bad')]:
                with self.assertRaises(ValueError):spool.ingest('one',bad)
            link=Path(tmp)/'link';link.symlink_to(spool.path)
            with self.assertRaises(OSError):events.read_owned(link)

    def test_idle_controller_is_not_a_stale_collector(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=self.collector(Path(tmp));events.store(c.c['event_inbox'],event(),now=100)
            c.collect(100);c.collect(10000)
            metrics=c.metrics(10000)
            self.assertIn('floci_observer_deployment_active 0',metrics)
            self.assertIn('floci_observer_deployment_failed 0',metrics)
            self.assertIn('component="events"} 1',metrics)

    def test_controller_event_failure_deadline_and_invalid_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=self.collector(Path(tmp));events.store(c.c['event_inbox'],event('started','apply'),now=100)
            c.collect(100);self.assertIn('floci_observer_deployment_active 1',c.metrics(100))
            events.store(c.c['event_inbox'],event('failed','apply',110),now=110)
            c.collect(110);self.assertIn('floci_observer_deployment_failed 1',c.metrics(110))
            (Path(c.c['event_inbox'])/'invalid.jsonl').write_text('secret')
            c.collect(120);self.assertIn('component="events"} 0',c.metrics(120))
            self.assertNotIn('secret',c.metrics(120))

    def test_writable_event_file_rejected_and_private_state_stays_outside_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=self.collector(Path(tmp));key=events.store(c.c['event_inbox'],event(),now=100)
            (Path(c.c['event_inbox'])/(key+'.jsonl')).chmod(0o666)
            c.collect(100);self.assertIn('component="events"} 0',c.metrics(100))
            bad=dict(c.c,state_directory=str(Path(__file__).resolve().parents[1]/'state'))
            with self.assertRaises(ValueError):obs.configuration(bad)

    def test_events_reject_sensitive_malformed_and_future_fields(self):
        for bad in [dict(event(),token='NEVER_EXPORT'),dict(event(),time=float('nan')),
                    dict(event(),time=1000),dict(event(),deadline=10000),dict(event(),run='../escape')]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):events.validate(bad,100)

    def test_event_idempotency_bound_and_permissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            first=events.store(tmp,event(),100);self.assertEqual(first,events.store(tmp,event(),100))
            self.assertEqual(len(list(Path(tmp).glob('*.jsonl'))),1)
            with patch.object(events,'LIMIT',1),self.assertRaises(ValueError):events.store(tmp,event(clock=101),101)
            self.assertEqual((Path(tmp)/(first+'.jsonl')).stat().st_mode&0o777,0o640)

    def test_ssh_requires_exact_ack_and_retains_failed_outbox(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);key=events.store(root,event());config=root/'ssh-config';config.touch(mode=0o600)
            result=type('Result',(),dict(returncode=0,stdout=b'wrong',stderr=b''))()
            with patch.object(events.subprocess,'run',return_value=result) as run:
                with self.assertRaises(ValueError):events.deliver(root,config,'event-inbox')
                self.assertEqual(run.call_args.args[0][-1],'floci-event')
                self.assertNotIn('NEVER_EXPORT',str(run.call_args))
                result.stdout=key.encode();events.deliver(root,config,'event-inbox')
            self.assertFalse(list(root.glob('*.jsonl')))

    def test_receiver_forced_command_and_hook_failure_is_nonfatal(self):
        with patch.dict(events.os.environ,{'SSH_ORIGINAL_COMMAND':'arbitrary'},clear=True):
            with self.assertRaises(ValueError):events.receive('/unused')
        self.assertTrue(events.record({},'invalid','invalid','invalid','invalid','invalid'))
        with patch.object(events,'store',side_effect=OSError()),patch('sys.stderr',new=io.StringIO()) as err:
            self.assertFalse(events.record({'observability_events_outbox':'/tmp/unused'},'100-1','A','a'*40,'plan','started'))
            self.assertNotIn('Traceback',err.getvalue())

    def test_controller_hook_integration_retains_failed_lease_and_sanitizes(self):
        spec=importlib.util.spec_from_file_location('deploy_observer_test',Path(__file__).with_name('floci-private-deploy.py'))
        deploy=importlib.util.module_from_spec(spec);spec.loader.exec_module(deploy)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);workspace=root/'work';workspace.mkdir(mode=0o700)
            config=root/'controller.json';config.touch(mode=0o600)
            config.write_text(json.dumps({'target':'floci','read_only_ssh_authorized':True,
                'key':'aws-iac-platform/dev/terraform.tfstate','bucket':'test','lock_table':'test',
                'workspace':str(workspace),'releases':{'A':{}},'observability_events_outbox':str(root/'outbox')}))
            args=types.SimpleNamespace(config=str(config),run='100-1',release='A',stage='plan',authorize_maintenance=True,ci_run='1')
            with patch.object(deploy,'check_bundle',return_value=(root,{})),patch.object(deploy,'verify_hosted_ci'),\
                 patch.object(deploy.subprocess,'check_output',side_effect=['a'*40,b'']),patch.object(deploy,'Deployment') as deployment:
                deployment.return_value.initialize.side_effect=ValueError('NEVER_EXPORT')
                with self.assertRaises(ValueError):deploy.execute(args)
            self.assertTrue((workspace/'active.json').exists())
            rows=[json.loads(p.read_text()) for p in (root/'outbox').glob('*.jsonl')]
            self.assertEqual({x['status'] for x in rows},{'started','failed'})
            self.assertNotIn('NEVER_EXPORT',json.dumps(rows))

    def test_health_gate_precedes_aws_and_credentials_are_fixed(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=self.collector(Path(tmp));transport=obs.Transport(c.c)
            with patch.object(transport,'get',return_value=(200,b'{"status":"UP","version":"wrong"}')),patch.object(transport,'api') as api:
                with self.assertRaises(ValueError):transport.discovery()
                api.assert_not_called()
            self.assertEqual(transport.env['AWS_ACCESS_KEY_ID'],'test')
            self.assertNotIn('AWS_PROFILE',transport.env)

    def test_http_metrics_failure_does_not_invent_readiness_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            c=self.collector(Path(tmp))
            with patch.object(c.transport,'get',side_effect=[(200,b'{"status":"ready"}'),(503,b'error')]):c.collect(100)
            self.assertIn('floci_observer_ready 1',c.metrics(100))
            self.assertIn('component="application"} 0',c.metrics(100))

    def test_ssh_nonzero_exit_never_accepts_an_ack(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);key=events.store(root,event());config=root/'ssh-config';config.touch(mode=0o600)
            result=types.SimpleNamespace(returncode=255,stdout=key.encode())
            with patch.object(events.subprocess,'run',return_value=result),self.assertRaises(ValueError):events.deliver(root,config,'event-inbox')
            self.assertTrue((root/(key+'.jsonl')).exists())

    def test_assets_are_additive_and_have_no_idle_controller_alert(self):
        import yaml
        assets=Path(__file__).resolve().parents[1]/'observability/floci'
        dashboard=json.loads((assets/'grafana-dashboard.json').read_text())
        self.assertEqual(dashboard['uid'],'floci-deploylab')
        self.assertTrue(any(p['type']=='logs' for p in dashboard['panels']))
        rules=yaml.safe_load((assets/'grafana-alerts.yaml').read_text())['groups'][0]['rules']
        for rule in rules:
            self.assertEqual(rule['data'][0]['datasourceUid'],'__PROMETHEUS_UID__')
            self.assertNotIn('last_event_timestamp',rule['data'][0]['model']['expr'])
        scrape=yaml.safe_load((assets/'prometheus-scrape.yml').read_text())
        self.assertEqual(len(scrape['scrape_configs']),1)
        for name in ['hermes-firewall.nft.tmpl','athena-firewall.nft.tmpl']:
            text=(assets/name).read_text()
            self.assertIn('meta nfproto ipv6',text)
            self.assertNotIn('flush ruleset',text.replace('Never flush rules',''))
        self.assertIn('loki.write.athena.receiver',(assets/'alloy.fragment.alloy').read_text())


if __name__ == '__main__':
    unittest.main()
