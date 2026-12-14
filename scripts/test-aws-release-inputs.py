#!/usr/bin/env python3
"""Exercise actual root input validations in provider/backend-free temporary fixtures."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='aws-release-inputs-') as directory:
    for environment in ('dev', 'staging', 'prod'):
        fixture = Path(directory) / environment
        (fixture / 'tests').mkdir(parents=True)
        (fixture / 'variables.tf').write_text((ROOT / 'environments' / environment / 'variables.tf').read_text())
        defaults = '''
variables {
  target = "aws"
  floci_mode = false
  app_image = "123456789012.dkr.ecr.ap-south-1.amazonaws.com/demo@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  ecr_registry = "123456789012.dkr.ecr.ap-south-1.amazonaws.com"
  ecr_repository_arn = "arn:aws:ecr:ap-south-1:123456789012:repository/demo"
  ansible_artifact_bucket = "example-release-artifacts"
  ansible_artifact_key = "releases/ansible/v1/ansible.tar.gz"
  ansible_artifact_sha256 = "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
  release_source_commit = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
'''
        if environment == 'dev':
            defaults += '  ttl = "2026-12-31"\n'
        tests = defaults + '''}
run "valid_aws_release" { command = plan }
run "rejects_tagged_aws_image" {
  command = plan
  variables { app_image = "123456789012.dkr.ecr.ap-south-1.amazonaws.com/demo:stable" }
  expect_failures = [var.app_image]
}
run "rejects_missing_aws_commit" {
  command = plan
  variables { release_source_commit = "" }
  expect_failures = [var.release_source_commit]
}
run "rejects_malformed_aws_commit" {
  command = plan
  variables { release_source_commit = "bad" }
  expect_failures = [var.release_source_commit]
}
run "preserves_floci_tagged_default" {
  command = plan
  variables {
    target = "floci"
    floci_mode = true
    app_image = "nginx:1.27.5-alpine"
    ecr_registry = ""
    ecr_repository_arn = ""
    release_source_commit = ""
  }
}
'''
        (fixture / 'tests/release.tftest.hcl').write_text(tests)
        result = subprocess.run(['terraform', f'-chdir={fixture}', 'test', '-no-color'], capture_output=True, text=True)
        if result.returncode:
            print(result.stdout, result.stderr)
            raise SystemExit(result.returncode)
        print(f'{environment}: 5 provider/backend-free release input scenarios passed')
