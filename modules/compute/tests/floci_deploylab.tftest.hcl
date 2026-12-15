mock_provider "aws" {}

variables {
  name                  = "floci-deploylab-test"
  project_name          = "aws-iac-platform"
  environment           = "dev"
  aws_region            = "ap-south-1"
  floci_mode            = true
  floci_guest_verified  = true
  ami_id                = "ami-84540d98c8eeaee1c"
  instance_profile_name = "mock-profile"
  security_group_id     = "sg-mock"
  private_subnet_ids    = ["subnet-a", "subnet-b"]
  blue_target_group_arn = "mock-target-group"
  floci_deploylab = {
    ami_id        = "ami-84540d98c8eeaee1c"
    image_digest  = "ghcr.io/swapnajxd/deploylab@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    source_commit = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    version       = "v0.0.0-sha.aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    build_time    = "2026-12-15T00:00:00Z"
    architecture  = "amd64"
    image_id      = "sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
  }
  tags = {
    Project     = "aws-iac-platform"
    Environment = "dev"
    ManagedBy   = "terraform"
    TTL         = "2026-12-31"
  }
}

run "deploylab_guest_has_no_profile_and_uses_direct_nonroot_startup" {
  command = plan
  assert {
    condition     = length(aws_launch_template.this.iam_instance_profile) == 0
    error_message = "Application-as-guest must not receive an instance profile."
  }
  assert {
    condition     = strcontains(base64decode(aws_launch_template.this.user_data), "#!/usr/local/bin/python") && strcontains(base64decode(aws_launch_template.this.user_data), "'-m', 'deploylab'")
    error_message = "Custom AMI must use the non-root direct DeployLab adapter."
  }
  assert {
    condition     = aws_launch_template.this.metadata_options[0].http_tokens == "required" && aws_launch_template.this.metadata_options[0].http_put_response_hop_limit == 1 && aws_launch_template.this.network_interfaces[0].associate_public_ip_address == "false"
    error_message = "Existing launch-template metadata/private-placement controls must remain."
  }
  assert {
    condition     = aws_launch_template.this.image_id == var.floci_deploylab.ami_id
    error_message = "The launch template must select the deterministic release AMI."
  }
}

run "rejects_unconfirmed_guest_privileges" {
  command = plan
  variables { floci_guest_verified = false }
  expect_failures = [var.floci_deploylab]
}
run "rejects_non_dev" {
  command = plan
  variables { environment = "prod" }
  expect_failures = [var.floci_deploylab]
}
run "rejects_wrong_runtime" {
  command = plan
  variables { floci_mode = false }
  expect_failures = [var.floci_deploylab]
}
run "rejects_secret_access" {
  command = plan
  variables { secret_parameter_name = "not-allowed" }
  expect_failures = [var.floci_deploylab]
}
run "rejects_incompatible_readiness_path" {
  command = plan
  variables { app_health_path = "/unavailable" }
  expect_failures = [var.floci_deploylab]
}
run "rejects_arm_instance" {
  command = plan
  variables { instance_type = "t4g.micro" }
  expect_failures = [var.floci_deploylab]
}
run "rejects_incorrect_ami_mapping" {
  command = plan
  variables { ami_id = "ami-0abcdef1234567891" }
  expect_failures = [var.floci_deploylab]
}
run "nginx_path_keeps_instance_profile_and_original_bootstrap" {
  command = plan
  variables {
    floci_deploylab = null
    ami_id          = "ami-0abcdef1234567891"
  }
  assert {
    condition     = length(aws_launch_template.this.iam_instance_profile) == 1 && strcontains(base64decode(aws_launch_template.this.user_data), "Floci bootstrap: installing Nginx")
    error_message = "The existing Nginx path must remain available."
  }
}
run "aws_path_keeps_canonical_ansible_and_instance_profile" {
  command = plan
  variables {
    floci_deploylab = null
    floci_mode      = false
    ami_id          = "ami-0123456789abcdef0"
  }
  assert {
    condition     = length(aws_launch_template.this.iam_instance_profile) == 1 && strcontains(base64decode(aws_launch_template.this.user_data), "ansible-playbook playbooks/bootstrap.yml") && length(aws_autoscaling_group.this.enabled_metrics) == 8
    error_message = "AWS must retain canonical Ansible, its instance profile, and ASG metrics."
  }
}
