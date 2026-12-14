output "vpc_id" {
  description = "ID of the staging VPC."
  value       = module.vpc.vpc_id
}

output "public_subnet_ids" {
  description = "IDs of the staging public subnets."
  value       = module.vpc.public_subnet_ids
}

output "private_subnet_ids" {
  description = "IDs of the staging private subnets."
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
  description = "DNS name of the staging application load balancer."
  value       = module.alb.dns_name
}

output "asg_name" {
  description = "Name of the staging application Auto Scaling Group."
  value       = module.compute.asg_name
}

output "application_environment" {
  description = "Non-secret DeployLab runtime settings shared by ASG bootstrap and SSM deployments."
  value       = local.application_environment
}

output "availability_zones" {
  description = "Availability zones selected for this environment's subnets."
  value       = module.vpc.availability_zones
}

output "subnet_cidrs" {
  description = "Public and private subnet CIDRs keyed by subnet name."
  value       = module.vpc.subnet_cidrs
}

output "public_route_table_id" {
  description = "Route table associated with the public subnets."
  value       = module.vpc.public_route_table_id
}

output "private_route_table_ids" {
  description = "Private route table IDs determined by the NAT strategy."
  value       = module.vpc.private_route_table_ids
}

output "nat_strategy" {
  description = "Private subnet egress strategy selected for this environment."
  value       = module.vpc.nat_strategy
}

output "nat_gateway_ids" {
  description = "NAT gateway IDs; empty for the none strategy."
  value       = module.vpc.nat_gateway_ids
}

output "flow_logs_enabled" {
  description = "Whether VPC flow logs are enabled."
  value       = module.vpc.flow_logs_enabled
}

output "monitoring_alarm_names" {
  description = "Names of configured AWS monitoring alarms, empty for Floci or when alarms are disabled."
  value       = try(module.monitoring[0].alarm_names, [])
}

output "monitoring_dashboard_name" {
  description = "Optional AWS operations dashboard name."
  value       = try(module.monitoring[0].dashboard_name, null)
}

output "monthly_budget_name" {
  description = "Optional AWS Budget name; the budget reports costs and does not cap spending."
  value       = try(module.monitoring[0].budget_name, null)
}
