output "listener_arn" {
  description = "ARN of the active HTTP or HTTPS traffic listener."
  value       = var.certificate_arn == "" ? aws_lb_listener.http_forward[0].arn : aws_lb_listener.https[0].arn
}

output "blue_target_group_arn" {
  description = "ARN of the blue target group."
  value       = aws_lb_target_group.blue.arn
}

output "green_target_group_arn" {
  description = "ARN of the green target group."
  value       = aws_lb_target_group.green.arn
}

output "dns_name" {
  description = "DNS name of the public ALB."
  value       = aws_lb.this.dns_name
}

output "alb_arn_suffix" {
  description = "ARN suffix dimension used by CloudWatch ApplicationELB metrics."
  value       = aws_lb.this.arn_suffix
}

output "blue_target_group_arn_suffix" {
  description = "Blue target group ARN suffix used by CloudWatch ApplicationELB metrics."
  value       = aws_lb_target_group.blue.arn_suffix
}
