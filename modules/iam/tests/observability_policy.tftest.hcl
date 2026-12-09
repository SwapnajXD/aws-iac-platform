mock_provider "aws" {}

override_resource {
  target = aws_cloudwatch_log_group.app
  values = {
    arn = "arn:aws:logs:ap-south-1:123456789012:log-group:/aws/ec2/project/dev/app"
  }
  override_during = plan
}

override_resource {
  target = aws_cloudwatch_log_group.bootstrap
  values = {
    arn = "arn:aws:logs:ap-south-1:123456789012:log-group:/aws/ec2/project/dev/bootstrap"
  }
  override_during = plan
}

override_resource {
  target = aws_cloudwatch_log_group.deployment
  values = {
    arn = "arn:aws:logs:ap-south-1:123456789012:log-group:/aws/ec2/project/dev/deployment"
  }
  override_during = plan
}

run "limits_log_writes_to_managed_streams_and_namespace" {
  command = plan

  variables {
    name                      = "iam-test"
    app_log_group_name        = "/aws/ec2/project/dev/app"
    bootstrap_log_group_name  = "/aws/ec2/project/dev/bootstrap"
    deployment_log_group_name = "/aws/ec2/project/dev/deployment"
    enable_cloudwatch_logs    = true
    metric_namespace          = "AwsIacPlatform"
    tags = {
      Project     = "aws-iac-platform"
      Environment = "dev"
      ManagedBy   = "terraform"
    }
  }

  assert {
    condition = (contains(flatten([for statement in jsondecode(aws_iam_role_policy.observability.policy).Statement : statement.Action]), "logs:PutLogEvents") &&
    alltrue([for resource in flatten([for statement in jsondecode(aws_iam_role_policy.observability.policy).Statement : statement.Resource if contains(statement.Action, "logs:PutLogEvents")]) : endswith(resource, ":log-stream:*")]))
    error_message = "Log writes must be restricted to explicit streams in Terraform-managed groups."
  }

  assert {
    condition     = alltrue([for statement in jsondecode(aws_iam_role_policy.observability.policy).Statement : !contains(statement.Action, "logs:CreateLogGroup")])
    error_message = "The instance role must not create log groups or change Terraform-owned retention."
  }

  assert {
    condition     = anytrue([for statement in jsondecode(aws_iam_role_policy.observability.policy).Statement : contains(statement.Action, "cloudwatch:PutMetricData") && statement.Condition.StringEquals["cloudwatch:namespace"] == "AwsIacPlatform"])
    error_message = "Custom metrics must be restricted to the configured namespace."
  }
}

run "omits_log_permissions_when_shipping_is_disabled" {
  command = plan

  variables {
    name                      = "iam-test"
    app_log_group_name        = "/aws/ec2/project/dev/app"
    bootstrap_log_group_name  = "/aws/ec2/project/dev/bootstrap"
    deployment_log_group_name = "/aws/ec2/project/dev/deployment"
    enable_cloudwatch_logs    = false
    tags = {
      Project     = "aws-iac-platform"
      Environment = "dev"
      ManagedBy   = "terraform"
    }
  }

  assert {
    condition     = !contains(flatten([for statement in jsondecode(aws_iam_role_policy.observability.policy).Statement : statement.Action]), "logs:PutLogEvents")
    error_message = "The instance role must omit CloudWatch Logs writes when log shipping is disabled."
  }
}
