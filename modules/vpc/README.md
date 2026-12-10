# VPC module

Creates a VPC with at least two selected AZs, one public/private subnet pair per AZ, an Internet Gateway, selectable `none`/`single`/`per_az` NAT egress, and optional CloudWatch VPC flow logs. CIDRs are checked for IPv4 validity, VPC containment, and overlap before resource creation. Supply `Project`, `Environment`, and `ManagedBy=terraform` tags; add `TTL` only for dev.

When `manage_default_security_group` is enabled, the module adopts the VPC default security group and removes all ingress and egress rules. Environment roots enable this only for real AWS; Floci leaves the emulator-managed default group untouched.

Floci support for AZ discovery, NAT gateways, routes, EIPs, and flow logs is emulator-specific and is not proof of real AWS runtime behavior. Floci's Flow Log API does not return `iam_role_arn`, so Floci mode omits that field to prevent perpetual replacement; real AWS mode always configures the delivery role. Verify actual log delivery in real AWS. See `docs/network-architecture.md` for traffic paths, no-NAT requirements, cost tradeoffs, and migration risks.
