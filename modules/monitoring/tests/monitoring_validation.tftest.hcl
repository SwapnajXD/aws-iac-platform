mock_provider "aws" {}

run "rejects_notifications_without_recipients" {
  command = plan

  variables {
    name                       = "monitor-test"
    project_name               = "aws-iac-platform"
    environment                = "dev"
    aws_region                 = "ap-south-1"
    asg_name                   = "app-asg"
    alb_arn_suffix             = "app/123"
    target_group_arn_suffix    = "targetgroup/blue/456"
    desired_capacity           = 1
    enable_alarm_notifications = true
    tags = {
      Project     = "aws-iac-platform"
      Environment = "dev"
      ManagedBy   = "terraform"
    }
  }

  expect_failures = [var.enable_alarm_notifications]
}

run "rejects_budget_without_recipients" {
  command = plan

  variables {
    name                    = "monitor-test"
    project_name            = "aws-iac-platform"
    environment             = "dev"
    aws_region              = "ap-south-1"
    asg_name                = "app-asg"
    alb_arn_suffix          = "app/123"
    target_group_arn_suffix = "targetgroup/blue/456"
    desired_capacity        = 1
    enable_budget           = true
    tags = {
      Project     = "aws-iac-platform"
      Environment = "dev"
      ManagedBy   = "terraform"
    }
  }

  expect_failures = [var.enable_budget]
}

run "configures_alarm_dashboard_budget_and_notifications" {
  command = plan

  variables {
    name                       = "monitor-test"
    project_name               = "aws-iac-platform"
    environment                = "dev"
    aws_region                 = "ap-south-1"
    asg_name                   = "app-asg"
    alb_arn_suffix             = "app/123"
    target_group_arn_suffix    = "targetgroup/blue/456"
    desired_capacity           = 1
    enable_alarms              = true
    enable_dashboard           = true
    enable_alarm_notifications = true
    alarm_notification_emails  = ["ops@example.invalid"]
    enable_budget              = true
    budget_email_addresses     = ["ops@example.invalid"]
    tags = {
      Project     = "aws-iac-platform"
      Environment = "dev"
      ManagedBy   = "terraform"
    }
  }

  assert {
    condition     = length(aws_cloudwatch_metric_alarm.cpu) == 1 && length(aws_cloudwatch_metric_alarm.status_check) == 1 && length(aws_cloudwatch_metric_alarm.target_5xx) == 1
    error_message = "Compute, status-check, and target 5xx alarms must be enabled together."
  }
  assert {
    condition     = length(aws_cloudwatch_dashboard.this) == 1 && length(aws_sns_topic.alarms) == 1 && length(aws_budgets_budget.environment) == 1
    error_message = "Optional dashboard, notification, and budget resources must follow their feature flags."
  }
}

run "rejects_unsupported_alarm_period" {
  command = plan

  variables {
    name                    = "monitor-test"
    project_name            = "aws-iac-platform"
    environment             = "dev"
    aws_region              = "ap-south-1"
    asg_name                = "app-asg"
    alb_arn_suffix          = "app/123"
    target_group_arn_suffix = "targetgroup/blue/456"
    desired_capacity        = 1
    alarm_period_seconds    = 120
    tags = {
      Project     = "aws-iac-platform"
      Environment = "dev"
      ManagedBy   = "terraform"
    }
  }

  expect_failures = [var.alarm_period_seconds]
}
