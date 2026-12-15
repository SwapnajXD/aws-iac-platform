#!/usr/bin/env python3
"""Plan-only tests of actual security-module rules with the computed ALB ID materialized.

Terraform 1.10 cannot supply a mocked resource ID at plan time. The temporary
fixture replaces only that computed reference; production files are untouched.
The exact ALB ingress reference is required before substitution and asserted in
planned rules, so removal/rewiring fails. All provider operations remain mocked.
"""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--plugin-dir', required=True, type=Path, help='existing provider directory/cache; no provider download')
args = parser.parse_args()
with tempfile.TemporaryDirectory(prefix='floci-alb-rules-') as directory:
    directory = Path(directory)
    for source in (ROOT / 'modules/security').glob('*.tf'):
        shutil.copy2(source, directory / source.name)
    source = (directory / 'main.tf').read_text()
    if source.count('aws_security_group.alb.id') != 1:
        raise SystemExit('Expected the unchanged single ALB security-group reference')
    (directory / 'main.tf').write_text(source.replace('aws_security_group.alb.id', '"sg-mocked-alb"'))
    (directory / 'tests').mkdir()
    shutil.copy2(ROOT / 'scripts/fixtures/floci_alb.tftest.hcl', directory / 'tests/floci_alb.tftest.hcl')
    shutil.copy2(ROOT / 'environments/dev/.terraform.lock.hcl', directory / '.terraform.lock.hcl')
    environment = dict(os.environ, TF_DATA_DIR=str(directory / 'terraform-data'), CHECKPOINT_DISABLE='1')
    initialized = subprocess.run(['terraform', '-chdir=' + str(directory), 'init', '-backend=false', '-input=false',
                                  '-lockfile=readonly', '-plugin-dir=' + str(args.plugin_dir.resolve())], capture_output=True, text=True, env=environment)
    if initialized.returncode:
        raise SystemExit(initialized.stdout + initialized.stderr)
    result = subprocess.run(['terraform', '-chdir=' + str(directory), 'test', '-filter=tests/floci_alb.tftest.hcl', '-no-color'], env=environment)
    raise SystemExit(result.returncode)
