# VPC module

Creates a two-AZ VPC with public and private subnets, internet gateway, configurable one or two NAT gateways, and CloudWatch VPC flow logs. Supply mandatory `Project`, `Environment`, and `ManagedBy=terraform` tags; include `TTL` for dev.
