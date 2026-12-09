#!/usr/bin/env python3
"""Merge a protected environment's non-secret Terraform JSON inputs with one release."""
import argparse
import json
import os
import re
from pathlib import Path

p=argparse.ArgumentParser()
p.add_argument("environment_inputs", type=Path, help="JSON input file generated from protected GitHub variable")
p.add_argument("manifest", type=Path)
p.add_argument("output", type=Path)
p.add_argument("--environment", choices=["dev", "staging", "prod"], required=True)
p.add_argument("--region", required=True)
a=p.parse_args()
inputs=json.loads(a.environment_inputs.read_text())
release=json.loads(a.manifest.read_text())
if not isinstance(inputs,dict) or inputs.get("target") != "aws" or inputs.get("floci_mode") is not False:
    raise SystemExit("environment inputs must select target=aws and floci_mode=false")
if inputs.get("environment") != a.environment or inputs.get("aws_region") != a.region:
    raise SystemExit("environment inputs must match the selected environment and region")
for key in inputs:
    if key != "secret_arn" and re.search(r"password|token|credentials|secret[_-]?value", key, re.I):
        raise SystemExit(f"secret-bearing Terraform input is not allowed: {key}")
image=release["image_digest"]
registry,image_ref=image.split("/",1)
account=registry.split(".",1)[0]
region=registry.split(".ecr.",1)[1].split(".amazonaws.com",1)[0]
if region != a.region:
    raise SystemExit("ECR image region must match the selected environment region")
repository=image_ref.split("@",1)[0]
inputs.update({
    "app_image":image,
    "release_source_commit":release["source_commit"],
    "ecr_registry":registry,
    "ecr_repository_arn":f"arn:aws:ecr:{region}:{account}:repository/{repository}",
    "ansible_artifact_key":release["ansible_artifact_key"],
    "ansible_artifact_sha256":release["ansible_artifact_sha256"],
    "ansible_artifact_bucket":os.environ["ANSIBLE_ARTIFACT_BUCKET"],
})
a.output.write_text(json.dumps(inputs,sort_keys=True)+"\n")
