#!/usr/bin/env python3
"""Verify protected saved-plan metadata without printing plan contents."""
import argparse
import hashlib
import json
import os
import time
from pathlib import Path

p=argparse.ArgumentParser()
p.add_argument("metadata", type=Path)
p.add_argument("plan", type=Path)
p.add_argument("release", type=Path)
a=p.parse_args()
meta=json.loads(a.metadata.read_text())
expected={"commit":os.environ["GITHUB_SHA"],"environment":os.environ["DEPLOY_ENV"],"backend_identity":os.environ["EXPECTED_BACKEND_ID"],"manifest_key":os.environ["RELEASE_KEY"],"cost_review_reference":os.environ["COST_REVIEW_REFERENCE"]}
if any(meta.get(k)!=v for k,v in expected.items()):
    raise SystemExit("saved plan metadata mismatch")
if int(meta.get("expires_epoch",0)) < int(time.time()):
    raise SystemExit("saved plan is stale; create and review a new plan")
if hashlib.sha256(a.plan.read_bytes()).hexdigest()!=meta.get("plan_sha256"):
    raise SystemExit("saved plan checksum mismatch")
if hashlib.sha256(a.release.read_bytes()).hexdigest()!=meta.get("manifest_sha256"):
    raise SystemExit("release manifest checksum mismatch")
print("Saved plan integrity and metadata verified")
