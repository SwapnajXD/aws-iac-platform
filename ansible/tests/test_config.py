from pathlib import Path

from jinja2 import Environment
import yaml
import json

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
    assert all(token in serialized for token in ("aws", "secretsmanager", "get-secret-value"))
    assert "password" in serialized


def test_cloudwatch_configuration_is_opt_in_and_bounds_metrics():
    base = (ROOT / "roles/base/tasks/main.yml").read_text()
    agent = (ROOT / "roles/base/templates/cloudwatch-agent.json.j2").read_text()
    application = (ROOT / "roles/application/tasks/main.yml").read_text()
    assert "enable_cloudwatch_logs | bool or enable_host_metrics | bool" in base
    assert '"resources": ["/"]' in agent
    assert '"aggregation_dimensions": [["InstanceId"]]' in agent
    assert '"log_group_name": "{{ cloudwatch_bootstrap_log_group }}"' in agent
    assert '"log_group_name": "{{ cloudwatch_deployment_log_group }}"' in agent
    assert "awslogs-create-group" in application
    assert "no_log" in application


def test_cloudwatch_agent_template_renders_valid_json_for_both_options():
    template_text = (ROOT / "roles/base/templates/cloudwatch-agent.json.j2").read_text()
    environment = Environment()
    environment.filters["bool"] = bool
    template = environment.from_string(template_text)
    variables = {
        "aws_region": "ap-south-1",
        "metric_namespace": "AwsIacPlatform",
        "cloudwatch_bootstrap_log_group": "/aws/ec2/project/dev/bootstrap",
        "cloudwatch_deployment_log_group": "/aws/ec2/project/dev/deployment",
    }
    enabled = json.loads(template.render(**variables, enable_host_metrics=True, enable_cloudwatch_logs=True))
    assert enabled["metrics"]["aggregation_dimensions"] == [["InstanceId"]]
    assert enabled["metrics"]["metrics_collected"]["disk"]["resources"] == ["/"]
    assert len(enabled["logs"]["logs_collected"]["files"]["collect_list"]) == 2
    disabled = json.loads(template.render(**variables, enable_host_metrics=False, enable_cloudwatch_logs=False))
    assert "metrics" not in disabled and "logs" not in disabled


def test_deployment_event_contains_release_metadata_only():
    application = (ROOT / "roles/application/tasks/main.yml").read_text()
    assert "deployment=healthy" in application
    assert "source_commit={{ release_source_commit" in application
    assert "secret" not in application.split("Record sanitized release deployment event", 1)[1].lower()


def test_artifact_publication_and_secret_safety_contract():
    user_data = (ROOT.parent / "modules/compute/user_data.sh.tftpl").read_text()
    compute_vars = (ROOT.parent / "modules/compute/variables.tf").read_text()
    publish = (ROOT.parent / "scripts/publish-ansible-artifact.sh").read_text()
    assert "sha256sum --check --status" in user_data
    assert 'releases/ansible/${version}/ansible.tar.gz' in publish
    assert "ansible_artifact_sha256" in compute_vars
    assert "s3:GetObject" in (ROOT.parent / "modules/iam/main.tf").read_text()
    assert "PutObject" not in (ROOT.parent / "modules/iam/main.tf").read_text()


if __name__ == "__main__":
    checks = sorted(name for name, value in globals().items() if name.startswith("test_") and callable(value))
    for check in checks:
        globals()[check]()
    print(f"{len(checks)} Ansible configuration checks passed")
