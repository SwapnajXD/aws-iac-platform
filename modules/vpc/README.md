# VPC module

Creates a VPC with at least two selected AZs, one public/private subnet pair per AZ, an Internet Gateway, selectable `none`/`single`/`per_az` NAT egress, and optional CloudWatch VPC flow logs. CIDRs are checked for IPv4 validity, VPC containment, and overlap before resource creation. Supply `Project`, `Environment`, and `ManagedBy=terraform` tags; add `TTL` only for dev.

Floci support for AZ discovery, NAT gateways, routes, EIPs, and flow logs is emulator-specific and is not proof of real AWS runtime behavior. See `docs/network-architecture.md` for traffic paths, no-NAT requirements, cost tradeoffs, and migration risks.
