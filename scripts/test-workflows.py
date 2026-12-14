#!/usr/bin/env python3
import json
import os
import re
from pathlib import Path
import subprocess
import tempfile
import yaml

ROOT=Path(__file__).resolve().parents[1]
workflows={p.stem:yaml.safe_load(p.read_text()) for p in (ROOT/".github/workflows").glob("*.yml")}
assert {"pull-request","ansible-artifact","terraform-deploy"} <= workflows.keys()
for name,workflow in workflows.items():
    assert workflow.get("permissions",{}).get("contents")=="read", name
    for job_name,job in workflow.get("jobs",{}).items():
        for i,step in enumerate(job.get("steps",[])):
            assert "uses" not in step, f"{name} must not use an unverified action pin"
            assert "run" in step or "name" in step
            if "run" in step:
                subprocess.run(["bash", "-n"], input=step["run"], text=True, check=True)
                for index, match in enumerate(re.finditer(r"<<['\"]?PY['\"]?\n(.*?)\n\s*PY(?:\n|$)", step["run"], re.S)):
                    compile(match.group(1), f"{name}:{job_name}:{i}:python{index}", "exec")

def triggers(workflow):
    return workflow.get("on",workflow.get(True,{}))

pr=workflows["pull-request"]
assert "pull_request" in triggers(pr) and "id-token" not in pr["permissions"]
ansible_checks=next(step for step in pr["jobs"]["checks"]["steps"] if step.get("name")=="Ansible lint and syntax")
assert 'ANSIBLE_CONFIG="$PWD/ansible/ansible.cfg"' in ansible_checks["run"]
release=workflows["ansible-artifact"]
assert set(triggers(release)) == {"workflow_dispatch"} and release["permissions"].get("id-token")=="write"
plan=workflows["terraform-deploy"]
assert set(triggers(plan)) == {"workflow_dispatch"}
for job_name in ("plan", "apply"):
    steps = plan["jobs"][job_name]["steps"]
    oidc = next(step for step in steps if "assume-role-oidc.sh" in step.get("run", ""))
    assert oidc.get("working-directory", ".") == "."
    assert oidc["run"] == "source/.github/scripts/assume-role-oidc.sh"
    assert (ROOT / oidc["run"].removeprefix("source/")).is_file()
    installer = next(step for step in steps if "./scripts/install-terraform.sh" in step.get("run", ""))
    assert 'export PATH="$RUNNER_TEMP/terraform-bin:$PATH"' in installer["run"]
assert plan["concurrency"]["cancel-in-progress"] is False
assert plan["jobs"]["apply"]["needs"]=="plan"
assert plan["jobs"]["apply"]["environment"]=="${{ inputs.environment }}"
assert "review.tfplan" in json.dumps(plan)
assert "verify-plan-metadata.py" in json.dumps(plan)
assert "confirm_billable_changes" in triggers(plan)["workflow_dispatch"]["inputs"]
assert "cost_review_reference" in triggers(plan)["workflow_dispatch"]["inputs"]
assert "-lockfile=readonly" in json.dumps(plan)

with tempfile.TemporaryDirectory() as temp:
    directory=Path(temp)
    plan_file=directory/"plan"; plan_file.write_bytes(b"opaque saved plan")
    release_file=directory/"release.json"; release_file.write_text("{}")
    import hashlib,time
    metadata={"commit":"a"*40,"environment":"dev","backend_identity":"s3://state/key","manifest_key":"releases/manifests/v1/release.json","cost_review_reference":"COST-123","manifest_sha256":hashlib.sha256(release_file.read_bytes()).hexdigest(),"plan_sha256":hashlib.sha256(plan_file.read_bytes()).hexdigest(),"expires_epoch":int(time.time())+120}
    metadata_file=directory/"metadata.json"; metadata_file.write_text(json.dumps(metadata))
    env=dict(os.environ,GITHUB_SHA="a"*40,DEPLOY_ENV="dev",EXPECTED_BACKEND_ID="s3://state/key",RELEASE_KEY=metadata["manifest_key"],COST_REVIEW_REFERENCE="COST-123")
    verifier=ROOT/".github/scripts/verify-plan-metadata.py"
    subprocess.run([str(verifier),str(metadata_file),str(plan_file),str(release_file)],env=env,check=True,capture_output=True)
    metadata["expires_epoch"]=int(time.time())-1
    metadata_file.write_text(json.dumps(metadata))
    expired=subprocess.run([str(verifier),str(metadata_file),str(plan_file),str(release_file)],env=env,capture_output=True)
    assert expired.returncode != 0
print("Workflow configuration and saved-plan assertions passed")
