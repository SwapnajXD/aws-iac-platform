#!/usr/bin/env python3
"""Evaluate only the canonical overdue expression using private Prometheus GETs.

Uses constant input vectors, optionally through existing SSH. Creates no metrics,
alert rules, or notifications. Existing credentials/configuration are not modified.
"""
import argparse
import json
from pathlib import Path
import subprocess
from urllib.parse import urlsplit
import yaml

ROOT = Path(__file__).resolve().parents[1]
ACTIVE = 'floci_observer_deployment_active'
DEADLINE = 'floci_observer_deployment_deadline_timestamp_seconds'
CASES = (
    ('healthy-idle', {ACTIVE: 0, DEADLINE: 0}, [0]),
    ('active-within-deadline', {ACTIVE: 1, DEADLINE: 900}, [0]),
    ('active-overdue', {ACTIVE: 1, DEADLINE: 300}, [1]),
    ('missing-active', {DEADLINE: 300}, []),
    ('missing-deadline', {ACTIVE: 1}, []),
    ('missing-both', {}, []),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prometheus-url', required=True, help='Explicit private HTTP endpoint on port 9090')
    parser.add_argument('--ssh-host', help='Existing trusted SSH alias for GET query transport')
    args = parser.parse_args()
    rules = yaml.safe_load((ROOT/'observability/floci/grafana-alerts.yaml').read_text())['groups'][0]['rules']
    matches = [r for r in rules if r['uid'] == 'floci-deployment-overdue']
    assert len(matches) == 1
    rule = matches[0]
    assert rule['noDataState'] == 'NoData' and rule['execErrState'] == 'Error'
    expression = rule['data'][0]['model']['expr']
    import ipaddress
    import re
    url = urlsplit(args.prometheus_url)
    assert url.scheme == 'http' and url.port == 9090 and url.path in ('', '/')
    assert not url.username and not url.password and not url.query and not url.fragment
    address = ipaddress.ip_address(url.hostname)
    assert not address.is_unspecified and not address.is_multicast
    assert address.is_private or address in ipaddress.ip_network('100.64.0.0/10')
    if args.ssh_host:
        assert re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,100}', args.ssh_host)
    queries = []
    for name, series, expected in CASES:
        query = expression
        for metric in (ACTIVE, DEADLINE):
            vector = ('label_replace(vector('+str(series[metric])+'),"job","floci_deploylab","","")'
                      if metric in series else '(vector(0) unless on() vector(0))')
            selector = metric+'{job="floci_deploylab"}'
            assert selector in query
            query = query.replace(selector, vector)
        queries.append(dict(name=name, query=query, expected=expected))
    program = '''import json,urllib.request,urllib.parse
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
for case in CASES:
 url=BASE+'/api/v1/query?'+urllib.parse.urlencode({'query':case['query'],'time':'600'})
 with opener.open(url,timeout=15) as response:
  raw=response.read(1048577);assert len(raw)<=1048576
 result=json.loads(raw);assert result['status']=='success'
 values=[float(x['value'][1]) for x in result['data']['result']]
 assert values==case['expected'],case['name']+': '+repr(values)
 print('PASS '+case['name'],flush=True)
'''.replace('CASES', repr(queries)).replace('BASE', repr(args.prometheus_url.rstrip('/')))
    if args.ssh_host:
        argv = ['ssh', '-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=yes',
                '-o', 'ConnectTimeout=8', args.ssh_host, 'python3', '-B', '-']
    else:
        import sys
        argv = [sys.executable, '-B', '-']
    subprocess.run(argv, input=program.encode(), check=True, timeout=120)
    print('PASS six canonical-expression cases; required missing inputs retain NoData')


if __name__ == '__main__':
    main()
