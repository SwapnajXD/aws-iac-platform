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
    assert inventory["hostnames"] == ["instance-id"]
    assert inventory["compose"]["ansible_connection"] == "'amazon.aws.aws_ssm'"
    assert inventory["compose"]["ansible_aws_ssm_bucket_sse_mode"] == "'AES256'"
    assert "ansible_aws_ssm_bucket_name" not in inventory["compose"]
    group_vars = yaml.safe_load((ROOT / "inventory/group_vars/all.yml").read_text())
    assert "ANSIBLE_SSM_TRANSFER_BUCKET" in group_vars["ansible_aws_ssm_bucket_name"]
    assert group_vars["ansible_remote_tmp"].startswith("/tmp/")
    requirements = yaml.safe_load((ROOT / "requirements.yml").read_text())
    amazon_aws = next(item for item in requirements["collections"] if item["name"] == "amazon.aws")
    assert amazon_aws["version"] == "10.3.2"


def test_bootstrap_and_controller_share_roles():
    bootstrap = yaml.safe_load((ROOT / "playbooks/bootstrap.yml").read_text())[0]
    deploy = yaml.safe_load((ROOT / "playbooks/deploy.yml").read_text())[0]
    assert bootstrap["roles"] == deploy["roles"] == ["base", "docker", "application"]
    verify = yaml.safe_load((ROOT / "playbooks/verify.yml").read_text())[0]
    assert bootstrap["vars_files"] == deploy["vars_files"] == verify["vars_files"] == ["../group_vars/all.yml"]


def test_amazon_linux_bootstrap_preserves_curl_minimal():
    tasks = yaml.safe_load((ROOT / "roles/base/tasks/main.yml").read_text())
    packages = tasks[0]["ansible.builtin.dnf"]["name"]
    assert "curl-minimal" in packages
    assert "curl" not in packages


def test_unchanged_application_config_does_not_force_container_recreation():
    tasks = yaml.safe_load((ROOT / "roles/application/tasks/main.yml").read_text())
    container = next(task["community.docker.docker_container"] for task in tasks
                     if "community.docker.docker_container" in task)
    assert container["state"] == "started"
    assert not container.get("recreate", False)
    assert not container.get("restart", False)


def test_runtime_metadata_is_host_only_and_optional():
    tasks = yaml.safe_load((ROOT / "roles/application/tasks/discover_metadata.yml").read_text())
    application_tasks = yaml.safe_load((ROOT / "roles/application/tasks/main.yml").read_text())
    metadata_tasks = tasks[:]
    serialized = str(metadata_tasks)
    assert "169.254.169.254/latest/api/token" in serialized
    assert "169.254.169.254/latest/dynamic/instance-identity/document" in serialized
    assert "timeout" in serialized and "use_proxy" in serialized
    assert "follow_redirects" in serialized and "no_log" in serialized
    assert "failed_when" in serialized and "application_host_instance_id" in serialized
    assert "'network_mode': 'bridge'" in str(application_tasks)
    assert "'privileged': False" in str(application_tasks)
    assert "http_put_response_hop_limit = 1" in (ROOT.parent / "modules/compute/main.tf").read_text()


def test_verify_checks_deploylab_endpoints_and_release_metadata():
    verify = yaml.safe_load((ROOT / "playbooks/verify.yml").read_text())[0]
    serialized = str(verify)
    for path in ("/", "/healthz", "/readyz", "/version", "/api/runtime"):
        assert path in serialized
    for field in ("APP_VERSION", "GIT_SHA", "IMAGE_DIGEST", "APP_ENV"):
        assert field in serialized
    assert "application_version.json.gitSha" in serialized
    assert "application_version.json.imageDigest" in serialized
    assert "application_runtime.json.instanceId == (application_discovered_environment.EC2_INSTANCE_ID | default(none))" in serialized


def test_release_environment_is_shared_by_roots_and_workflow():
    for environment in ("dev", "staging", "prod"):
        main = (ROOT.parent / "environments" / environment / "main.tf").read_text()
        outputs = (ROOT.parent / "environments" / environment / "outputs.tf").read_text()
        assert 'APP_VERSION = "v0.0.0-sha.${var.release_source_commit}"' in main
        assert "IMAGE_DIGEST = split(\"@\", var.app_image)[1]" in main
        assert "app_environment           = local.application_environment" in main
        assert 'output "application_environment"' in outputs
    bootstrap = (ROOT.parent / "modules/compute/user_data.sh.tftpl").read_text()
    workflow = (ROOT.parent / ".github/workflows/terraform-deploy.yml").read_text()
    assert "app_environment_b64" in bootstrap
    assert "output -json application_environment" in workflow
    assert '"@$RUNNER_TEMP/application-environment.json"' in workflow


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
    assert all("initial_position" not in file_config for file_config in enabled["logs"]["logs_collected"]["files"]["collect_list"])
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
