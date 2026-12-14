mock_provider "aws" {
  mock_data "aws_ssm_parameter" {
    defaults = {
      value = "ami-mocked-from-ssm"
    }
  }
}

run "explicit_ami_and_instance_hardening" {
  command = plan

  variables {
    name         = "compute-test"
    project_name = "aws-iac-platform"
    environment  = "test"
    aws_region   = "ap-south-1"
    ami_id       = "ami-0123456789abcdef0"
    app_environment = {
      APP_ENV            = "test"
      AWS_REGION         = "ap-south-1"
      ENABLE_EXPERIMENTS = "false"
      GIT_SHA            = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
      IMAGE_DIGEST       = "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
      PORT               = "80"
    }
    instance_profile_name = "mock-instance-profile"
    security_group_id     = "sg-mock"
    private_subnet_ids    = ["subnet-a", "subnet-b"]
    blue_target_group_arn = "mock-blue-target-group"
    min_size              = 1
    desired_capacity      = 1
    max_size              = 2
    tags = {
      Project     = "aws-iac-platform"
      Environment = "test"
      ManagedBy   = "terraform"
    }
  }

  assert {
    condition     = aws_launch_template.this.image_id == "ami-0123456789abcdef0"
    error_message = "The explicit AMI override must be used."
  }

  assert {
    condition     = aws_launch_template.this.metadata_options[0].http_tokens == "required"
    error_message = "The launch template must require IMDSv2."
  }

  assert {
    condition     = aws_launch_template.this.metadata_options[0].http_put_response_hop_limit == 1
    error_message = "The IMDS response hop limit must remain one so bridged containers cannot reach instance-profile credentials."
  }

  assert {
    condition = strcontains(
      base64decode(aws_launch_template.this.user_data),
      base64encode(jsonencode({
        app_environment = {
          APP_ENV            = "test"
          AWS_REGION         = "ap-south-1"
          ENABLE_EXPERIMENTS = "false"
          GIT_SHA            = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
          IMAGE_DIGEST       = "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
          PORT               = "80"
        }
      }))
    )
    error_message = "The immutable, non-secret application environment must be embedded in the AWS bootstrap data."
  }

  assert {
    condition     = tobool(aws_launch_template.this.network_interfaces[0].associate_public_ip_address) == false
    error_message = "Instances must not receive public IP addresses."
  }

  assert {
    condition     = tobool(aws_launch_template.this.block_device_mappings[0].ebs[0].encrypted) == true
    error_message = "The root EBS volume must be encrypted."
  }

  assert {
    condition     = contains(aws_autoscaling_group.this.enabled_metrics, "GroupInServiceInstances") && contains(aws_autoscaling_group.this.enabled_metrics, "GroupDesiredCapacity") && aws_autoscaling_group.this.metrics_granularity == "1Minute"
    error_message = "ASG capacity alarms require group metric collection at one-minute granularity."
  }
}

run "omits_unsupported_asg_metrics_in_floci" {
  command = plan

  variables {
    name                  = "compute-test"
    project_name          = "aws-iac-platform"
    environment           = "test"
    aws_region            = "ap-south-1"
    ami_id                = "ami-0123456789abcdef0"
    instance_profile_name = "mock-instance-profile"
    security_group_id     = "sg-mock"
    private_subnet_ids    = ["subnet-a", "subnet-b"]
    blue_target_group_arn = "mock-blue-target-group"
    min_size              = 1
    desired_capacity      = 1
    max_size              = 2
    floci_mode            = true
    tags = {
      Project     = "aws-iac-platform"
      Environment = "test"
      ManagedBy   = "terraform"
    }
  }

  assert {
    condition     = length(aws_autoscaling_group.this.enabled_metrics) == 0
    error_message = "Floci does not support ASG metrics collection."
  }
}

run "uses_ssm_ami_when_override_empty" {
  command = plan

  variables {
    name                  = "compute-test"
    project_name          = "aws-iac-platform"
    environment           = "test"
    aws_region            = "ap-south-1"
    ami_id                = ""
    instance_profile_name = "mock-instance-profile"
    security_group_id     = "sg-mock"
    private_subnet_ids    = ["subnet-a", "subnet-b"]
    blue_target_group_arn = "mock-blue-target-group"
    min_size              = 1
    desired_capacity      = 1
    max_size              = 2
    tags = {
      Project     = "aws-iac-platform"
      Environment = "test"
      ManagedBy   = "terraform"
    }
  }

  assert {
    condition     = aws_launch_template.this.image_id == "ami-mocked-from-ssm"
    error_message = "An empty AMI override must use the SSM parameter value."
  }
}

run "rejects_invalid_asg_capacity_relationship" {
  command = plan

  variables {
    name                  = "compute-test"
    project_name          = "aws-iac-platform"
    environment           = "test"
    aws_region            = "ap-south-1"
    ami_id                = "ami-0123456789abcdef0"
    instance_profile_name = "mock-instance-profile"
    security_group_id     = "sg-mock"
    private_subnet_ids    = ["subnet-a", "subnet-b"]
    blue_target_group_arn = "mock-blue-target-group"
    min_size              = 2
    desired_capacity      = 1
    max_size              = 3
    tags = {
      Project     = "aws-iac-platform"
      Environment = "test"
      ManagedBy   = "terraform"
    }
  }

  expect_failures = [var.max_size]
}
