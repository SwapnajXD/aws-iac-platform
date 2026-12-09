variable "name" {
  description = "Environment-specific prefix for monitoring resources."
  type        = string
}

variable "project_name" {
  description = "Project tag value used for resource identification."
  type        = string
}

variable "environment" {
  description = "Environment tag and cost-allocation filter value."
  type        = string
  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}

variable "aws_region" {
  description = "AWS region used by dashboard widgets."
  type        = string
}

variable "metric_namespace" {
  description = "CloudWatch Agent and bootstrap metrics namespace used by the optional dashboard widget."
  type        = string
  default     = "AwsIacPlatform"
}

variable "asg_name" {
  description = "Name of the application Auto Scaling Group."
  type        = string
}

variable "alb_arn_suffix" {
  description = "ARN suffix dimension of the application load balancer."
  type        = string
}

variable "target_group_arn_suffix" {
  description = "ARN suffix dimension of the blue application target group."
  type        = string
}

variable "desired_capacity" {
  description = "Desired ASG capacity used as the minimum healthy-capacity alarm threshold."
  type        = number
  validation {
    condition     = var.desired_capacity >= 0 && floor(var.desired_capacity) == var.desired_capacity
    error_message = "desired_capacity must be a non-negative whole number."
  }
}

variable "enable_alarms" {
  description = "Create CloudWatch alarms. Alarms can incur AWS charges."
  type        = bool
  default     = false
}

variable "enable_dashboard" {
  description = "Create the native CloudWatch operations dashboard."
  type        = bool
  default     = false
}

variable "enable_alarm_notifications" {
  description = "Create an SNS topic and email subscriptions for alarm state changes."
  type        = bool
  default     = false
  validation {
    condition     = !var.enable_alarm_notifications || (var.enable_alarms && length(var.alarm_notification_emails) > 0)
    error_message = "Enable alarms and provide email recipients when alarm notifications are enabled."
  }
}

variable "alarm_notification_emails" {
  description = "Email addresses for optional SNS alarm notifications; recipients must confirm their subscriptions."
  type        = list(string)
  default     = []
  validation {
    condition     = alltrue([for address in var.alarm_notification_emails : can(regex("^[^ @]+@[^ @]+\\.[^ @]+$", address))])
    error_message = "alarm_notification_emails must contain valid email addresses."
  }
}

variable "alarm_period_seconds" {
  description = "Evaluation period for CloudWatch alarms. One-minute periods may incur higher charges than five-minute periods."
  type        = number
  default     = 300
  validation {
    condition     = contains([60, 300], var.alarm_period_seconds)
    error_message = "alarm_period_seconds must be 60 or 300 seconds."
  }
}

variable "alarm_evaluation_periods" {
  description = "Consecutive periods required to change alarm state."
  type        = number
  default     = 2
  validation {
    condition     = var.alarm_evaluation_periods >= 1 && var.alarm_evaluation_periods <= 5 && floor(var.alarm_evaluation_periods) == var.alarm_evaluation_periods
    error_message = "alarm_evaluation_periods must be a whole number from 1 through 5."
  }
}

variable "cpu_threshold_percent" {
  description = "Average EC2 CPU utilization threshold percentage."
  type        = number
  default     = 80
  validation {
    condition     = var.cpu_threshold_percent > 0 && var.cpu_threshold_percent <= 100
    error_message = "cpu_threshold_percent must be greater than zero and no more than 100."
  }
}

variable "target_latency_threshold_seconds" {
  description = "Blue target group p95 latency alarm threshold in seconds."
  type        = number
  default     = 2
  validation {
    condition     = var.target_latency_threshold_seconds > 0
    error_message = "target_latency_threshold_seconds must be greater than zero."
  }
}

variable "unhealthy_target_threshold" {
  description = "Unhealthy target count that changes the ALB target health alarm to ALARM."
  type        = number
  default     = 1
  validation {
    condition     = var.unhealthy_target_threshold >= 1 && floor(var.unhealthy_target_threshold) == var.unhealthy_target_threshold
    error_message = "unhealthy_target_threshold must be a positive whole number."
  }
}

variable "http_5xx_threshold_count" {
  description = "HTTP 5xx response count threshold for each alarm period."
  type        = number
  default     = 5
  validation {
    condition     = var.http_5xx_threshold_count >= 1 && floor(var.http_5xx_threshold_count) == var.http_5xx_threshold_count
    error_message = "http_5xx_threshold_count must be a positive whole number."
  }
}

variable "enable_budget" {
  description = "Create an AWS Budgets monthly environment cost alert. This is an alert and does not cap spending."
  type        = bool
  default     = false
  validation {
    condition     = !var.enable_budget || length(var.budget_email_addresses) > 0
    error_message = "Budget email recipients are required when the AWS Budget is enabled."
  }
}

variable "monthly_budget_amount" {
  description = "Monthly environment budget alert threshold in USD; alerts do not enforce spending limits."
  type        = number
  default     = 100
  validation {
    condition     = var.monthly_budget_amount > 0
    error_message = "monthly_budget_amount must be greater than zero."
  }
}

variable "budget_threshold_percentages" {
  description = "Budget actual spend percentages that trigger email alerts."
  type        = list(number)
  default     = [80, 100]
  validation {
    condition     = length(var.budget_threshold_percentages) > 0 && alltrue([for threshold in var.budget_threshold_percentages : threshold > 0 && threshold <= 1000])
    error_message = "budget_threshold_percentages values must be greater than zero and at most 1000."
  }
}

variable "budget_email_addresses" {
  description = "Email recipients for optional AWS Budget alerts."
  type        = list(string)
  default     = []
  validation {
    condition     = alltrue([for address in var.budget_email_addresses : can(regex("^[^ @]+@[^ @]+\\.[^ @]+$", address))])
    error_message = "budget_email_addresses must contain valid email addresses."
  }
}

variable "tags" {
  description = "Required Project, Environment, and ManagedBy cost allocation tags."
  type        = map(string)
  validation {
    condition     = alltrue([for key in ["Project", "Environment", "ManagedBy"] : contains(keys(var.tags), key)]) && var.tags["ManagedBy"] == "terraform"
    error_message = "tags must include Project, Environment, and ManagedBy = terraform."
  }
}
