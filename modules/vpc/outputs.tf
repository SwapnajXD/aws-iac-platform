output "vpc_id" {
  description = "ID of the VPC."
  value       = aws_vpc.this.id
}

output "public_subnet_ids" {
  description = "IDs of the two public subnets."
  value       = [for name in sort(keys(aws_subnet.this)) : aws_subnet.this[name].id if startswith(name, "public_")]
}

output "private_subnet_ids" {
  description = "IDs of the two private subnets."
  value       = [for name in sort(keys(aws_subnet.this)) : aws_subnet.this[name].id if startswith(name, "private_")]
}

output "availability_zones" {
  description = "Availability zones used by the VPC."
  value       = local.azs
}

output "subnet_cidrs" {
  description = "Public and private subnet CIDRs keyed by stable subnet name."
  value       = { for name, subnet in aws_subnet.this : name => subnet.cidr_block }
}

output "public_route_table_id" {
  description = "Route table ID associated with all public subnets."
  value       = aws_route_table.public.id
}

output "private_route_table_ids" {
  description = "Private route table IDs; one shared table for single NAT, otherwise one per AZ."
  value       = [for route_table in aws_route_table.private : route_table.id]
}

output "nat_strategy" {
  description = "Configured private subnet egress strategy. None provides no default internet route from private subnets."
  value       = var.nat_strategy
}

output "nat_gateway_ids" {
  description = "NAT gateway IDs; empty when nat_strategy is none."
  value       = [for gateway in aws_nat_gateway.this : gateway.id]
}

output "flow_logs_enabled" {
  description = "Whether VPC flow logs are configured."
  value       = var.enable_flow_logs
}
