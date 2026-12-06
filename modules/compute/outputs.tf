output "asg_name" {
  description = "Name of the application Auto Scaling Group."
  value       = aws_autoscaling_group.this.name
}

output "launch_template_id" {
  description = "ID of the EC2 launch template."
  value       = aws_launch_template.this.id
}
