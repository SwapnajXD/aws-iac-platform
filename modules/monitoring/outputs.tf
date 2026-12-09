output "alarm_names" {
  description = "Names of environment alarms managed by this module."
  value = concat(
    aws_cloudwatch_metric_alarm.cpu[*].alarm_name,
    aws_cloudwatch_metric_alarm.status_check[*].alarm_name,
    aws_cloudwatch_metric_alarm.asg_capacity[*].alarm_name,
    aws_cloudwatch_metric_alarm.unhealthy_targets[*].alarm_name,
    aws_cloudwatch_metric_alarm.latency[*].alarm_name,
    aws_cloudwatch_metric_alarm.alb_5xx[*].alarm_name,
    aws_cloudwatch_metric_alarm.target_5xx[*].alarm_name
  )
}

output "dashboard_name" {
  description = "Name of the optional operations dashboard."
  value       = try(aws_cloudwatch_dashboard.this[0].dashboard_name, null)
}

output "alarm_topic_arn" {
  description = "ARN of the optional alarm SNS topic."
  value       = try(aws_sns_topic.alarms[0].arn, null)
}

output "budget_name" {
  description = "Name of the optional monthly cost budget."
  value       = try(aws_budgets_budget.environment[0].name, null)
}
