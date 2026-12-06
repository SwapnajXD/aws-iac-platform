output "vpc_id" {
  description = "ID of the dev VPC."
  value       = module.vpc.vpc_id
}

output "public_subnet_ids" {
  description = "IDs of the dev public subnets."
  value       = module.vpc.public_subnet_ids
}

output "private_subnet_ids" {
  description = "IDs of the dev private subnets."
  value       = module.vpc.private_subnet_ids
}

output "alb_security_group_id" {
  description = "Security group ID for the future dev ALB."
  value       = module.security.alb_security_group_id
}

output "app_security_group_id" {
  description = "Security group ID for dev application instances."
  value       = module.security.app_security_group_id
}

output "alb_dns_name" {
  description = "DNS name of the dev application load balancer."
  value       = module.alb.dns_name
}

output "asg_name" {
  description = "Name of the dev application Auto Scaling Group."
  value       = module.compute.asg_name
}
