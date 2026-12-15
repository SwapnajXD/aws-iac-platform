mock_provider "aws" {}

variables {
  name                  = "floci-maintenance-test"
  project_name          = "aws-iac-platform"
  environment           = "dev"
  aws_region            = "ap-south-1"
  floci_mode            = true
  ami_id                = "ami-0abcdef1234567891"
  instance_profile_name = "mock-profile"
  security_group_id     = "sg-mock"
  private_subnet_ids    = ["subnet-a", "subnet-b"]
  blue_target_group_arn = "mock-target-group"
  tags = {
    Project     = "aws-iac-platform"
    Environment = "dev"
    ManagedBy   = "terraform"
  }
}

run "default_keeps_processes_enabled" {
  command = plan
  assert {
    condition     = length(aws_autoscaling_group.this.suspended_processes) == 0
    error_message = "Default ASG behavior must remain unchanged."
  }
}

run "retains_all_nine_without_changing_refresh" {
  command = plan
  variables {
    floci_suspended_processes = [
      "Launch", "Terminate", "AddToLoadBalancer", "AlarmNotification", "AZRebalance",
      "HealthCheck", "InstanceRefresh", "ReplaceUnhealthy", "ScheduledActions"
    ]
  }
  assert {
    condition     = aws_autoscaling_group.this.suspended_processes == var.floci_suspended_processes && length(aws_autoscaling_group.this.suspended_processes) == 9
    error_message = "The ASG must retain the full maintenance suspension set."
  }
  assert {
    condition     = aws_autoscaling_group.this.instance_refresh[0].strategy == "Rolling" && aws_autoscaling_group.this.instance_refresh[0].preferences[0].min_healthy_percentage == var.min_healthy_percentage && tonumber(aws_autoscaling_group.this.instance_refresh[0].preferences[0].instance_warmup) == var.health_check_grace_period
    error_message = "Maintenance suspensions must not alter the rolling refresh configuration."
  }
}

run "cleared_override_keeps_rolling_refresh" {
  command = plan
  variables { floci_suspended_processes = [] }
  assert {
    condition     = length(aws_autoscaling_group.this.suspended_processes) == 0 && aws_autoscaling_group.this.instance_refresh[0].strategy == "Rolling"
    error_message = "Clearing maintenance must enable processes and retain rolling refresh configuration."
  }
}

run "rejects_unknown_process" {
  command = plan
  variables { floci_suspended_processes = ["launch"] }
  expect_failures = [var.floci_suspended_processes]
}

run "rejects_aws_override" {
  command = plan
  variables {
    floci_mode                = false
    floci_suspended_processes = ["Launch"]
  }
  expect_failures = [var.floci_suspended_processes]
}

run "rejects_non_dev_override" {
  command = plan
  variables {
    environment               = "staging"
    floci_suspended_processes = ["Launch"]
  }
  expect_failures = [var.floci_suspended_processes]
}
