from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def test_inventory_is_filtered_and_uses_ssm():
    inventory = yaml.safe_load((ROOT / "inventory/aws_ec2.yml").read_text())
    assert inventory["plugin"] == "amazon.aws.aws_ec2"
    assert inventory["filters"]["instance-state-name"] == "running"
    assert inventory["filters"]["tag:Project"] == "aws-iac-platform"
    assert "tag:Environment" in inventory["filters"]
    assert "amazon.aws.aws_ssm" in inventory["compose"]["ansible_connection"]


def test_bootstrap_and_controller_share_roles():
    bootstrap = yaml.safe_load((ROOT / "playbooks/bootstrap.yml").read_text())[0]
    deploy = yaml.safe_load((ROOT / "playbooks/deploy.yml").read_text())[0]
    assert bootstrap["roles"] == deploy["roles"] == ["base", "docker", "application"]


def test_secret_and_checksum_contract():
    tasks = yaml.safe_load((ROOT / "roles/application/tasks/main.yml").read_text())
    serialized = str(tasks).lower()
    assert "no_log" in serialized
    assert "aws secretsmanager get-secret-value" in serialized
    assert "password" in serialized


def test_artifact_publication_and_secret_safety_contract():
    user_data = (ROOT.parent / "modules/compute/user_data.sh.tftpl").read_text()
    compute_vars = (ROOT.parent / "modules/compute/variables.tf").read_text()
    publish = (ROOT.parent / "scripts/publish-ansible-artifact.sh").read_text()
    assert "sha256sum --check --status" in user_data
    assert "releases/ansible/v" in publish
    assert "ansible_artifact_sha256" in compute_vars
    assert "s3:GetObject" in (ROOT.parent / "modules/iam/main.tf").read_text()
    assert "PutObject" not in (ROOT.parent / "modules/iam/main.tf").read_text()
