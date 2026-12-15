mock_provider "aws" {
  mock_data "aws_availability_zones" {
    defaults = { names = ["ap-south-1a", "ap-south-1b"] }
  }
}

# Isolate root input guards; compute behavior is covered by its dedicated tests
# and the saved persistent-dev plan verifies the real root-to-module wiring.
override_module {
  target  = module.compute
  outputs = { asg_name = "mock-asg" }
}

variables {
  target     = "floci"
  floci_mode = true
  ttl        = "2026-12-31"
}

run "empty_default_is_unchanged" {
  command = plan
  assert {
    condition     = length(var.floci_suspended_processes) == 0
    error_message = "Maintenance must be opt-in."
  }
}

run "accepts_all_nine_for_floci_dev" {
  command = plan
  variables {
    floci_suspended_processes = [
      "Launch", "Terminate", "AddToLoadBalancer", "AlarmNotification", "AZRebalance",
      "HealthCheck", "InstanceRefresh", "ReplaceUnhealthy", "ScheduledActions"
    ]
  }
}

run "rejects_aws_maintenance_override" {
  command = plan
  variables {
    target                    = "aws"
    floci_mode                = false
    floci_suspended_processes = ["Launch"]
    app_image                 = "123456789012.dkr.ecr.ap-south-1.amazonaws.com/demo@sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    release_source_commit     = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    ecr_registry              = "123456789012.dkr.ecr.ap-south-1.amazonaws.com"
    ecr_repository_arn        = "arn:aws:ecr:ap-south-1:123456789012:repository/demo"
    ansible_artifact_bucket   = "example-artifacts"
    ansible_artifact_key      = "releases/ansible/v1/ansible.tar.gz"
    ansible_artifact_sha256   = "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
  }
  expect_failures = [var.floci_suspended_processes]
}

run "rejects_disabled_floci_mode" {
  command = plan
  variables {
    floci_mode                = false
    floci_suspended_processes = ["Launch"]
  }
  expect_failures = [var.floci_suspended_processes]
}

run "rejects_unknown_process" {
  command = plan
  variables { floci_suspended_processes = ["Unknown"] }
  expect_failures = [var.floci_suspended_processes]
}
