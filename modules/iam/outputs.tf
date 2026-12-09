output "instance_role_arn" {
  description = "ARN of the EC2 instance role."
  value       = aws_iam_role.instance.arn
}

output "instance_profile_name" {
  description = "Name of the EC2 instance profile."
  value       = aws_iam_instance_profile.instance.name
}


output "app_log_group_arn" {
  description = "ARN of the application log group."
  value       = aws_cloudwatch_log_group.app.arn
}

output "bootstrap_log_group_name" {
  description = "Name of the bootstrap log group."
  value       = aws_cloudwatch_log_group.bootstrap.name
}

output "deployment_log_group_name" {
  description = "Name of the deployment log group."
  value       = aws_cloudwatch_log_group.deployment.name
}

output "app_log_group_name" {
  description = "Name of the application log group."
  value       = aws_cloudwatch_log_group.app.name
}
