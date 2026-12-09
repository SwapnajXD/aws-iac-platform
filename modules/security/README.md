# Security module

Creates an ALB security group with configurable HTTP client CIDRs and HTTPS ingress only when an HTTPS listener/certificate is configured. The application security group accepts only the configured application port from the ALB security group; its configurable egress CIDRs default to the existing all-destination behavior for dependencies routed through NAT. There are no SSH ingress rules. Floci acceptance is not a substitute for verifying AWS security group semantics and reachability.
