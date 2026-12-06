output "vpc_id" {
  description = "ID of the VPC."
  value       = aws_vpc.this.id
}

output "public_subnet_ids" {
  description = "IDs of the two public subnets."
  value       = [aws_subnet.this["public_a"].id, aws_subnet.this["public_b"].id]
}

output "private_subnet_ids" {
  description = "IDs of the two private subnets."
  value       = [aws_subnet.this["private_a"].id, aws_subnet.this["private_b"].id]
}

output "availability_zones" {
  description = "Availability zones used by the VPC."
  value       = local.azs
}
